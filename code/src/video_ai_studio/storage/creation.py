"""Atomic creative drafts, approved revisions and named channel profiles."""

import json
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from video_ai_studio.domain.content import utc_now
from video_ai_studio.domain.creation import CreativeProject, channel_profile, creative_project
from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.storage.jobs import write_json


class CreationStore:
    def __init__(self, root):
        self.directory = Path(root) / "cache" / "creative-projects"

    def project_dir(self, project):
        project.validate()
        return self.directory / project.id

    def save(self, project):
        directory = self.project_dir(project)
        directory.mkdir(parents=True, exist_ok=True)
        data = {"kind": "creative-v1", "project": asdict(project)}
        write_json(directory / "project.json", data)
        write_json(self.directory / "active.json", {"id": project.id})
        if project.approved:
            approved = directory / "approved"
            approved.mkdir(exist_ok=True)
            path = approved / (project.approved_hash[:24] + ".json")
            if not path.exists():
                write_json(path, data | {"approved_at": utc_now()})

    def load(self, identifier=None):
        if identifier is None:
            identifier = json.loads((self.directory / "active.json").read_text(encoding="utf8"))[
                "id"
            ]
        directory = self.project_dir(CreativeProject(id=identifier))
        project = creative_project(
            json.loads((directory / "project.json").read_text(encoding="utf8"))
        )
        if project.id != identifier:
            raise WorkflowError("creation.invalid")
        return project

    def profiles(self):
        try:
            data = json.loads((self.directory / "profiles.json").read_text(encoding="utf8"))
            if not isinstance(data, list) or len(data) > 100:
                return []
            result = []
            for item in data:
                profile = channel_profile(item)
                result.append(profile)
            return result
        except (OSError, TypeError, ValueError, WorkflowError):
            return []

    def recent(self):
        rows = []
        for path in self.directory.glob("*/project.json"):
            try:
                if path.stat().st_size > 256000:
                    continue
                project = creative_project(json.loads(path.read_text(encoding="utf8")))
                when = path.stat().st_mtime
                label = (project.title or project.brief or project.id[:8])[:80]
                label += " · " + datetime.fromtimestamp(
                    when, timezone(timedelta(hours=7))
                ).strftime("%d/%m %H:%M")
                rows.append((when, project.id, label))
            except (OSError, ValueError, WorkflowError, TypeError):
                continue
        return [(identifier, label) for _, identifier, label in sorted(rows, reverse=True)[:50]]

    def save_profile(self, profile):
        profile.validate()
        if not profile.name.strip():
            raise WorkflowError("creation.profile_name_required")
        values = [
            p
            for p in self.profiles()
            if p.name.strip().casefold() != profile.name.strip().casefold()
        ]
        if len(values) >= 100:
            raise WorkflowError("creation.invalid")
        self.directory.mkdir(parents=True, exist_ok=True)
        write_json(self.directory / "profiles.json", [asdict(p) for p in [profile, *values]])
