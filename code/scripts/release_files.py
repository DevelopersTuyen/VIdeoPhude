"""Add a quick-start guide and third-party notices to a local portable build."""

import argparse
import subprocess
from importlib.metadata import distributions
from pathlib import Path
from shutil import copyfile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    arguments = parser.parse_args()
    target = arguments.bundle.resolve()
    if not (target / "Video.O.T.exe").is_file():
        raise SystemExit("The portable executable must exist before adding release files.")
    copyfile(Path(__file__).resolve().parents[1] / "portable-readme.txt", target / "README.txt")
    notices = [
        "Third-party notices for the verified Video.O.T runtime and build environment.",
        "This list includes development tools. The small PP-OCRv4 text detector is bundled; LLM and Whisper weights are not included.",
    ]
    for distribution in sorted(
        distributions(), key=lambda item: item.metadata.get("Name", "").lower()
    ):
        metadata = distribution.metadata
        if metadata.get("Name", "").lower() == "video-ai-studio":
            continue
        notices.extend(
            [
                "\n" + "=" * 72,
                f"{metadata.get('Name')} {distribution.version}",
                str(
                    metadata.get("License-Expression")
                    or metadata.get("License")
                    or "See upstream license files."
                ),
            ]
        )
        notices.extend(metadata.get_all("Project-URL") or [])
        for file in distribution.files or []:
            if file.name.lower().startswith(("license", "licence", "copying", "notice")):
                path = Path(distribution.locate_file(file))
                if path.is_file() and path.stat().st_size < 2_000_000:
                    try:
                        notices.append(path.read_text(encoding="utf-8", errors="replace"))
                    except OSError:
                        continue
    from video_ai_studio.media.subtitles import ffmpeg_executable

    details = subprocess.run(
        [ffmpeg_executable(), "-L"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    notices.extend(["\nBundled FFmpeg notice:", details.stdout, details.stderr])
    (target / "THIRD_PARTY_NOTICES.txt").write_text("\n".join(notices), encoding="utf-8")
    print(f"Release guide and notices written to {target}")


if __name__ == "__main__":
    main()
