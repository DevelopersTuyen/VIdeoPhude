"""Atomic local research history, idea library and Windows-protected search credentials."""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from video_ai_studio.domain.content import (
    RESEARCH_PLATFORMS,
    ResearchResults,
    VideoReference,
    utc_now,
    video_url,
)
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

    @property
    def preferences_path(self):
        # Keep UI preferences outside search history so history pruning/parsing ignores them.
        return self.root / "cache" / "discovery-preferences.json"

    @staticmethod
    def clean_preferences(data):
        if not isinstance(data, dict):
            return {}
        cleaned = {}
        platforms = data.get("platforms")
        if isinstance(platforms, list) and all(
            isinstance(p, str) and p in RESEARCH_PLATFORMS for p in platforms
        ):
            cleaned["platforms"] = list(dict.fromkeys(platforms))
        for key, choices in (
            ("country", {"VN", "US", "CN", "ALL"}),
            ("language", {"vi", "en", "zh"}),
            ("search_language", {"original", "vi", "en", "zh", "all"}),
        ):
            if isinstance(data.get(key), str) and data[key] in choices:
                cleaned[key] = data[key]
        if type(data.get("days")) is int and data["days"] in {0, 7, 30}:
            cleaned["days"] = data["days"]
        if type(data.get("limit")) is int and 1 <= data["limit"] <= 20:
            cleaned["limit"] = data["limit"]
        allowed = data.get("allowed_platforms")
        if isinstance(allowed, list) and all(
            isinstance(p, str) and p in RESEARCH_PLATFORMS for p in allowed
        ):
            cleaned["allowed_platforms"] = list(dict.fromkeys(allowed))
        return cleaned

    def search_preferences(self):
        try:
            return self.clean_preferences(
                json.loads(self.preferences_path.read_text(encoding="utf8"))
            )
        except (OSError, ValueError, TypeError):
            return {}

    def save_search_preferences(self, data):
        self.preferences_path.parent.mkdir(parents=True, exist_ok=True)
        write_json(self.preferences_path, self.clean_preferences(data))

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
