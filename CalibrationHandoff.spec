# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

project_root = Path(SPECPATH)

a = Analysis(
    [str(project_root / "src" / "calibration_handoff" / "app.py")],
    pathex=[str(project_root / "src")],
    binaries=[
        (
            str(
                project_root
                / ".venv"
                / "Lib"
                / "site-packages"
                / "shiboken6"
                / "shiboken6.abi3.dll"
            ),
            "PySide6",
        ),
    ],
    datas=[
        (
            str(
                project_root
                / "src"
                / "calibration_handoff"
                / "resources"
                / "app.ico"
            ),
            "calibration_handoff/resources",
        ),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=1,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="CalibrationHandoff",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(project_root / "src" / "calibration_handoff" / "resources" / "app.ico"),
)
