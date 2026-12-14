"""Cancellable narration timing and audio replacement/mixing for exported videos."""

import hashlib
import json
import queue
import re
import wave
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import replace
from pathlib import Path
from threading import Event
from uuid import uuid4

import av

from video_ai_studio.domain.workflow import (
    AudioOptions,
    Cancelled,
    Progress,
    Segment,
    WorkflowError,
    check_cancel,
)
from video_ai_studio.media.probe import media_duration
from video_ai_studio.media.subtitles import _run_export, ffmpeg_executable
from video_ai_studio.providers.speech import SAMPLE_RATE, SpeechSynthesizer, read_pcm
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.storage.jobs import write_json

# Online groups synthesized at once. Measured 2026-11-30 against Edge Vietnamese voices:
# three parallel streams completed ~2.2x more groups per second than one, at a lower
# per-request success rate; two keeps most of the gain with less load on the service.
EDGE_WORKERS = 2
GROUP_ERRORS = {"voice.edge_unavailable", "voice.edge_no_audio"}
# Voices for these languages cannot pronounce Chinese characters; Edge answers
# "no audio" for a line like "狂" (seen in a real 110-line export). Such characters
# stay in the subtitles but are not sent to the voice.
_HAN = re.compile(r"[㐀-䶿一-鿿豈-﫿]+")
HAN_SPEAKING = frozenset({"zh", "ja"})


def speakable(text: str, language: str) -> str:
    """The part of a subtitle the voice can read; empty when nothing is pronounceable."""
    if language not in HAN_SPEAKING:
        text = _HAN.sub(" ", text)
    text = re.sub(r"\s{2,}", " ", text).strip()
    return text if any(character.isalnum() for character in text) else ""


def _speech_key(cue: Segment, voice: str, language: str, options: AudioOptions) -> str:
    return hashlib.sha256(
        json.dumps(
            {
                "version": 1,
                "engine": options.engine,
                "voice": voice,
                "language": language,
                "rate": options.rate,
                "pitch": options.pitch,
                "pause_ms": options.pause_ms,
                "text": cue.text,
            },
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf8")
    ).hexdigest()


def _cached_samples(path: Path):
    try:
        samples = read_pcm(path)
        return samples if len(samples) else None
    except (OSError, ValueError, EOFError, wave.Error):
        return None


def _prefetch(
    groups,
    keys,
    language,
    options,
    speech,
    cache,
    report,
    cancel,
    skip=frozenset(),
    group_options=None,
) -> None:
    """Synthesize every uncached group before assembly, a few at a time for Edge.

    Worker threads never call `report` directly: events are queued and re-emitted from
    the pipeline thread. The first failure stops the others; finished groups stay cached.
    Groups in `skip` have nothing pronounceable and stay silent.
    """
    total = len(groups)
    by_key = {}
    for index, key in enumerate(keys):
        if index not in skip:
            by_key.setdefault(key, []).append(index)
    # Identical text/voice/options need one request, even when several cues repeat it.
    missing = [
        indices[0]
        for key, indices in by_key.items()
        if _cached_samples(cache / f"{key}.wav") is None
    ]
    done = total - sum(len(by_key[keys[index]]) for index in missing)
    if not missing:
        return
    stop = Event()
    events: queue.Queue = queue.Queue()

    def progress():
        report(
            Progress(
                "subtitles",
                percent=round(done * 100 / total),
                message="voice.progress",
                params={"count": done, "total": total},
            )
        )

    def task(index):
        if stop.is_set():
            raise Cancelled()
        key, cue = keys[index], groups[index]
        temporary = cache / f".{key}-{uuid4().hex}.wav"
        try:
            selected = group_options[index] if group_options is not None else options
            speech.synthesize(cue.text, language, selected, temporary, stop, report=events.put)
            if _cached_samples(temporary) is None:
                raise WorkflowError("voice.empty")
            temporary.replace(cache / f"{key}.wav")
        finally:
            temporary.unlink(missing_ok=True)

    def drain():
        while True:
            try:
                event = events.get_nowait()
            except queue.Empty:
                return
            report(replace(event, percent=round(done * 100 / total)))

    failure = None
    workers = EDGE_WORKERS if options.engine == "edge" else 1
    progress()
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="speech") as pool:
        pending = {pool.submit(task, index): index for index in missing}
        while pending:
            if cancel.is_set():
                stop.set()
            finished, _ = wait(pending, timeout=0.1, return_when=FIRST_COMPLETED)
            drain()
            for future in finished:
                index = pending.pop(future)
                try:
                    future.result()
                except Cancelled:
                    continue
                except Exception as error:  # noqa: BLE001 - re-raised below after cleanup
                    if failure is None:
                        failure = (index, error)
                        stop.set()
                        for other in pending:
                            other.cancel()
                    continue
                done += len(by_key[keys[index]])
                progress()
        drain()
    check_cancel(cancel)
    if failure is not None:
        index, error = failure
        if isinstance(error, WorkflowError) and error.key in GROUP_ERRORS:
            raise WorkflowError(
                error.key + "_group",
                **error.params,
                count=index + 1,
                total=total,
                completed=done,
            ) from error
        raise error
    if options.engine == "edge" and done < total:
        # Stopped by a lost connection rather than by the user: explain it, keep the cache.
        network_policy().require_internet()


def _groups(segments: list[Segment]) -> list[Segment]:
    groups = []
    for cue in sorted(segments, key=lambda s: (s.start, s.end)):
        cue.validate(cue.id)
        if groups and cue.start < groups[-1].end - 0.001:
            previous = groups[-1]
            if previous.speaker != cue.speaker:
                raise WorkflowError("speakers.overlap", row=cue.id)
            groups[-1] = replace(
                previous, end=max(previous.end, cue.end), text=f"{previous.text} {cue.text}"
            )
        else:
            groups.append(cue)
    return groups


def _tempo(factor: float) -> str:
    filters = []
    while factor > 2:
        filters.append("atempo=2")
        factor /= 2
    filters.append(f"atempo={max(0.5, factor):.8f}")
    return ",".join(filters)


def _prepare_speech(groups, language, options, speech, cache, cancel):
    selected_options = [options.for_speaker(cue.speaker) for cue in groups]
    voices = {}
    for cue, selected in zip(groups, selected_options, strict=True):
        if cue.speaker not in voices:
            voices[cue.speaker] = speech.voice(language, selected, cancel)
    cache.mkdir(parents=True, exist_ok=True)
    groups = [replace(cue, text=speakable(cue.text, language)) for cue in groups]
    skip = frozenset(index for index, cue in enumerate(groups) if not cue.text)
    keys = [
        _speech_key(cue, voices[cue.speaker], language, selected)
        for cue, selected in zip(groups, selected_options, strict=True)
    ]
    return groups, keys, skip, selected_options, voices


def prefetch_narration(segments, language, options, speech, cache, report, cancel):
    """Cache complete translated groups using the exact final-export speech keys."""
    options.validate()
    groups, keys, skip, selected, _ = _prepare_speech(
        _groups(segments), language, options, speech, cache, cancel
    )
    _prefetch(groups, keys, language, options, speech, cache, report, cancel, skip, selected)


def build_narration(
    video: Path,
    segments: list[Segment],
    language: str,
    options: AudioOptions,
    speech: SpeechSynthesizer,
    output: Path,
    cache: Path,
    report,
    cancel: Event,
    duration_override=None,
) -> None:
    options.validate()
    duration = media_duration(video) if duration_override is None else duration_override
    groups = _groups(segments)
    if not groups:
        raise WorkflowError("voice.empty")
    for cue in groups:
        if cue.start >= duration or cue.end > duration + 0.1:
            raise WorkflowError("voice.outside", row=cue.id)
    groups, keys, skip, selected_options, voices = _prepare_speech(
        groups, language, options, speech, cache, cancel
    )
    if len(skip) == len(groups):
        raise WorkflowError("voice.empty")
    _prefetch(
        groups,
        keys,
        language,
        options,
        speech,
        cache,
        lambda event: report(
            replace(
                event,
                percent=None if event.percent is None else event.percent * 70 // 100,
            )
        ),
        cancel,
        skip,
        selected_options,
    )
    total_frames = round(duration * SAMPLE_RATE)
    alignment = []
    zeroes = b"\0\0" * SAMPLE_RATE
    with wave.open(str(output), "wb") as target:
        target.setnchannels(1)
        target.setsampwidth(2)
        target.setframerate(SAMPLE_RATE)
        cursor = 0

        def silence(count):
            while count > 0:
                check_cancel(cancel)
                chunk = min(count, SAMPLE_RATE)
                target.writeframesraw(zeroes[: chunk * 2])
                count -= chunk

        for index, cue in enumerate(groups):
            check_cancel(cancel)
            if index in skip:
                alignment.append({"id": cue.id, "start": cue.start, "skipped": True})
                continue
            key = keys[index]
            cached = cache / f"{key}.wav"
            # Normally every group was cached by _prefetch; synthesize here only if a cache
            # file vanished in between, keeping the original sequential behaviour.
            samples = _cached_samples(cached)
            if samples is None:
                temporary = cache / f".{key}-{uuid4().hex}.wav"
                try:
                    try:
                        speech.synthesize(
                            cue.text,
                            language,
                            selected_options[index],
                            temporary,
                            cancel,
                            report=lambda event: report(
                                replace(event, percent=70 + index * 30 // len(groups))
                            ),
                        )
                    except WorkflowError as error:
                        if error.key in {"voice.edge_unavailable", "voice.edge_no_audio"}:
                            raise WorkflowError(
                                error.key + "_group",
                                **error.params,
                                count=index + 1,
                                total=len(groups),
                                completed=index,
                            ) from error
                        raise
                    samples = read_pcm(temporary)
                    if not len(samples):
                        raise WorkflowError("voice.empty")
                    check_cancel(cancel)
                    temporary.replace(cached)
                finally:
                    temporary.unlink(missing_ok=True)
            start = round(cue.start * SAMPLE_RATE)
            end_time = groups[index + 1].start if index + 1 < len(groups) else duration
            available = min(total_frames, round(max(cue.end, end_time) * SAMPLE_RATE)) - start
            available = max(1, available)
            raw_frames = len(samples)
            factor = max(1.0, raw_frames / available)
            if factor > 1:
                stretched = output.parent / f".fit-{index}.wav"
                try:
                    # Reserve a small margin for the resampler; fail rather than cut spoken words.
                    for attempt in range(3):
                        _run_export(
                            [
                                ffmpeg_executable(),
                                "-nostdin",
                                "-hide_banner",
                                "-loglevel",
                                "error",
                                "-y",
                                "-i",
                                str(cached),
                                "-af",
                                _tempo(factor * (1.02 + attempt * 0.03)),
                                "-ar",
                                str(SAMPLE_RATE),
                                "-ac",
                                "1",
                                "-c:a",
                                "pcm_s16le",
                                str(stretched),
                            ],
                            stretched,
                            cancel,
                        )
                        samples = read_pcm(stretched)
                        if len(samples) <= available:
                            break
                    else:
                        raise WorkflowError("voice.fit", row=cue.id)
                finally:
                    stretched.unlink(missing_ok=True)
            silence(max(0, start - cursor))
            target.writeframesraw(samples.tobytes())
            cursor = start + len(samples)
            alignment.append(
                {
                    "id": cue.id,
                    "start": cue.start,
                    "speech_seconds": len(samples) / SAMPLE_RATE,
                    "raw_seconds": raw_frames / SAMPLE_RATE,
                    "tempo": factor,
                    "speaker": cue.speaker,
                    "voice": voices[cue.speaker],
                }
            )
            report(
                Progress(
                    "subtitles",
                    percent=70 + (index + 1) * 30 // len(groups),
                    message="voice.aligning",
                    params={"count": index + 1, "total": len(groups)},
                )
            )
        silence(max(0, total_frames - cursor))
    write_json(
        output.with_name("voice-alignment.json"),
        {
            "voice": voices.get("", next(iter(voices.values()))),
            "voices": voices,
            "sample_rate": SAMPLE_RATE,
            "groups": alignment,
        },
    )
    fast = sum(item.get("tempo", 1) > 1.5 for item in alignment)
    if fast:
        report(Progress("subtitles", message="voice.fast", params={"count": fast}))
    if skip:
        report(Progress("subtitles", message="voice.skipped", params={"count": len(skip)}))


def validate_music(path: str, cancel: Event) -> Path:
    check_cancel(cancel)
    if path.startswith(("http://", "https://", "\\\\", "//")):
        raise WorkflowError("music.local_only")
    source = Path(path).expanduser()
    if not source.is_file():
        raise WorkflowError("music.missing", name=source.name)
    try:
        with av.open(str(source), options={"protocol_whitelist": "file,pipe,crypto"}) as media:
            if not media.streams.audio:
                raise ValueError("No audio stream")
            frame = next(media.decode(audio=0), None)
            if frame is None or frame.samples == 0:
                raise ValueError("Empty music stream")
    except (OSError, ValueError, av.error.FFmpegError) as error:
        raise WorkflowError("music.invalid", name=source.name) from error
    check_cancel(cancel)
    return source.resolve()


def export_audio(
    video: Path,
    narration: Path | None,
    output: Path,
    options: AudioOptions,
    cancel: Event,
    on_progress=None,
) -> None:
    check_cancel(cancel)
    options.validate()
    with av.open(str(video)) as media:
        has_audio = bool(media.streams.audio)
        video_codec = media.streams.video[0].codec_context.name
        subtitle_indices = [
            stream.index
            for stream in media.streams.subtitles
            if stream.codec_context.name == "mov_text"
        ]
    command = [
        ffmpeg_executable(),
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(video),
    ]
    if narration:
        command += ["-i", str(narration)]
    music_index = None
    if options.music_path:
        music = validate_music(options.music_path, cancel)
        music_index = 2 if narration else 1
        if options.music_loop:
            command += ["-stream_loop", "-1"]
        command += ["-protocol_whitelist", "file,pipe,crypto", "-i", str(music)]
    command += ["-map", "0:v:0"]
    for index in subtitle_indices:
        command += ["-map", f"0:{index}"]
    command += ["-c:s", "copy"]
    if video_codec == "h264":
        command += ["-c:v", "copy"]
    else:
        command += [
            "-vf",
            "pad=ceil(iw/2)*2:ceil(ih/2)*2",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
        ]
    if music_index is not None:
        duration = media_duration(video)
        inputs = []
        if has_audio and not options.mute_original and options.original_volume > 0:
            inputs.append((0, options.original_volume))
        if narration:
            inputs.append((1, 1.0))
        inputs.append((music_index, options.music_volume))
        filters, labels = [], []
        for index, (source_index, volume) in enumerate(inputs):
            label = f"music_mix_{index}"
            filters.append(
                f"[{source_index}:a:0]aresample=48000,aformat=channel_layouts=stereo,"
                f"volume={volume:.6f}[{label}]"
            )
            labels.append(f"[{label}]")
        mix = "".join(labels)
        if len(labels) > 1:
            mix += f"amix=inputs={len(labels)}:duration=longest:dropout_transition=0:normalize=0,"
        mix += f"apad,atrim=duration={duration:.6f},alimiter=limit=0.95:level=0[music_output]"
        filters.append(mix)
        command += [
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[music_output]",
            "-c:a",
            "aac",
            "-t",
            f"{duration:.6f}",
        ]
    elif narration:
        if options.mute_original or not has_audio or options.original_volume == 0:
            command += ["-map", "1:a:0"]
        else:
            command += [
                "-filter_complex",
                f"[0:a:0]volume={options.original_volume:.6f}[original];[original][1:a:0]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0,alimiter=limit=0.95:level=0[mix]",
                "-map",
                "[mix]",
            ]
        command += ["-c:a", "aac"]
    elif options.mute_original or not has_audio or options.original_volume == 0:
        command += ["-an"]
    else:
        command += ["-map", "0:a:0", "-af", f"volume={options.original_volume:.6f}", "-c:a", "aac"]
    command += ["-movflags", "+faststart", str(output)]
    _run_export(command, output, cancel, on_progress=on_progress, duration=media_duration(video))
