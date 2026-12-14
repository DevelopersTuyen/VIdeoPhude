"""Download ordered original album assets and assemble a resumable local source MP4."""

import json
import math
import re
from pathlib import Path
from urllib.parse import urljoin

from video_ai_studio.domain.workflow import Progress, WorkflowError, check_cancel
from video_ai_studio.media.album import FPS, album_size, join_album, render_album_image
from video_ai_studio.media.image_video import load_image
from video_ai_studio.providers.douyin_album import MAX_IMAGES, asset_url
from video_ai_studio.services.checkpoints import digest, file_digest
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.job_queue import stage_slot
from video_ai_studio.storage.jobs import write_json

MAX_ASSET_BYTES = 150 * 1024 * 1024


def _proof(path, key, name):
    return {"name": name, "key": key, "bytes": path.stat().st_size, "sha256": file_digest(path)}


def _verified(path, proof, key):
    try:
        return (
            proof["key"] == key
            and path.is_file()
            and path.stat().st_size == proof["bytes"]
            and file_digest(path) == proof["sha256"]
        )
    except (KeyError, TypeError, OSError):
        return False


class AlbumCache:
    def __init__(self, directory, identity):
        self.root = Path(directory).resolve()
        self.folder = self.root / "album"
        if not self.folder.resolve().is_relative_to(self.root):
            raise WorkflowError("album.cache_invalid")
        if (
            self.folder.is_dir()
            and not (self.folder / "album.json").exists()
            and any(self.folder.iterdir())
        ):
            raise WorkflowError("album.cache_invalid")
        self.folder.mkdir(exist_ok=True)
        self.work = self.folder / ".render"
        self.work.mkdir(exist_ok=True)
        if not self.folder.resolve().is_relative_to(
            self.root
        ) or not self.work.resolve().is_relative_to(self.folder):
            raise WorkflowError("album.cache_invalid")
        self.index = self.folder / "album.json"
        self.data = {"version": 1, "kind": "Video.O.T.DouyinAlbum", "id": identity, "files": {}}
        if self.index.exists():
            try:
                if self.index.stat().st_size > 1024 * 1024:
                    raise ValueError()
                saved = json.loads(self.index.read_text(encoding="utf8"))
                if (
                    saved["version"] != 1
                    or saved["kind"] != self.data["kind"]
                    or saved["id"] != identity
                    or not isinstance(saved["files"], dict)
                ):
                    raise ValueError()
                self.data = saved
            except (ValueError, OSError, TypeError, KeyError) as error:
                raise WorkflowError("album.cache_invalid") from error
        self.save()

    def save(self):
        write_json(self.index, self.data)

    def path(self, name):
        if not re.fullmatch(
            r"(?:[0-9]{3}\.(?:jpg|png|webp|avif|bmp)|music\.(?:mp3|m4a|ogg|wav|aac|media)|\.render/(?:part-[0-9]{3}\.mp4))",
            name,
        ):
            raise WorkflowError("album.cache_invalid")
        path = self.folder / name
        if not path.resolve().is_relative_to(self.folder):
            raise WorkflowError("album.cache_invalid")
        return path

    def cached(self, slot, key):
        row = self.data["files"].get(slot)
        if not isinstance(row, dict) or not isinstance(row.get("name"), str):
            return None
        path = self.path(row["name"])
        return path if _verified(path, row, key) else None

    def mark(self, slot, key, path):
        name = path.relative_to(self.folder).as_posix()
        self.data["files"][slot] = _proof(path, key, name)
        self.save()


def _fetch(client, urls, output, cancel, *, maximum=MAX_ASSET_BYTES):
    import httpx

    for candidate in urls:
        url = asset_url(candidate)
        if not url:
            continue
        try:
            for _ in range(6):
                check_cancel(cancel)
                network_policy().require_internet()
                with client.stream("GET", url) as response:
                    if response.is_redirect:
                        url = asset_url(urljoin(url, response.headers.get("location", "")))
                        if not url:
                            break
                        continue
                    response.raise_for_status()
                    total = 0
                    with output.open("wb") as target:
                        for data in response.iter_bytes(65536):
                            check_cancel(cancel)
                            network_policy().require_internet()
                            total += len(data)
                            if total > maximum:
                                raise WorkflowError("album.asset_too_large")
                            target.write(data)
                    if total:
                        check_cancel(cancel)
                        return
                    break
        except httpx.HTTPError:
            check_cancel(cancel)
            network_policy().require_internet()
            continue
    raise WorkflowError("album.asset_failed", name=output.stem)


def _image_extension(path):
    from PIL import Image

    # Decode before committing a received file; reject HTML/errors disguised as images.
    load_image(path, maximum=32)
    with Image.open(path) as image:
        extension = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp", "AVIF": "avif", "BMP": "bmp"}.get(
            image.format
        )
    if extension is None:
        raise WorkflowError("album.images_unavailable")
    return extension


def _music_info(path):
    import av

    try:
        with av.open(str(path), options={"protocol_whitelist": "file,pipe,crypto"}) as media:
            if not media.streams.audio:
                raise ValueError()
            stream = media.streams.audio[0]
            duration = (
                float(stream.duration * stream.time_base)
                if stream.duration and stream.time_base
                else media.duration / av.time_base
                if media.duration
                else None
            )
            if duration is None or not math.isfinite(duration) or not 0.1 <= duration <= 1800:
                raise ValueError()
            extension = {
                "mp3": "mp3",
                "aac": "m4a",
                "opus": "ogg",
                "vorbis": "ogg",
                "pcm_s16le": "wav",
            }.get(stream.codec_context.name, "media")
            # Do not label a raw ADTS AAC file as MP4/M4A.
            if media.format.name == "aac":
                extension = "aac"
            elif media.format.name == "mp3":
                extension = "mp3"
            next(media.decode(audio=0))
            return duration, extension
    except (ValueError, OSError, StopIteration, av.error.FFmpegError) as error:
        raise WorkflowError("album.music_invalid") from error


def download_album(metadata, directory, quality, report, cancel):
    import httpx
    from PIL import Image, ImageOps

    from video_ai_studio.media.subtitles import ffmpeg_executable

    check_cancel(cancel)
    network_policy().require_internet()
    ffmpeg_executable()
    album, identity = metadata.get("_album", {}), str(metadata.get("id", ""))
    images = album.get("images", [])
    if not re.fullmatch(r"[0-9]{1,25}", identity) or not 1 <= len(images) <= MAX_IMAGES:
        raise WorkflowError("album.images_unavailable")
    if not album.get("music_urls"):
        raise WorkflowError("album.music_unavailable")
    cache = AlbumCache(directory, identity)
    cache.data["title"] = str(metadata.get("title", ""))[:12000]

    def progress(value, message, **params):
        check_cancel(cancel)
        report(
            Progress(
                "download", percent=max(1, min(99, round(value))), message=message, params=params
            )
        )

    paths = []
    with (
        network_policy().operation(cancel),
        httpx.Client(
            headers=metadata.get("http_headers", {}),
            follow_redirects=False,
            timeout=httpx.Timeout(20, read=10),
        ) as client,
    ):
        for index, item in enumerate(images, 1):
            check_cancel(cancel)
            progress(40 * (index - 1) / len(images), "album.image", count=index, total=len(images))
            key, slot = digest([identity, item["key"]]), f"image-{index:03d}"
            path = cache.cached(slot, key)
            if path is None:
                partial = cache.folder / f"{index:03d}.part"
                _fetch(client, item["urls"], partial, cancel, maximum=50 * 1024 * 1024)
                extension = _image_extension(partial)
                path = cache.folder / f"{index:03d}.{extension}"
                partial.replace(path)
                cache.mark(slot, key, path)
            paths.append(path)
        progress(41, "album.music")
        music_key = digest([identity, album.get("music_key")])
        music = cache.cached("music", music_key)
        if music is None:
            partial = cache.folder / "music.part"
            _fetch(client, album["music_urls"], partial, cancel)
            duration, extension = _music_info(partial)
            music = cache.folder / f"music.{extension}"
            partial.replace(music)
            cache.mark("music", music_key, music)
        else:
            duration, _ = _music_info(music)
    check_cancel(cancel)
    first = load_image(paths[0])
    width, height = album_size(first, quality)
    first.close()
    frames = max(len(paths), math.ceil(duration * FPS))
    signature = digest(
        {
            "version": 1,
            "frames": frames,
            "size": [width, height],
            "images": [
                cache.data["files"][f"image-{i:03d}"]["sha256"] for i in range(1, len(paths) + 1)
            ],
            "music": cache.data["files"]["music"]["sha256"],
        }
    )
    output = cache.root / "source.mp4"
    if _verified(output, cache.data.get("video", {}), signature):
        progress(99, "album.ready")
        return output
    entries, timing = [], []
    for index, path in enumerate(paths, 1):
        begin, end = round((index - 1) * frames / len(paths)), round(index * frames / len(paths))
        count = end - begin
        key = digest(
            [1, cache.data["files"][f"image-{index:03d}"]["sha256"], count, width, height, FPS]
        )
        slot, name = f"part-{index:03d}", f".render/part-{index:03d}.mp4"
        part = cache.cached(slot, key)

        def part_progress(percent):
            progress(
                45 + 50 * (index - 1 + percent / 100) / len(paths),
                "album.render",
                count=index,
                total=len(paths),
            )

        if part is None:
            check_cancel(cancel)
            picture = load_image(path)
            canvas = Image.new("RGB", (width, height), "black")
            layer = ImageOps.contain(
                picture.convert("RGB"), (width, height), Image.Resampling.LANCZOS
            )
            canvas.paste(layer, ((width - layer.width) // 2, (height - layer.height) // 2))
            frame_path = cache.work / f"frame-{index:03d}.png"
            canvas.save(frame_path)
            picture.close()
            part = cache.path(name)
            with stage_slot("export", cancel, report, "download"):
                render_album_image(frame_path, count, part, cancel, part_progress)
            cache.mark(slot, key, part)
        entries.append(part.name)
        timing.append({"image": path.name, "start": begin / FPS, "end": end / FPS})
        part_progress(100)
    progress(96, "album.join")
    staged = cache.work / "source.mp4"
    with stage_slot("export", cancel, report, "download"):
        join_album(
            cache.work,
            entries,
            music,
            frames,
            staged,
            cancel,
            lambda percent: progress(96 + percent * 0.03, "album.join"),
        )
    check_cancel(cancel)
    staged.replace(output)
    cache.data.update(
        duration=frames / FPS,
        width=width,
        height=height,
        timing=timing,
        video=_proof(output, signature, "source.mp4"),
    )
    cache.save()
    progress(99, "album.ready")
    return output
