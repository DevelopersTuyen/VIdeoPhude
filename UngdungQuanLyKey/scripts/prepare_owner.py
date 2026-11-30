"""Prepare this owner's local connection without exposing any secret to stdout."""

import json
import secrets
import sys
from pathlib import Path

manager_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(manager_root))


def main():
    from video_ai_studio.licensing.storage import LicenseStore

    from key_manager.client import Connection

    protected = LicenseStore("video-o-t-owner-manager", manager_root / ".private/settings.bin")
    data = protected.read()
    values = data.get("connection", {})
    project = manager_root.parent
    notes = project / ".private/licensing/deployment-notes.json"
    public = project / ".private/licensing/public-client.json"
    if not values.get("spreadsheet_url") and notes.exists():
        values["spreadsheet_url"] = json.loads(notes.read_text(encoding="utf-8-sig")).get(
            "spreadsheet_url", ""
        )
    if not values.get("endpoint") and public.exists():
        values["endpoint"] = json.loads(public.read_text(encoding="utf-8-sig")).get("endpoint", "")
    values.setdefault("product_id", "video-o-t")
    values["secret"] = values.get("secret") or secrets.token_hex(32)
    connection = Connection(**values)
    if connection.endpoint:
        connection.validate()
    protected.write({"connection": values, "language": data.get("language", "vi")})
    properties = manager_root / ".private/admin-properties.json"
    properties.write_text(json.dumps({"ADMIN_SECRET": values["secret"]}, indent=2), encoding="utf8")
    print(
        "Owner connection prepared. Secret stays in the private directory; no customer signing key is needed."
    )


if __name__ == "__main__":
    main()
