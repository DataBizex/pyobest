# PyInstaller spec for the Windows one-folder build of Pyobest.
#
# Build with tools/build_windows.ps1 (it cleans, builds and runs the self-test), or by
# hand from the project root:
#     .venv\Scripts\python -m PyInstaller packaging\pyobest.spec --noconfirm
#
# Output: dist\Pyobest\Pyobest.exe plus its _internal folder.

import sys
from pathlib import Path

from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo,
    StringFileInfo,
    StringStruct,
    StringTable,
    VarFileInfo,
    VarStruct,
    VSVersionInfo,
)

ROOT = Path(SPECPATH).parent  # noqa: F821 - SPECPATH is set by PyInstaller
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

from pyobest import __version__  # noqa: E402 - the single source of the version

APP_NAME = "Pyobest"
PUBLISHER = "Ali Soltanhosseini"

# Windows file properties (Details tab), from pyobest.__version__.
numbers = tuple(int(part) for part in __version__.split(".")) + (0,)
version_info = VSVersionInfo(
    ffi=FixedFileInfo(
        filevers=numbers,
        prodvers=numbers,
        mask=0x3F,
        flags=0x0,
        OS=0x40004,
        fileType=0x1,
        subtype=0x0,
        date=(0, 0),
    ),
    kids=[
        StringFileInfo(
            [
                StringTable(
                    "040904B0",
                    [
                        StringStruct("CompanyName", PUBLISHER),
                        StringStruct("FileDescription", APP_NAME),
                        StringStruct("FileVersion", __version__),
                        StringStruct("InternalName", APP_NAME),
                        StringStruct("LegalCopyright", f"Copyright (c) 2026 {PUBLISHER}. MIT License."),
                        StringStruct("OriginalFilename", f"{APP_NAME}.exe"),
                        StringStruct("ProductName", APP_NAME),
                        StringStruct("ProductVersion", __version__),
                    ],
                )
            ]
        ),
        VarFileInfo([VarStruct("Translation", [1033, 1200])]),
    ],
)
version_file = ROOT / "build" / "version_info.txt"
version_file.parent.mkdir(parents=True, exist_ok=True)
version_file.write_text(str(version_info), encoding="utf-8")

# Files the app reads at run time, placed where the code looks for them
# (next to the modules, as in the source tree).
datas = [
    (str(SRC / "pyobest" / "content" / "levels" / "*.json"), "pyobest/content/levels"),
    (str(SRC / "pyobest" / "content" / "extras" / "*.json"), "pyobest/content/extras"),
    (str(SRC / "pyobest" / "content" / "concepts.json"), "pyobest/content"),
    (str(SRC / "pyobest" / "content" / "start_check.json"), "pyobest/content"),
    (str(SRC / "pyobest" / "audio" / "sounds" / "*.wav"), "pyobest/audio/sounds"),
]

a = Analysis(  # noqa: F821
    [str(ROOT / "packaging" / "launcher.py")],
    pathex=[str(SRC)],
    binaries=[],
    datas=datas,
    # The worker process is started by multiprocessing (spawn) and imports its target
    # by name, so make sure the whole engine is in the bundle.
    hiddenimports=[
        "pyobest.engine.sandbox.worker",
        "pyobest.engine.sandbox.guard",
        "pyobest.engine.tracer",
        "win32job",
        "win32api",
        "win32con",
    ],
    excludes=["tkinter", "pytest", "pytestqt", "mypy", "ruff"],
    noarchive=False,
)
pyz = PYZ(a.pure)  # noqa: F821

exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    console=False,  # a window app; --self-test writes its result to --report and exit code
    debug=False,
    strip=False,
    upx=False,
    version=str(version_file),
)
coll = COLLECT(  # noqa: F821
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name=APP_NAME,
)
