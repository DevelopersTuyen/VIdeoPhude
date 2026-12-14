"""Export derived album images beside a video revision, preserving received originals."""

import json
import re
from dataclasses import asdict

from video_ai_studio.domain.workflow import Progress, WorkflowError, check_cancel
from video_ai_studio.media.caption_cover import framed_image
from video_ai_studio.media.clips import frame_size
from video_ai_studio.media.image_video import load_image
from video_ai_studio.media.video_overlay import overlay_image
from video_ai_studio.services.checkpoints import digest, file_digest
from video_ai_studio.storage.jobs import write_json


def export_album_images(result, workspace, cancel, report):
    from PIL import Image, ImageOps

    source = result.output_dir / "album"
    metadata = source / "album.json"
    try:
        if metadata.stat().st_size > 1024 * 1024 or not source.resolve().is_relative_to(
            result.output_dir.resolve()
        ):
            raise ValueError()
        index = json.loads(metadata.read_text(encoding="utf8"))
        width, height = index["width"], index["height"]
        if any(type(value) is not int or not 1 <= value <= 4096 for value in (width, height)):
            raise ValueError()
        count = result.info.image_count
        if not 1 <= count <= 100:
            raise ValueError()
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise WorkflowError("cover.album_changed") from error
    folder = workspace.artifact("album-images")
    folder.mkdir(exist_ok=True)
    if not folder.resolve().is_relative_to(workspace.path):
        raise WorkflowError("cover.album_changed")
    marker = workspace.artifact("album-overlay.json")
    data = {"version": 1, "overlay": asdict(result.options.overlay), "files": {}}
    if workspace.valid(marker.name):
        try:
            saved = json.loads(marker.read_text(encoding="utf8"))
            if saved["version"] == 1 and isinstance(saved["files"], dict):
                data = saved
        except (ValueError, OSError, KeyError, TypeError):
            pass
    final_width, final_height = frame_size(result.options.clip) or (width, height)
    for number in range(1, count + 1):
        check_cancel(cancel)
        try:
            row = index["files"][f"image-{number:03d}"]
            name = row["name"]
            if not re.fullmatch(r"[0-9]{3}\.(?:jpg|png|webp|avif|bmp)", name):
                raise ValueError()
            original = source / name
            if (
                not original.resolve().is_relative_to(source.resolve())
                or original.stat().st_size != row["bytes"]
                or file_digest(original) != row["sha256"]
            ):
                raise ValueError()
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise WorkflowError("cover.album_changed") from error
        target = folder / f"{number:03d}.png"
        signature = digest(
            [
                row["sha256"],
                asdict(result.options.overlay),
                asdict(result.options.clip),
                width,
                height,
            ]
        )
        cached = data["files"].get(target.name, {})
        valid = (
            cached.get("key") == signature
            and target.is_file()
            and cached.get("bytes") == target.stat().st_size
            and cached.get("sha256") == file_digest(target)
        )
        if not valid:
            picture = load_image(original)
            canvas = Image.new("RGB", (width, height), "black")
            layer = ImageOps.contain(picture.convert("RGB"), canvas.size, Image.Resampling.LANCZOS)
            canvas.paste(layer, ((width - layer.width) // 2, (height - layer.height) // 2))
            framed = framed_image(canvas, final_width, final_height, result.options.clip)
            painted = overlay_image(framed, result.options.overlay)
            temporary = target.with_name(f".{number:03d}.tmp.png")
            try:
                painted.save(temporary, format="PNG")
                check_cancel(cancel)
                temporary.replace(target)
            finally:
                temporary.unlink(missing_ok=True)
                picture.close()
            data["files"][target.name] = {
                "key": signature,
                "bytes": target.stat().st_size,
                "sha256": file_digest(target),
            }
            write_json(marker, data)
            workspace.mark(marker.name)
        report(
            Progress(
                "subtitles",
                percent=99,
                message="cover.album_export",
                params={"count": number, "total": count},
            )
        )
    write_json(
        folder / "details.json",
        {
            "overlay": asdict(result.options.overlay),
            "size": [final_width, final_height],
            "count": count,
        },
    )
