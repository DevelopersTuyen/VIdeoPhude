"""Local source-text detection and per-cue cover geometry, independent of Qt."""

import math
import os
from dataclasses import replace
from pathlib import Path

from video_ai_studio.domain.workflow import WorkflowError, check_cancel


def search_bounds(width, height, appearance):
    band = max(1, round(height * appearance.cover_search_height_percent / 100))
    top = round((height - band) * appearance.vertical_position_percent / 100)
    return 0, top, width, top + band


def framed_image(image, width, height, clip=None):
    """Mirror export cropping/padding before detecting text in output coordinates."""
    from PIL import Image, ImageOps

    if clip is None or clip.aspect == "original":
        return image.resize((width, height), Image.Resampling.BILINEAR)
    if clip.framing == "crop":
        return ImageOps.fit(
            image,
            (width, height),
            Image.Resampling.BILINEAR,
            centering=(clip.position_x / 100, clip.position_y / 100),
        )
    fit = min(width / image.width, height / image.height)
    size = tuple(max(2, round(value * fit / 2) * 2) for value in image.size)
    resized = image.resize(size, Image.Resampling.BILINEAR)
    canvas = Image.new("RGB", (width, height), "black")
    canvas.paste(resized, ((width - size[0]) // 2, (height - size[1]) // 2))
    return canvas


class SourceTextDetector:
    """PP-OCRv4 detector only. Bundled ONNX weights, CPU, no runtime downloads."""

    def __init__(self):
        try:
            import rapidocr_onnxruntime
            from rapidocr_onnxruntime.ch_ppocr_det import TextDetector
            from rapidocr_onnxruntime.utils import read_yaml, update_model_path

            config = update_model_path(
                read_yaml(Path(rapidocr_onnxruntime.__file__).parent / "config.yaml")
            )["Det"]
            config.update(
                intra_op_num_threads=2,
                inter_op_num_threads=1,
                use_cuda=False,
                use_dml=False,
                # Bound panoramas/narrow search strips instead of upscaling their short side.
                limit_type="max",
                limit_side_len=960,
            )
            self._detector = TextDetector(config)
        except Exception as error:
            raise WorkflowError("appearance.detector_failed", detail=str(error)[:300]) from error

    def detect(self, image, appearance, cancel):
        import numpy as np

        check_cancel(cancel)
        bounds = search_bounds(image.width, image.height, appearance)
        crop = image.crop(bounds)
        try:
            boxes, _ = self._detector(np.asarray(crop.convert("RGB"))[:, :, ::-1].copy())
        except Exception as error:
            raise WorkflowError("appearance.detector_failed", detail=str(error)[:300]) from error
        check_cancel(cancel)
        if boxes is None or not len(boxes):
            return None
        xs, ys = boxes[:, :, 0], boxes[:, :, 1] + bounds[1]
        return (
            max(0, math.floor(float(xs.min()))),
            max(0, math.floor(float(ys.min()))),
            min(image.width, math.ceil(float(xs.max()))),
            min(image.height, math.ceil(float(ys.max()))),
        )


def union_boxes(first, second):
    if first is None:
        return second
    if second is None:
        return first
    return (
        min(first[0], second[0]),
        min(first[1], second[1]),
        max(first[2], second[2]),
        max(first[3], second[3]),
    )


def detect_cue_boxes(video, segments, width, height, appearance, cancel, clip=None, progress=None):
    """Union sampled text bounds per cue; sample gaps <= .75s plus both cue edges."""
    import av

    check_cancel(cancel)
    if not segments:
        return []
    detector = SourceTextDetector()
    offset = clip.start if clip is not None else 0
    samples = []
    for index, cue in enumerate(segments):
        duration = cue.end - cue.start
        count = max(1, math.ceil(duration / 0.75))
        inset = min(0.03, duration / 4)
        times = {cue.start + inset, cue.end - inset}
        times.update(cue.start + duration * (part + 0.5) / count for part in range(count))
        samples.extend((offset + value, index) for value in times)
    samples.sort()
    found = [None] * len(segments)
    with av.open(str(video), options={"protocol_whitelist": "file,pipe,crypto"}) as media:
        frames, last_target, frame, pending = None, -math.inf, None, None
        detected_pts, detected_box = None, None
        for number, (target, index) in enumerate(samples):
            check_cancel(cancel)
            if frames is None or target - last_target > 3:
                media.seek(round(target * av.time_base), backward=True)
                frames = iter(media.decode(video=0))
                frame, pending = None, None
            # Use the frame at/before the sample, not the first frame of the next cue.
            while pending is None or pending.time <= target + 0.000001:
                check_cancel(cancel)
                if pending is not None:
                    frame = pending
                pending = next(frames, None)
                if pending is None:
                    break
                if pending.time is None:
                    pending = None
            selected = frame if frame is not None else pending
            if selected is not None:
                if selected.pts != detected_pts:
                    image = framed_image(selected.to_image(), width, height, clip)
                    detected_box = detector.detect(image, appearance, cancel)
                    detected_pts = selected.pts
                found[index] = union_boxes(found[index], detected_box)
            last_target = target
            if progress is not None:
                progress(round((number + 1) * 100 / len(samples)))
    return found


def adaptive_geometry(cue, width, height, appearance, source_box=None):
    """Fit the translated cue, expanding to include source text even when it is wider."""
    from PIL import ImageFont

    from video_ai_studio.media.subtitles import caption_geometry

    # Automatic height is per cue; manual width remains the wrapping limit.
    geometry = caption_geometry(
        [cue], width, height, "overlay", replace(appearance, auto_cover=False, height_percent=0)
    )
    font_path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/arial.ttf"
    try:
        font = ImageFont.truetype(str(font_path), geometry.font_size)
    except OSError:
        font = ImageFont.load_default(size=geometry.font_size)
    margin = geometry.margin
    lines = geometry.lines[0] or (" ",)
    box_width = min(width, math.ceil(max(font.getlength(line) for line in lines)) + 2 * margin)
    box_height = min(height, math.ceil(len(lines) * geometry.font_size * 1.4) + 2 * margin)
    padding = round(min(width, height) * appearance.cover_padding_percent / 100)
    if source_box is not None:
        x1, y1, x2, y2 = source_box
        box_width = min(width, max(box_width, x2 - x1 + 2 * padding))
        box_height = min(height, max(box_height, y2 - y1 + 2 * padding))
        left = max(0, min(width - box_width, math.floor((x1 + x2 - box_width) / 2)))
        top = max(0, min(height - box_height, math.floor((y1 + y2 - box_height) / 2)))
    else:
        left = (width - box_width) // 2
        top = round((height - box_height) * appearance.vertical_position_percent / 100)
    return replace(geometry, left=left, top=top, box_width=box_width, box_height=box_height)
