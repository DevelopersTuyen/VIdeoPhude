"""Export long videos as validated resumable chunks, then join without video re-encoding."""

import math
import wave
from dataclasses import replace
from fractions import Fraction
from tempfile import TemporaryDirectory

import av

from video_ai_studio.domain.workflow import Progress, check_cancel
from video_ai_studio.media.audio import build_narration, export_audio
from video_ai_studio.media.clips import clip_range, clip_segments, frame_size, render_clip
from video_ai_studio.media.probe import media_duration
from video_ai_studio.media.subtitles import (
    _run_export,
    burn_subtitles,
    caption_geometry,
    ffmpeg_executable,
    mux_subtitles,
)
from video_ai_studio.services.job_queue import stage_slot

CHUNK_SECONDS = 60


def long_export(result):
    if not (
        result.options.clip.changed
        or result.options.overlay.enabled
        or result.options.embed_subtitles
        or result.options.audio.changed
    ):
        return False
    # Test providers may return synthetic non-media sources; those retain the short path.
    try:
        duration = media_duration(result.video_path)
    except (OSError, ValueError, av.error.FFmpegError):
        return False
    start, end = clip_range(result.options.clip, duration)
    return end - start > CHUNK_SECONDS * 2


def _voice_slice(source, output, start, duration, loop=False):
    with wave.open(str(source), "rb") as reader, wave.open(str(output), "wb") as writer:
        writer.setparams(reader.getparams())
        total = reader.getnframes()
        begin = round(start * reader.getframerate())
        begin = begin % total if loop and total else min(total, begin)
        reader.setpos(begin)
        remaining = round(duration * reader.getframerate())
        while remaining:
            count = min(remaining, reader.getframerate())
            if loop and total:
                if reader.tell() >= total:
                    reader.rewind()
                count = min(count, total - reader.tell())
            data = reader.readframes(count)
            writer.writeframesraw(
                data + b"\0" * (count * reader.getsampwidth() * reader.getnchannels() - len(data))
            )
            remaining -= count


def _cache_music(source, output, cancel):
    with (
        av.open(str(source), options={"protocol_whitelist": "file,pipe,crypto"}) as media,
        wave.open(str(output), "wb") as target,
    ):
        target.setnchannels(2)
        target.setsampwidth(2)
        target.setframerate(48000)
        resampler = av.AudioResampler(format="s16", layout="stereo", rate=48000)
        for frame in media.decode(audio=0):
            check_cancel(cancel)
            for converted in resampler.resample(frame):
                target.writeframesraw(converted.to_ndarray().tobytes())
        for converted in resampler.resample(None):
            target.writeframesraw(converted.to_ndarray().tobytes())


def render_checkpointed(result, segments, workspace, speech, speech_cache, report, cancel):
    options = result.options
    duration = media_duration(result.video_path)
    begin, end = clip_range(options.clip, duration)
    length = end - begin
    export_segments = clip_segments(segments, options.clip, duration) if segments else []
    language = options.target_language if options.mode == "translate" else result.source_language
    narration = None
    voice_weight = 30 if options.audio.generate_voice else 0

    def status(percent, key, **params):
        report(Progress("subtitles", percent=min(99, round(percent)), message=key, params=params))

    if options.audio.generate_voice:
        narration = workspace.artifact("narration.wav")
        if not workspace.valid("narration.wav"):
            with stage_slot("narration", cancel, report, "subtitles"):
                build_narration(
                    result.video_path,
                    export_segments,
                    language,
                    options.audio,
                    speech,
                    narration,
                    speech_cache,
                    lambda event: report(
                        replace(
                            event,
                            percent=None
                            if event.percent is None
                            else 5 + event.percent * voice_weight // 100,
                        )
                    ),
                    cancel,
                    duration_override=length,
                )
            workspace.mark("narration.wav")
            workspace.mark("voice-alignment.json")
        status(5 + voice_weight, "checkpoint.voice_ready")
    if workspace.valid("subtitled.mp4"):
        status(99, "checkpoint.export_ready")
        return
    music = None
    if options.audio.music_path and options.mode != "download":
        music = workspace.artifact("music-source.wav")
        if not workspace.valid("music-source.wav"):
            _cache_music(options.audio.music_path, music, cancel)
            workspace.mark("music-source.wav")
    with av.open(str(result.video_path)) as media:
        stream = media.streams.video[0]
        fps = (stream.average_rate or Fraction(25, 1)).limit_denominator(1001)
        width, height = frame_size(options.clip) or (stream.width // 2 * 2, stream.height // 2 * 2)
    chunk_frames = max(1, round(float(fps) * CHUNK_SECONDS))
    frame_count = max(1, math.ceil(length * float(fps)))
    count = math.ceil(frame_count / chunk_frames)
    if count > 1 and length - (count - 1) * chunk_frames / float(fps) <= 0.1:
        count -= 1
    parts = []
    minimum_band = 0
    burn = (
        options.mode != "download"
        and options.embed_subtitles
        and options.subtitle_style in {"burn", "overlay"}
    )
    if burn:
        minimum_band = caption_geometry(
            export_segments, width, height, options.subtitle_style, options.appearance
        ).box_height
    for index in range(count):
        check_cancel(cancel)
        start = index * chunk_frames / float(fps)
        stop = (
            length if index == count - 1 else min(length, (index + 1) * chunk_frames / float(fps))
        )
        name = f"part-{index:05d}.mp4"
        target = workspace.artifact(name)
        part_clip = replace(options.clip, start=begin + start, end=begin + stop)
        part_segments = clip_segments(segments, part_clip, duration) if segments else []

        def part_progress(value):
            done = start + (stop - start) * value / 100
            status(
                5 + voice_weight + (91 - voice_weight) * done / length,
                "checkpoint.export_part",
                count=index + 1,
                total=count,
            )

        if not workspace.valid(name):
            with stage_slot("export", cancel, report, "subtitles"):
                with TemporaryDirectory(prefix=".part-", dir=workspace.path) as temporary:
                    from pathlib import Path

                    folder = Path(temporary)
                    picture = folder / "picture.mp4"
                    if burn:
                        burn_subtitles(
                            result.video_path,
                            part_segments,
                            picture,
                            cancel,
                            options.subtitle_style,
                            options.appearance,
                            on_progress=part_progress,
                            final_size=frame_size(options.clip),
                            clip=part_clip,
                            minimum_band=minimum_band,
                            fps=fps,
                            **({"overlay": options.overlay} if options.overlay.enabled else {}),
                        )
                    else:
                        render_clip(
                            result.video_path,
                            part_clip,
                            picture,
                            cancel,
                            part_progress,
                            fps=fps,
                            **({"overlay": options.overlay} if options.overlay.enabled else {}),
                        )
                    if options.audio.changed and options.mode != "download":
                        voice = None
                        if narration:
                            voice = folder / "voice.wav"
                            _voice_slice(narration, voice, start, stop - start)
                        audio = options.audio
                        if music:
                            music_part = folder / "music.wav"
                            _voice_slice(
                                music, music_part, start, stop - start, options.audio.music_loop
                            )
                            audio = replace(audio, music_path=str(music_part), music_loop=False)
                        export_audio(
                            picture,
                            voice,
                            folder / "complete.mp4",
                            audio,
                            cancel,
                        )
                        picture.unlink()
                        picture = folder / "complete.mp4"
                    # A chunk is reusable only after FFmpeg exited and its media opens correctly.
                    with av.open(str(picture)) as media:
                        if not media.streams.video or next(media.decode(video=0), None) is None:
                            raise ValueError("Incomplete video chunk")
                    check_cancel(cancel)
                    picture.replace(target)
                    workspace.mark(name)
        parts.append((name, stop - start))
        status(
            5 + voice_weight + (91 - voice_weight) * stop / length,
            "checkpoint.export_saved",
            count=index + 1,
            total=count,
        )
    check_cancel(cancel)
    status(97, "checkpoint.joining")
    manifest = workspace.artifact("join.ffconcat")
    manifest.write_text(
        "ffconcat version 1.0\n"
        + "".join(f"file '{name}'\nduration {seconds:.10f}\n" for name, seconds in parts),
        encoding="utf8",
    )
    soft = (
        options.mode != "download" and options.embed_subtitles and options.subtitle_style == "soft"
    )
    output = workspace.artifact("joined.mp4" if soft else "subtitled.mp4")
    command = [
        ffmpeg_executable(),
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-fflags",
        "+genpts",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(manifest),
        "-map",
        "0:v:0",
        "-map",
        "0:a:0?",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-af",
        "aresample=async=1:first_pts=0",
        "-t",
        f"{length:.10f}",
        "-movflags",
        "+faststart",
        str(output),
    ]
    with stage_slot("export", cancel, report, "subtitles"):
        _run_export(command, output, cancel, duration=length)
        if soft:
            mux_subtitles(
                output,
                workspace.artifact("subtitles.srt"),
                workspace.artifact("subtitled.mp4"),
                language,
                cancel,
                copy_video=True,
            )
    workspace.mark("subtitled.mp4")
    status(99, "checkpoint.export_ready")
