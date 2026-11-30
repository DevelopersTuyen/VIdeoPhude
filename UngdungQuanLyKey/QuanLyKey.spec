from pathlib import Path
import os
import subprocess
import sys

project = Path(SPECPATH)
workspace = project.parent
version = project / 'windows-version.txt'
analysis = Analysis(
    [str(project / 'launcher.py')],
    pathex=[str(project), str(workspace / 'code/src')],
    datas=[(str(workspace / 'logo.png'), 'assets'), (str(workspace / 'bg.png'), 'assets'),
           (str(workspace / 'license-server/Code.gs'), 'server')],
    binaries=[], hiddenimports=[],
    excludes=['pytest', 'ruff', 'tkinter', 'PySide6.QtMultimedia', 'PySide6.QtWebEngineWidgets',
              'PySide6.QtWebEngineCore', 'faster_whisper', 'ctranslate2', 'av', 'numpy', 'yt_dlp', 'edge_tts'],
    noarchive=False,
)
pyz = PYZ(analysis.pure)
exe = EXE(pyz, analysis.scripts, [], exclude_binaries=True, name='QuanLyKey', debug=False,
          strip=False, upx=False, console=False,
          icon=str(workspace / 'code/src/video_ai_studio/assets/app.ico'), version=str(version))
collection = COLLECT(exe, analysis.binaries, analysis.datas, strip=False, upx=False, name='QuanLyKey')
