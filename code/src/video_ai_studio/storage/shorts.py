"""Durable highlight drafts and bounded recent projects."""

import json
from dataclasses import asdict
from pathlib import Path

from video_ai_studio.domain.shorts import ShortsProject, shorts_project
from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.storage.jobs import write_json


class ShortsStore:
    def __init__(self, root):
        self.directory = Path(root) / "cache" / "shorts-projects"

    def project_dir(self, project):
        project.validate()
        return self.directory / project.id

    def save(self, project):
        folder = self.project_dir(project)
        folder.mkdir(parents=True, exist_ok=True)
        write_json(folder / "project.json", {"kind": "shorts-v1", "project": asdict(project)})
        write_json(self.directory / "active.json", {"id": project.id})

    def load(self, identifier=None):
        if identifier is None:
            identifier = json.loads((self.directory / "active.json").read_text(encoding="utf8"))[
                "id"
            ]
        path = self.project_dir(ShortsProject(id=identifier)) / "project.json"
        if path.stat().st_size > 12 * 1024**2:
            raise WorkflowError("shorts.invalid")
        project = shorts_project(json.loads(path.read_text(encoding="utf8")))
        if project.id != identifier:
            raise WorkflowError("shorts.invalid")
        return project

    def recent(self):
        records = []
        for path in self.directory.glob("*/project.json"):
            try:
                project = self.load(path.parent.name)
                records.append(
                    {
                        "id": project.id,
                        "title": project.title or Path(project.source).name,
                        "mtime": path.stat().st_mtime,
                    }
                )
            except (OSError, ValueError, KeyError, TypeError, WorkflowError):
                continue
        return sorted(records, key=lambda r: r["mtime"], reverse=True)[:50]
