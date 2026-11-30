# PyInstaller spec for a portable Windows directory, without bundled AI model weights.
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
datas += [(str(project / "src/video_ai_studio/assets/logo.png"), "video_ai_studio/assets")]
datas += [(str(project / "src/video_ai_studio/assets/bg.png"), "video_ai_studio/assets")]
for package in ("faster_whisper", "imageio_ffmpeg", "yt_dlp_ejs"):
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
    pyz = PYZ(analysis.pure)
    exe = EXE(pyz, analysis.scripts, [], exclude_binaries=True, name="Video.O.T", debug=False,
        bootloader_ignore_signals=False, strip=False, upx=False, console=False,
        icon=str(project / "src/video_ai_studio/assets/app.ico"), version=str(project / "windows-version.txt"))
    collection = COLLECT(exe, analysis.binaries, analysis.datas, strip=False, upx=False, name="VideoAIStudio")
finally:
    policy_module.write_bytes(original_policy)
