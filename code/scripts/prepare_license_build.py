"""Embed only validated public licensing configuration; never a private signing key."""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from video_ai_studio.licensing.bootstrap import public_policy


def main():
    project = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output", type=Path, default=project / "src/video_ai_studio/licensing/_build_policy.py"
    )
    options = parser.parse_args()
    config = os.environ.get("VOT_LICENSE_CONFIG") or str(
        project.parent / ".private/licensing/public-client.json"
    )
    data = json.loads(Path(config).read_text(encoding="utf-8-sig"))
    public_policy(data)
    data["enabled"] = True
    code = (
        '"""Generated public build policy; no signing secrets."""\n\nPOLICY = ' + repr(data) + "\n"
    )
    options.output.write_text(code, encoding="utf8")
    print("License build mode: enforced, including startup validation.")


if __name__ == "__main__":
    main()
