"""Test the app, package it and build its Windows installer.

Usage: python build.py
Needs the packages in requirements-build.txt, Microsoft Edge, and Inno Setup 6 or 7,
either installed or unpacked into .tools/inno. The installer and the manual are left
in dist/.
"""

import os
import shutil
import subprocess
import sys
from importlib import metadata
from pathlib import Path

import make_manual
from gallery import __version__, db

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
DIST = ROOT / "dist"
APP = BUILD / "app" / "OpenGallery"

# Packages that end up in the app and come with their licence. The texts of
# those that don't are kept in licenses/.
BUNDLED = (
    "pywebview", "pythonnet", "clr_loader", "cffi", "pycparser", "bottle", "typing_extensions", "pyinstaller",
)

VERSION_FILE = """\
VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('FileDescription', 'Open Gallery'),
      StringStruct('FileVersion', '{version}'),
      StringStruct('ProductName', 'Open Gallery'),
      StringStruct('ProductVersion', '{version}'),
    ])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])]),
  ],
)
"""


def run(step: str, *command) -> None:
    print(f"\n== {step}", flush=True)
    if subprocess.run([str(part) for part in command], cwd=ROOT).returncode:
        sys.exit(f"Stopped: {step.lower()} failed.")


def check_collection() -> None:
    """The collection ships with the app, so every entry must have passed its check."""
    works = db.list_works()
    unfit = [
        work["title"] for work in works
        if not work["check"] or work["check"]["error"] or work["check"]["image"]
    ]
    if not works or unfit:
        sys.exit(f"Run verify_works.py first. Entries not checked or with problems: {', '.join(unfit) or 'all'}")
    print(f"Collection: {len(works)} entries, all checked.")


def add_licenses(folder: Path) -> None:
    """Put the licence of everything in the packaged app next to it, as those licences ask."""
    folder.mkdir()
    shutil.copy(ROOT / "LICENSE", folder / "Open Gallery.txt")
    shutil.copy(ROOT / "CREDITS.md", folder / "Open Gallery credits.txt")
    shutil.copy(Path(sys.base_prefix) / "LICENSE.txt", folder / "Python.txt")
    for text in (ROOT / "licenses").glob("*.txt"):
        shutil.copy(text, folder)
    for package in BUNDLED:
        texts = [
            file for file in metadata.files(package) or []
            if ".dist-info" in str(file) and file.name.upper().startswith(("LICENSE", "COPYING"))
        ]
        if not texts:
            sys.exit(f"No licence text was found for {package}. Add one to licenses/.")
        content = "\n\n".join(file.locate().read_text(encoding="utf-8") for file in texts)
        (folder / f"{package}.txt").write_text(content, encoding="utf-8")
    print(f"Added {len(list(folder.iterdir()))} licence and credit files.")


def find_inno_setup() -> Path:
    folders = [ROOT / ".tools" / "inno"]
    for variable in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = Path(os.environ.get(variable, ""))
        folders += [base / "Inno Setup 7", base / "Inno Setup 6", base / "Programs" / "Inno Setup 7"]
    for folder in folders:
        if (folder / "ISCC.exe").exists():
            return folder / "ISCC.exe"
    sys.exit("Inno Setup was not found. Get it from jrsoftware.org/isdl.php.")


def main() -> None:
    inno = find_inno_setup()
    check_collection()
    run("Tests", sys.executable, "-m", "unittest")

    shutil.rmtree(BUILD, ignore_errors=True)
    BUILD.mkdir(exist_ok=True)
    numbers = tuple(int(part) for part in __version__.split(".")) + (0,)
    version_file = BUILD / "version.txt"
    version_file.write_text(VERSION_FILE.format(numbers=numbers, version=__version__), encoding="utf-8")

    run(
        "Package the app",
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN",
        "--windowed", "--name", "OpenGallery",
        "--icon", ROOT / "assets" / "icon.ico",
        "--version-file", version_file,
        "--add-data", f"{ROOT / 'web'}{os.pathsep}web",
        "--add-data", f"{ROOT / 'data' / 'gallery.db'}{os.pathsep}data",
        "--exclude-module", "tkinter", "--exclude-module", "setuptools",
        "--distpath", BUILD / "app", "--workpath", BUILD / "work", "--specpath", BUILD,
        ROOT / "main.py",
    )
    add_licenses(APP / "licenses")
    shutil.copy(make_manual.make(), APP / "Open Gallery Manual.pdf")
    run("Open the packaged app and check it", APP / "OpenGallery.exe", "--check")
    run(
        "Build the installer",
        inno, "/Qp", f"/DAppVersion={__version__}", f"/DAppFiles={APP}", f"/DOutput={DIST}", ROOT / "installer.iss",
    )
    installer = DIST / f"OpenGallery-Setup-{__version__}.exe"
    print(f"\nBuilt {installer.relative_to(ROOT)} ({installer.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
