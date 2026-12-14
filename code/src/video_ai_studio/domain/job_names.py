"""Readable task labels without changing stable IDs or source metadata."""

import re
from datetime import UTC, datetime


def job_name(info, created_at: str) -> str:
    try:
        stamp = datetime.fromisoformat(created_at)
        stamp = (stamp if stamp.tzinfo else stamp.replace(tzinfo=UTC)).astimezone()
        date = stamp.strftime("%d/%m/%Y %H:%M:%S")
    except (TypeError, ValueError, OverflowError, OSError):
        date = ""
    parts = ["Video", date]
    if info.duration and info.duration > 0:
        seconds = round(info.duration)
        hours, rest = divmod(seconds, 3600)
        minutes, seconds = divmod(rest, 60)
        parts.append(
            f"{hours:02}:{minutes:02}:{seconds:02}" if hours else f"{minutes:02}:{seconds:02}"
        )
    title = " ".join(info.title.split())
    if title and title.lower() != "video" and not re.fullmatch(r"[\d\W_]+|[a-fA-F\d]{20,}", title):
        parts.append(title[:160])
    return " • ".join(part for part in parts if part)
