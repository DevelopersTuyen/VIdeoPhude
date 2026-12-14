"""Keep completed export phases across shutdown; commit revisions only after success."""

import json
import shutil
from copy import deepcopy
from dataclasses import asdict

from video_ai_studio.services.checkpoints import digest, file_digest, file_identity
from video_ai_studio.storage.jobs import write_json


class ExportWorkspace:
    def __init__(self, result, segments):
        from video_ai_studio.services.export_checkpoint import CHUNK_SECONDS

        options = asdict(result.options)
        for profile in options["audio"]["speakers"]:
            profile.pop("name", None)  # Renaming a character does not change rendered audio.
        signature = {
            "version": 2,
            "chunk_seconds": CHUNK_SECONDS,
            "source": file_identity(result.video_path),
            "options": options,
            "segments": [asdict(cue) for cue in segments],
            "language": result.source_language,
        }
        if result.options.audio.music_path:
            from pathlib import Path

            signature["music"] = file_identity(Path(result.options.audio.music_path).expanduser())
        # Optional features must keep pre-upgrade chunks when their rendered effect is disabled.
        variants = [deepcopy(options)]
        if not options["overlay"]["enabled"]:
            legacy = deepcopy(options)
            legacy.pop("overlay")
            variants.append(legacy)
        keys = []
        for variant in variants:
            appearances = [dict(variant["appearance"])]
            if not variant["appearance"]["auto_cover"]:
                legacy = dict(variant["appearance"])
                for field in ("auto_cover", "cover_search_height_percent", "cover_padding_percent"):
                    legacy.pop(field)
                appearances.append(legacy)
            for appearance in appearances:
                variant["appearance"] = appearance
                signature["options"] = variant
                keys.insert(0, digest(signature))
                if appearance.get("vertical_position_percent") == 100:
                    variant["appearance"] = {
                        key: value
                        for key, value in appearance.items()
                        if key != "vertical_position_percent"
                    }
                    keys.insert(0, digest(signature))
        self.root = result.output_dir.resolve()
        self.key, self.files = keys[0], {}
        for key in keys:
            folder = self.root / ".export-work" / key[:16]
            if not folder.resolve().is_relative_to(self.root):
                raise ValueError("Export workspace is outside the job")
            try:
                data = json.loads((folder / "checkpoint.json").read_text(encoding="utf8"))
                if (
                    data["version"] == 1
                    and data["fingerprint"] == key
                    and isinstance(data["files"], dict)
                ):
                    self.key, self.files = key, data["files"]
                    break
            except (OSError, ValueError, KeyError, TypeError):
                pass
        # Keep nested FFmpeg/atomic-write paths below legacy Windows path limits.
        self.path = self.root / ".export-work" / self.key[:16]
        self.path.mkdir(parents=True, exist_ok=True)
        if not self.path.resolve().is_relative_to(self.root):
            raise ValueError("Export workspace is outside the job")
        self.receipt = self.path / "checkpoint.json"

    def __enter__(self):
        return self

    def __exit__(self, *args):
        # A failed/cancelled phase must leave completed phases available for Resume.
        return False

    def artifact(self, name):
        if not name or "/" in name or "\\" in name or name in {".", ".."}:
            raise ValueError("Invalid checkpoint filename")
        return self.path / name

    def valid(self, name):
        proof = self.files.get(name)
        path = self.artifact(name)
        try:
            return (
                isinstance(proof, dict)
                and path.is_file()
                and path.stat().st_size == proof["bytes"]
                and file_digest(path) == proof["sha256"]
            )
        except (OSError, KeyError, TypeError):
            return False

    def mark(self, name):
        path = self.artifact(name)
        if not path.is_file() or not path.stat().st_size:
            raise ValueError("Export phase did not produce a complete file")
        self.files[name] = {"bytes": path.stat().st_size, "sha256": file_digest(path)}
        write_json(self.receipt, {"version": 1, "fingerprint": self.key, "files": self.files})

    def commit(self, revision):
        revision.mkdir()
        for name in (
            "subtitles.srt",
            "segments.json",
            "transcript.txt",
            "subtitled.mp4",
            "narration.wav",
            "voice-alignment.json",
            "album-overlay.json",
            "album-images",
        ):
            source = self.artifact(name)
            if source.is_file() or (name == "album-images" and source.is_dir()):
                source.rename(revision / name)

    def cleanup(self):
        resolved = self.path.resolve()
        if resolved != self.root and resolved.is_relative_to(self.root / ".export-work"):
            shutil.rmtree(resolved, ignore_errors=True)
