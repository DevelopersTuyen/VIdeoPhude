"""Opt-in online speech and installed Windows voices, with cancellable synthesis."""

import asyncio
import json
import os
import re
import subprocess
import wave
from html import unescape
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Lock
from time import monotonic
from xml.sax.saxutils import escape

import av
import numpy as np

from video_ai_studio.domain.workflow import (
    AudioOptions,
    Cancelled,
    Progress,
    WorkflowError,
    check_cancel,
)
from video_ai_studio.media.subtitles import _run_export, ffmpeg_executable
from video_ai_studio.providers.piper_speech import PiperSpeech
from video_ai_studio.providers.vieneu_speech import VieNeuSpeech
from video_ai_studio.providers.voice_library import PIPER_MODELS, VIENEU_VOICES, edge_entry
from video_ai_studio.services.connectivity import network_policy

SAMPLE_RATE = 24000
VOICES = {
    "vi": ("vi-VN-HoaiMyNeural", "vi-VN-NamMinhNeural"),
    "en": ("en-US-JennyNeural", "en-US-GuyNeural"),
    "ja": ("ja-JP-NanamiNeural", "ja-JP-KeitaNeural"),
    "ko": ("ko-KR-SunHiNeural", "ko-KR-InJoonNeural"),
    "zh": ("zh-CN-XiaoxiaoNeural", "zh-CN-YunxiNeural"),
}

WINDOWS_SCRIPT = r"""
param([string]$InputPath)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
Add-Type -AssemblyName System.Speech
$data = Get-Content -LiteralPath $InputPath -Encoding UTF8 -Raw | ConvertFrom-Json
$speech = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    if ($data.action -eq 'list') {
        $voices = @($speech.GetInstalledVoices() | Where-Object { $_.Enabled } | ForEach-Object {
            @{ name = $_.VoiceInfo.Name; language = $_.VoiceInfo.Culture.TwoLetterISOLanguageName; gender = $_.VoiceInfo.Gender.ToString().ToLowerInvariant(); locale = $_.VoiceInfo.Culture.Name }
        })
        ConvertTo-Json -InputObject $voices -Compress
    } else {
        $speech.SelectVoice($data.voice)
        $speech.SetOutputToWaveFile($data.output)
        $speech.SpeakSsml($data.ssml)
    }
} finally { $speech.Dispose() }
"""


def _windows(data: dict, cancel: Event) -> str:
    if os.name != "nt":
        raise WorkflowError("voice.windows_only")
    with TemporaryDirectory(prefix="video-voice-") as temporary:
        folder = Path(temporary)
        script = folder / "speech.ps1"
        script.write_text(WINDOWS_SCRIPT, encoding="utf-8-sig")
        request = folder / "input.json"
        request.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8-sig")
        executable = (
            Path(os.environ.get("WINDIR", "C:/Windows"))
            / "System32/WindowsPowerShell/v1.0/powershell.exe"
        )
        with subprocess.Popen(
            [
                str(executable),
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(script),
                str(request),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW,
        ) as process:
            try:
                for _ in range(1500):
                    check_cancel(cancel)
                    try:
                        output, errors = process.communicate(timeout=0.1)
                        break
                    except subprocess.TimeoutExpired:
                        continue
                else:
                    raise WorkflowError("voice.error", detail="Windows speech timeout")
            except BaseException:
                process.kill()
                process.communicate()
                raise
        check_cancel(cancel)
        if process.returncode:
            raise WorkflowError("voice.error", detail=errors[-1500:])
        return output.lstrip("\ufeff").strip()


def read_pcm(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as audio:
        if (
            audio.getnchannels() != 1
            or audio.getsampwidth() != 2
            or audio.getframerate() != SAMPLE_RATE
        ):
            raise ValueError("Expected 24 kHz mono PCM16 speech")
        return np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2").copy()


def write_pcm(path: Path, samples: np.ndarray) -> None:
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(SAMPLE_RATE)
        audio.writeframes(np.asarray(samples, dtype="<i2").tobytes())


def _decode_pcm(path: Path, cancel: Event) -> np.ndarray:
    """Decode/resample unchanged speech locally without spawning FFmpeg per cue."""
    chunks = []
    resampler = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE)
    check_cancel(cancel)
    with av.open(str(path), options={"protocol_whitelist": "file,pipe,crypto"}) as media:
        for frame in media.decode(audio=0):
            check_cancel(cancel)
            chunks.extend(converted.to_ndarray().ravel() for converted in resampler.resample(frame))
        for converted in resampler.resample(None):
            check_cancel(cancel)
            chunks.append(converted.to_ndarray().ravel())
    check_cancel(cancel)
    return np.concatenate(chunks) if chunks else np.empty(0, dtype=np.int16)


class SpeechSynthesizer:
    _edge_lock = Lock()
    _edge_next_request = 0.0
    # Minimum gap between request starts across all threads.
    EDGE_INTERVAL = 0.5
    # Measured 2026-11-30 with self-written samples: Vietnamese Edge voices were either
    # answered in ~0.5 s or closed with code 1006 after ~3 s (English voices: no errors).
    # Success was 23-70% per request and independent of waiting: a 4 s gap was no better
    # than 1 s, and metadata/output format changes did not help. So retry almost at once,
    # many times (30 attempts, ~1.5 min of waiting at most per group, cancellable).
    EDGE_RETRY_DELAYS = (1,) * 9 + (2,) * 10 + (5,) * 10

    def __init__(self, root=None):
        if root is None:
            from video_ai_studio.runtime import project_root

            root = project_root()
        self.piper = PiperSpeech(root)
        self.vieneu = VieNeuSpeech(root)
        self._installed = None

    def windows_voices(self, cancel: Event) -> list[dict]:
        if self._installed is None:
            self._installed = json.loads(_windows({"action": "list"}, cancel))
        return self._installed

    def voice(self, language: str, options: AudioOptions, cancel: Event) -> str:
        if options.engine == "vieneu":
            if language != "vi":
                raise WorkflowError("voices.language_mismatch", language=language)
            entry = next((v for v in VIENEU_VOICES if v.id == options.voice_id), None)
            if not options.voice_id:
                default = "Hải Đăng" if options.gender == "male" else "Trúc Ly"
                entry = next(v for v in VIENEU_VOICES if v.name == default)
            if entry is None:
                raise WorkflowError("voices.unknown")
            self.vieneu.verify(cancel)
            return entry.id
        if options.engine == "edge":
            if language not in VOICES:
                raise WorkflowError("voice.language", language=language)
            if options.voice_id:
                try:
                    entry = edge_entry(options.voice_id, options.gender)
                except ValueError as error:
                    raise WorkflowError("voices.unknown") from error
                if entry.language != language:
                    raise WorkflowError("voices.language_mismatch", language=language)
                return entry.id
            return VOICES[language][0 if options.gender == "female" else 1]
        if options.engine == "piper":
            entry = PIPER_MODELS.get(options.voice_id, (None,))[0]
            if not options.voice_id:
                entry = next(
                    (
                        v
                        for v, _ in PIPER_MODELS.values()
                        if v.language == language and v.gender in {"", options.gender}
                    ),
                    None,
                )
            if entry is None:
                raise WorkflowError("voices.unknown")
            if entry.language != language:
                raise WorkflowError("voices.language_mismatch", language=language)
            self.piper.verify(entry.id, cancel)
            return entry.id
        matching = [
            v
            for v in self.windows_voices(cancel)
            if v["language"] == language
            and v["gender"] == options.gender
            and (not options.voice_id or v["name"] == options.voice_id)
        ]
        if not matching:
            raise WorkflowError("voice.not_installed", language=language, gender=options.gender)
        return matching[0]["name"]

    async def _edge_wait(self, seconds, cancel):
        deadline = monotonic() + seconds
        while True:
            check_cancel(cancel)
            network_policy().require_internet()
            remaining = deadline - monotonic()
            if remaining <= 0:
                return
            await asyncio.sleep(min(0.1, remaining))

    @classmethod
    def _edge_slot(cls):
        with cls._edge_lock:
            now = monotonic()
            slot = max(now, cls._edge_next_request)
            cls._edge_next_request = slot + cls.EDGE_INTERVAL
            return slot - now

    @staticmethod
    def _edge_boundaries(metadata, text):
        boundaries, cursor, last_word = [], 0, None
        for line in metadata.read_text(encoding="utf8").splitlines():
            item = json.loads(line)
            if item.get("type") not in {"SentenceBoundary", "WordBoundary"}:
                continue
            end = (item["offset"] + item["duration"]) / 10_000_000
            if item["type"] == "SentenceBoundary":
                boundaries.append(end)
                continue
            last_word = end
            word = unescape(item.get("text", "")).strip()
            match = re.search(re.escape(word), text[cursor:], re.IGNORECASE) if word else None
            if match:
                cursor += match.end()
                if re.search(r"[.!?…。！？][\"'”’」』)]*$", word) or re.match(
                    r"^[\s\"'”’」』)]*[.!?…。！？]", text[cursor:]
                ):
                    boundaries.append(end)
        if last_word is not None:
            boundaries.append(last_word)
        return sorted(set(boundaries))

    async def _edge(self, text, voice, options, output, cancel, report=None):
        network_policy().require_internet()
        import aiohttp
        import edge_tts
        from edge_tts.exceptions import (
            ConnectionClosedBeforeAudio,
            IncompleteAudio,
            NoAudioReceived,
        )

        report = report or (lambda event: None)

        async def save():
            metadata = output.with_suffix(".jsonl")
            boundary = "SentenceBoundary"
            attempts = len(self.EDGE_RETRY_DELAYS) + 1
            for attempt in range(attempts):
                check_cancel(cancel)
                network_policy().require_internet()
                await self._edge_wait(self._edge_slot(), cancel)
                try:
                    # Each attempt starts fresh: partial audio must never enter the cache.
                    output.unlink(missing_ok=True)
                    metadata.unlink(missing_ok=True)
                    await edge_tts.Communicate(
                        text,
                        voice,
                        # Keep service prosody natural; apply user rate/pitch locally below.
                        rate="+0%",
                        pitch="+0Hz",
                        boundary=boundary,
                        connect_timeout=10,
                        receive_timeout=45,
                        max_retries=0,
                    ).save(str(output), str(metadata))
                    return self._edge_boundaries(metadata, text)
                except (WorkflowError, Cancelled):
                    raise
                except NoAudioReceived as exc:
                    if not isinstance(exc, ConnectionClosedBeforeAudio):
                        raise WorkflowError("voice.edge_no_audio", voice=voice) from exc
                    # Retry with alternative metadata, keeping the selected voice
                    # and text. Sentence pauses are reconstructed from word timing.
                    boundary = "WordBoundary"
                    error = exc
                except (IncompleteAudio, aiohttp.ClientError, TimeoutError, ConnectionError) as exc:
                    error = exc
                if attempt == attempts - 1:
                    if isinstance(error, (ConnectionClosedBeforeAudio, IncompleteAudio)):
                        raise WorkflowError(
                            "voice.edge_unavailable",
                            voice=voice,
                            code=getattr(error, "close_code", None) or "—",
                            attempts=attempts,
                        ) from error
                    raise error
                delay = self.EDGE_RETRY_DELAYS[attempt]
                report(
                    Progress(
                        "subtitles",
                        message="voice.retry",
                        params={
                            "voice": voice,
                            "attempt": attempt + 2,
                            "total": attempts,
                            "seconds": delay,
                        },
                    )
                )
                await self._edge_wait(delay, cancel)

        task = asyncio.create_task(save())
        try:
            while not task.done():
                check_cancel(cancel)
                await asyncio.sleep(0.1)
            check_cancel(cancel)
            return await task
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    def synthesize(
        self,
        text: str,
        language: str,
        options: AudioOptions,
        output: Path,
        cancel: Event,
        report=None,
    ) -> str:
        options.validate()
        check_cancel(cancel)
        if options.engine == "edge" and not options.allow_online:
            raise WorkflowError("voice.consent_required")
        if options.engine == "edge":
            network_policy().require_internet()
        voice = self.voice(language, options, cancel)
        parts = [
            part.strip() for part in re.split(r"(?<=[.!?;,:…])\s+", text.strip()) if part.strip()
        ]
        if not parts:
            raise WorkflowError("voice.empty")
        if options.engine == "edge":
            parts = [text.strip()]
        try:
            with TemporaryDirectory(prefix=".speech-", dir=output.parent) as temporary:
                folder = Path(temporary)
                clips = []
                for index, part in enumerate(parts):
                    check_cancel(cancel)
                    raw = folder / f"raw-{index}.{'mp3' if options.engine == 'edge' else 'wav'}"
                    boundaries = []
                    if options.engine == "edge":
                        with network_policy().operation(cancel):
                            boundaries = asyncio.run(
                                self._edge(part, voice, options, raw, cancel, report)
                            )
                    elif options.engine == "piper":
                        self.piper.synthesize(voice, part, raw, cancel)
                    elif options.engine == "vieneu":
                        self.vieneu.synthesize(voice, part, raw, cancel, report)
                    else:
                        locale = next(
                            v["locale"] for v in self.windows_voices(cancel) if v["name"] == voice
                        )
                        ssml = (
                            f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{locale}">'
                            f'<prosody rate="+0%" pitch="+0Hz">{escape(part)}</prosody></speak>'
                        )
                        _windows(
                            {
                                "action": "speak",
                                "voice": voice,
                                "ssml": ssml,
                                "output": str(raw.resolve()),
                            },
                            cancel,
                        )
                    pcm = folder / f"pcm-{index}.wav"
                    speed = 1 + options.rate / 100
                    if options.rate or options.pitch:
                        pitch_factor = 1 + options.pitch / 100
                        tempo = speed / pitch_factor
                        filters = [
                            f"aresample={SAMPLE_RATE}",
                            f"asetrate={round(SAMPLE_RATE * pitch_factor)}",
                            f"aresample={SAMPLE_RATE}",
                        ]
                        while tempo < 0.5:
                            filters.append("atempo=0.5")
                            tempo /= 0.5
                        while tempo > 2:
                            filters.append("atempo=2")
                            tempo /= 2
                        filters.append(f"atempo={tempo:.8f}")
                        _run_export(
                            [
                                ffmpeg_executable(),
                                "-nostdin",
                                "-hide_banner",
                                "-loglevel",
                                "error",
                                "-y",
                                "-i",
                                str(raw),
                                "-af",
                                ",".join(filters),
                                "-ac",
                                "1",
                                "-ar",
                                str(SAMPLE_RATE),
                                "-c:a",
                                "pcm_s16le",
                                str(pcm),
                            ],
                            pcm,
                            cancel,
                        )
                        samples = read_pcm(pcm)
                    else:
                        samples = _decode_pcm(raw, cancel)
                    if not len(samples):
                        raise WorkflowError("voice.empty")
                    if options.engine == "edge" and options.pause_ms and len(boundaries) > 1:
                        pieces = []
                        cursor = 0
                        for boundary in boundaries[:-1]:
                            point = max(
                                cursor, min(len(samples), round(boundary * SAMPLE_RATE / speed))
                            )
                            pieces.append(samples[cursor:point])
                            pieces.append(
                                np.zeros(
                                    round(SAMPLE_RATE * options.pause_ms / 1000), dtype=np.int16
                                )
                            )
                            cursor = point
                        pieces.append(samples[cursor:])
                        samples = np.concatenate(pieces)
                    if index:
                        clips.append(
                            np.zeros(round(SAMPLE_RATE * options.pause_ms / 1000), dtype=np.int16)
                        )
                    clips.append(samples)
                write_pcm(output, np.concatenate(clips))
                return voice
        except WorkflowError:
            raise
        except Exception as exc:
            check_cancel(cancel)
            raise WorkflowError("voice.error", detail=str(exc)[-1500:]) from exc
