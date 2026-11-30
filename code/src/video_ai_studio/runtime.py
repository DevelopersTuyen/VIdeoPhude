"""Resolve source and portable application data directories."""

import shutil
import sys
from pathlib import Path


def project_root() -> Path:
    if getattr(sys, "frozen", False):
        root = Path(sys.executable).resolve().parent
        sample = Path(sys._MEIPASS) / "config.example.json"
        if not (root / "config.json").exists() and sample.is_file():
            shutil.copyfile(sample, root / "config.json")
        return root
    return Path(__file__).resolve().parents[3]
