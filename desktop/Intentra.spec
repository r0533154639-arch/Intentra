# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules


ROOT = Path(SPECPATH)
models = [
    (str(ROOT / "models" / "face_landmarker.task"), "models"),
    (str(ROOT / "models" / "hand_landmarker.task"), "models"),
]
release_environment = ROOT / "build" / "intentra.env"
if not release_environment.is_file():
    raise FileNotFoundError(f"Release API configuration is missing: {release_environment}")

mediapipe_datas, mediapipe_binaries, mediapipe_hiddenimports = collect_all("mediapipe")
pynput_hiddenimports = collect_submodules("pynput")

analysis = Analysis(
    ["src/main.py"],
    pathex=[str(ROOT / "src")],
    binaries=mediapipe_binaries,
    datas=models + mediapipe_datas + [(str(release_environment), ".")],
    hiddenimports=mediapipe_hiddenimports + pynput_hiddenimports + ["win32timezone"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz,
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    [],
    name="Intentra",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
)
