"""Atomic local research history, idea library and Windows-protected search credentials."""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from video_ai_studio.domain.content import ResearchResults, VideoReference, utc_now, video_url
from video_ai_studio.licensing.storage import LicenseStore
from video_ai_studio.storage.jobs import write_json


class ContentStore:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.directory = self.root / "cache" / "content-research"
        self.credentials = LicenseStore(
            "content-search", self.root / ".private" / "content-search.bin"
        )

    def key(self):
        return self.credentials.read().get("brave_key", "")

    def save_key(self, key):
        self.credentials.write({"brave_key": key.strip()})

    def save_search(self, results: ResearchResults):
        self.directory.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(
            json.dumps(asdict(results.query), sort_keys=True).encode()
        ).hexdigest()
        write_json(self.directory / (digest + ".json"), results.to_dict())
        # Bounded history, never touch the separate idea library.
        for path in sorted(
            self.directory.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True
        )[100:]:
            path.unlink(missing_ok=True)

    def history(self):
        rows = []
        for path in sorted(
            self.directory.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True
        )[:100]:
            try:
                rows.append(ResearchResults.from_dict(json.loads(path.read_text(encoding="utf8"))))
            except (OSError, ValueError, KeyError, TypeError):
                continue
        return rows

    @property
    def library_path(self):
        return self.root / "ideas.json"

    def library(self):
        try:
            data = json.loads(self.library_path.read_text(encoding="utf8"))
            return {
                k: v
                for k, v in data.items()
                if isinstance(v, dict) and video_url(v.get("url", ""), v.get("platform", ""))
            }
        except (OSError, ValueError, TypeError, AttributeError):
            return {}

    def save_idea(self, item: VideoReference, notes="", state="todo"):
        if state not in {"todo", "doing", "done"} or not video_url(item.url, item.platform):
            raise ValueError("Invalid idea")
        library = self.library()
        library[item.identity] = asdict(item) | {
            "notes": notes[:5000],
            "state": state,
            "saved_at": utc_now(),
        }
        self.root.mkdir(parents=True, exist_ok=True)
        write_json(self.library_path, library)

    def remove_idea(self, identity):
        library = self.library()
        library.pop(identity, None)
        write_json(self.library_path, library)
