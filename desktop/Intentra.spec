# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path


DESKTOP = Path(SPECPATH)
SRC = DESKTOP / "src"
datas = [
    (str(DESKTOP / "models"), "models"),
]

release_config = DESKTOP / "build" / "intentra.env"
if release_config.is_file():
    datas.append((str(release_config), "."))

a = Analysis(
    [str(SRC / "main.py")],
    pathex=[str(SRC)],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "win32api",
        "win32con",
        "win32crypt",
        "win32gui",
        "win32security",
        "pywintypes",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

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
