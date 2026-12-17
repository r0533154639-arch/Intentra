# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules


DESKTOP = Path(SPECPATH)
SRC = DESKTOP / "src"
datas = [
    (str(DESKTOP / "models"), "models"),
]

release_config = DESKTOP / "build" / "intentra.env"
if not release_config.is_file():
    raise FileNotFoundError(f"Release API configuration is missing: {release_config}")
datas.append((str(release_config), "."))

mediapipe_datas, mediapipe_binaries, mediapipe_hiddenimports = collect_all("mediapipe")
pynput_hiddenimports = collect_submodules("pynput")
datas.extend(mediapipe_datas)

a = Analysis(
    [str(SRC / "main.py")],
    pathex=[str(SRC)],
    binaries=mediapipe_binaries,
    datas=datas,
    hiddenimports=mediapipe_hiddenimports
    + pynput_hiddenimports
    + [
        "win32api",
        "win32con",
        "win32crypt",
        "win32gui",
        "win32security",
        "pywintypes",
        "win32timezone",
    ],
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
    a.scripts,
    [],
    exclude_binaries=True,
    name="Intentra",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Intentra",
)
