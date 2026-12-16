# Portable Windows directory; includes the small local OCR detector, no LLM/Whisper weights.
from pathlib import Path
import os
import subprocess
import sys
import deno
from PyInstaller.utils.hooks import collect_data_files, copy_metadata

project = Path(SPECPATH)
subprocess.run(
    [sys.executable, "-X", "utf8", str(project / "scripts" / "prepare_branding.py")],
    check=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
)
datas = [(str(project / "config.example.json"), ".")]
datas += [(str(project / "src/video_ai_studio/assets/vieneu-runtime.json"), "video_ai_studio/assets")]
datas += [(str(project / "src/video_ai_studio/assets/vieneu-worker.py"), "video_ai_studio/assets")]
datas += [(str(project / "src/video_ai_studio/assets/logo.png"), "video_ai_studio/assets")]
datas += [(str(project / "src/video_ai_studio/assets/bg.png"), "video_ai_studio/assets")]
for asset in ("animal-stage-2d.html", "animal-cast-2d.png", "template-demo.png", "template-demo.json", "image-model-license.txt"):
    datas += [(str(project / "src/video_ai_studio/assets" / asset), "video_ai_studio/assets")]
for asset in (project / "src/video_ai_studio/assets").glob("cartoon*"):
    if asset.suffix in {".png", ".gif"}:
        datas += [(str(asset), "video_ai_studio/assets")]
datas += [(str(project / "src/video_ai_studio/assets/blender-scene-worker.py"), "video_ai_studio/assets")]
datas += [(str(project / "src/video_ai_studio/assets/blender-worker-license.txt"), "video_ai_studio/assets")]
datas += [(str(project / "src/video_ai_studio/assets/actor-stage-garden.svg"), "video_ai_studio/assets")]
support_qr = project / "src/video_ai_studio/assets/support-qr.png"
if not support_qr.is_file():
    raise SystemExit("Missing original support QR: save qr.png in the project root before building.")
datas += [(str(support_qr), "video_ai_studio/assets")]
datas += [(str(project / "src/video_ai_studio/providers/douyin_guest.js"), "video_ai_studio/providers")]
datas += copy_metadata("video-ai-studio")
for package in ("faster_whisper", "imageio_ffmpeg", "yt_dlp_ejs", "rapidocr_onnxruntime"):
    datas += collect_data_files(package)
for distribution in ("faster-whisper", "huggingface-hub", "tokenizers", "yt-dlp", "yt-dlp-ejs", "edge-tts", "aiohttp", "cryptography", "cffi"):
    datas += copy_metadata(distribution)
binaries = [(deno.find_deno_bin(), "bin")]
policy_module = project / "src/video_ai_studio/licensing/_build_policy.py"
original_policy = policy_module.read_bytes()
subprocess.run(
    [sys.executable, "-X", "utf8", str(project / "scripts/prepare_license_build.py")],
    check=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
)
try:
    analysis = Analysis(
        [str(project / "launcher.py")], pathex=[str(project / "src")],
        binaries=binaries, datas=datas, hiddenimports=["deno"],
        excludes=["pytest", "ruff", "tkinter", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineCore"],
        noarchive=False,
    )
    # Qt's OpenSSL TLS plugin needs libcrypto/libssl-3-x64, which PySide6 does not ship: PyInstaller
    # then copies whatever is first on PATH (XAMPP, Git ucrt64...), and a foreign build crashes the app.
    # Without the plugin Qt uses Windows Schannel; Python's ssl keeps its own libcrypto-3.dll.
    foreign_tls = {"qopensslbackend.dll", "libcrypto-3-x64.dll", "libssl-3-x64.dll"}
    analysis.binaries = [
        entry for entry in analysis.binaries if Path(entry[0]).name.lower() not in foreign_tls
    ]
    pyz = PYZ(analysis.pure)
    exe = EXE(pyz, analysis.scripts, [], exclude_binaries=True, name="Video.O.T", debug=False,
        bootloader_ignore_signals=False, strip=False, upx=False, console=False,
        icon=str(project / "src/video_ai_studio/assets/app.ico"), version=str(project / "windows-version.txt"))
    collection = COLLECT(exe, analysis.binaries, analysis.datas, strip=False, upx=False, name="VideoAIStudio")
finally:
    policy_module.write_bytes(original_policy)
