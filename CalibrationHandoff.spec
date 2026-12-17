# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
from runpy import run_path
from PyInstaller.utils.win32 import versioninfo as vi

project_root = Path(SPECPATH)
version = run_path(str(project_root / "src/calibration_handoff/__init__.py"))["__version__"]
parts = tuple(int(part) for part in version.split("."))
if len(parts) != 3 or not all(0 <= part <= 65535 for part in parts):
    raise ValueError("Expected a three-part Windows release version")
exe_name = f"CalibrationHandoff-v{version}"
windows_version = vi.VSVersionInfo(
    ffi=vi.FixedFileInfo(filevers=parts + (0,), prodvers=parts + (0,)),
    kids=[
        vi.StringFileInfo([vi.StringTable("040904B0", [
            vi.StringStruct("FileDescription", "Calibration Handoff"),
            vi.StringStruct("FileVersion", version),
            vi.StringStruct("ProductName", "Calibration Handoff"),
            vi.StringStruct("ProductVersion", version),
            vi.StringStruct("OriginalFilename", exe_name + ".exe"),
        ])]),
        vi.VarFileInfo([vi.VarStruct("Translation", [1033, 1200])]),
    ],
)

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
    name=exe_name,
    version=windows_version,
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
