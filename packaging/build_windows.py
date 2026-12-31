"""Build the unpack-and-run Windows x64 distribution."""

import argparse
from hashlib import file_digest
from importlib import metadata
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib

import PySide6
from PySide6.QtCore import qVersion


ROOT = Path(__file__).resolve().parents[1]


def include_notices(folder, project):
    shutil.copy2(ROOT / "LICENSE", folder)
    notices = folder / "third-party"
    notices.mkdir()
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    packages = {entry["name"] for entry in lock["package"]} - {project}
    for package in sorted(packages | {"pyinstaller"}):
        distribution = metadata.distribution(package)
        destination = notices / package
        destination.mkdir()
        for entry in distribution.files or ():
            filename = entry.name.lower()
            if "licenses" in entry.parts or filename.startswith(("license", "copying", "notice", "copyright")):
                path = distribution.locate_file(entry)
                if path.is_file():
                    shutil.copy2(path, destination / path.name)
        (destination / "METADATA.txt").write_text(distribution.read_text("METADATA") or "", encoding="utf-8")
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if not python_license.is_file():
        raise FileNotFoundError("The build interpreter is missing LICENSE.txt")
    shutil.copy2(python_license, notices / "Python-LICENSE.txt")
    for license_file in (ROOT / "packaging" / "licenses").glob("*.txt"):
        shutil.copy2(license_file, notices)
    qt = qVersion()
    pyside = PySide6.__version__
    (notices / "Qt.txt").write_text(
        f"Quickmark uses Qt {qt} and Qt for Python (PySide6 and Shiboken) {pyside} as separate libraries.\n"
        "These libraries are redistributed under the GNU LGPL version 3. Their files remain replaceable "
        "in _internal. You may modify or replace those libraries and reverse engineer Quickmark to debug "
        "such modifications. Copyright and license notices are provided alongside this file.\n\n"
        f"Qt source: https://download.qt.io/official_releases/qt/{qt.rsplit('.', 1)[0]}/{qt}/single/\n"
        f"Qt for Python source: https://code.qt.io/cgit/pyside/pyside-setup.git/tree/?h=v{pyside}\n"
        "Qt licensing and third-party notices: https://doc.qt.io/qt-6/licensing.html\n"
        "GNU LGPL v3: https://www.gnu.org/licenses/lgpl-3.0-standalone.html\n"
        "GNU GPL v3: https://www.gnu.org/licenses/gpl-3.0-standalone.html\n",
        encoding="utf-8",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    if sys.platform != "win32" or platform.machine().upper() != "AMD64":
        parser.error("The portable ZIP must be built on Windows x64 with x64 Python.")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    name = f"Quickmark-{project['version']}-windows-x64"

    with TemporaryDirectory(prefix="quickmark-package-") as temp:
        work = Path(temp)
        subprocess.run([
            sys.executable, "-m", "PyInstaller", "--onedir", "--windowed", "--name", "Quickmark",
            "--log-level", "WARN",
            "--distpath", str(work / "dist"), "--workpath", str(work / "build"), "--specpath", str(work),
            "--hidden-import", "PySide6.QtSvg",
            "--hidden-import", "pygments.formatters.html", "--hidden-import", "pygments.styles.tango",
            "--collect-submodules", "pygments.lexers",
            "--collect-data", "ziamath", "--collect-data", "ziafont", "--collect-data", "latex2mathml",
            "--collect-all", "mmdr", "--collect-all", "novasvg",
            str(ROOT / "quickmark.py"),
        ], cwd=ROOT, check=True)
        bundle = work / "dist" / "Quickmark"
        include_notices(bundle, project["name"])
        shutil.copy2(ROOT / "README.md", bundle)
        (bundle / "Start here.md").write_text(
            "# Quickmark\n\n使用 Ctrl+O 打开 Markdown 文档。按 Ctrl+F 查找文字。\n\n"
            "Use Ctrl+O to open a Markdown file, or drop one onto Quickmark.exe.\n",
            encoding="utf-8",
        )
        archive = Path(shutil.make_archive(str(output / name), "zip", bundle.parent, bundle.name))
    with archive.open("rb") as file:
        checksum = file_digest(file, "sha256").hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{checksum}  {archive.name}\n", encoding="ascii")
    print(archive)


if __name__ == "__main__":
    main()
