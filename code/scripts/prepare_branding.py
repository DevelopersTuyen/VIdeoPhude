"""Preserve the supplied PNG and generate a multi-size Windows icon/version resource."""

import struct
import tomllib
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage, QPainter


def write_changed(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.is_file() or path.read_bytes() != data:
        path.write_bytes(data)


def main() -> None:
    project = Path(__file__).resolve().parents[1]
    source = project.parent / "logo.png"
    image = QImage(str(source))
    if image.isNull():
        raise SystemExit(f"Could not read application logo: {source}")
    assets = project / "src" / "video_ai_studio" / "assets"
    write_changed(assets / "logo.png", source.read_bytes())
    # Main window background artwork, copied byte-for-byte like the logo.
    background = project.parent / "bg.png"
    if background.is_file():
        if QImage(str(background)).isNull():
            raise SystemExit(f"Could not read background image: {background}")
        write_changed(assets / "bg.png", background.read_bytes())
    elif not (assets / "bg.png").is_file():
        raise SystemExit(f"Missing background image: {background}")
    # Contact QR must be the original bitmap, never a regenerated approximation.
    qr = project.parent / "qr.png"
    if qr.is_file():
        if QImage(str(qr)).isNull():
            raise SystemExit(f"Could not read support QR image: {qr}")
        write_changed(assets / "support-qr.png", qr.read_bytes())
    sizes = (16, 24, 32, 48, 64, 128, 256)
    payloads = []
    for size in sizes:
        canvas = QImage(size, size, QImage.Format.Format_ARGB32)
        canvas.fill(Qt.GlobalColor.transparent)
        scaled = image.scaled(
            size,
            size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        painter = QPainter(canvas)
        painter.drawImage((size - scaled.width()) // 2, (size - scaled.height()) // 2, scaled)
        painter.end()
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        if not canvas.save(buffer, "PNG"):
            raise RuntimeError("Could not encode application icon")
        payloads.append(bytes(buffer.data()))
    offset = 6 + len(sizes) * 16
    entries = []
    for size, payload in zip(sizes, payloads, strict=True):
        entries.append(
            struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(payload), offset)
        )
        offset += len(payload)
    write_changed(
        assets / "app.ico",
        struct.pack("<HHH", 0, 1, len(sizes)) + b"".join(entries) + b"".join(payloads),
    )
    version = tomllib.loads((project / "pyproject.toml").read_text(encoding="utf8"))["project"][
        "version"
    ]
    numbers = tuple(map(int, version.split("."))) + (0,)
    resource = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers!r}, prodvers={numbers!r}, mask=0x3f,
    flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [
    StringStruct('FileDescription', 'Video.O.T'),
    StringStruct('FileVersion', '{version}'),
    StringStruct('InternalName', 'Video.O.T'),
    StringStruct('OriginalFilename', 'Video.O.T.exe'),
    StringStruct('ProductName', 'Video.O.T'),
    StringStruct('ProductVersion', '{version}')
  ])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])]
)
"""
    write_changed(project / "windows-version.txt", resource.encode("utf8"))
    print("Prepared Video.O.T logo, background, Windows icon and version metadata.")


if __name__ == "__main__":
    main()
