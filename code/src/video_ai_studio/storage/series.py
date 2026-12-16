"""Local reusable bibles; episode projects retain their own profile snapshot."""

import json
from dataclasses import asdict
from pathlib import Path
from threading import RLock

from video_ai_studio.domain.series import SeriesProfile, series_profile
from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.storage.jobs import write_json

_lock = RLock()


class SeriesStore:
    def __init__(self, root):
        self.directory = Path(root) / "cache" / "creative-series"

    def _path(self, identifier):
        SeriesProfile(id=identifier).validate()
        return self.directory / (identifier + ".json")

    def _read(self, identifier):
        path = self._path(identifier)
        if path.stat().st_size > 128000:
            raise WorkflowError("series.invalid")
        data = json.loads(path.read_text(encoding="utf8"))
        profile = series_profile(data["profile"])
        if data.get("kind") != "creative-series-v1" or profile.id != identifier:
            raise WorkflowError("series.invalid")
        number = data.get("next_episode", 1)
        if type(number) is not int or not 1 <= number <= 100000:
            raise WorkflowError("series.invalid")
        return profile, number

    def load(self, identifier):
        return self._read(identifier)[0]

    def list(self):
        rows = []
        for path in self.directory.glob("*.json"):
            try:
                rows.append((path.stat().st_mtime_ns, self.load(path.stem)))
            except (OSError, ValueError, TypeError, KeyError, WorkflowError):
                continue
        return [profile for _, profile in sorted(rows, key=lambda item: item[0], reverse=True)]

    def save(self, profile):
        profile.validate()
        with _lock:
            profiles = self.list()
            key = " ".join(profile.name.casefold().split())
            if any(
                p.id != profile.id and " ".join(p.name.casefold().split()) == key for p in profiles
            ):
                raise WorkflowError("series.duplicate_name")
            path = self._path(profile.id)
            if not path.exists() and len(profiles) >= 200:
                raise WorkflowError("series.limit")
            number = self._read(profile.id)[1] if path.exists() else 1
            self.directory.mkdir(parents=True, exist_ok=True)
            write_json(
                path,
                {"kind": "creative-series-v1", "profile": asdict(profile), "next_episode": number},
            )

    def reserve_episode(self, profile, *, minimum=1):
        """Allocate within this application; a cancelled draft does not reuse a number."""
        profile.validate()
        if type(minimum) is not int or not 1 <= minimum <= 99999:
            raise WorkflowError("series.limit")
        with _lock:
            if not self._path(profile.id).exists():
                self.save(profile)
            current, number = self._read(profile.id)
            number = max(number, minimum)
            if number >= 100000:
                raise WorkflowError("series.limit")
            write_json(
                self._path(profile.id),
                {
                    "kind": "creative-series-v1",
                    "profile": asdict(current),
                    "next_episode": number + 1,
                },
            )
            return number
