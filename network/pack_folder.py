"""From the project root: python3 -m network.pack_folder ./sample-suite-win"""

import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

from config import PACKAGES_DIR


def pack_folder(folder: Path, entry_file: str = "setup.exe") -> Path:
    """Create <folder name>.zip with the installer at the archive root."""
    source = folder.resolve(strict=True)
    if not source.is_dir() or not source.name:
        raise ValueError("Choose an installer folder, not a file or drive root.")
    packages = PACKAGES_DIR.resolve()
    if source == packages or source in packages.parents:
        raise ValueError("The source must not contain the packages directory.")

    if entry_file in ("", ".", "..") or any(c in entry_file for c in "/\\:"):
        raise ValueError("Use a single entry filename, such as setup.exe.")
    entry = source / entry_file
    if entry.is_symlink() or not entry.is_file():
        raise ValueError(f"Missing regular installer file: {entry}")

    packages.mkdir(parents=True, exist_ok=True)
    output = packages / f"{source.name}.zip"

    if output.exists():
        raise FileExistsError(f"Archive already exists: {output}")

    # The HTTP server cannot serve files in subfolders. Build and verify here.
    with TemporaryDirectory(dir=packages) as staging:
        pending = Path(staging) / "installer.tmp"
        with ZipFile(pending, "w", compression=ZIP_DEFLATED) as archive:
            for item in source.rglob("*"):
                if item.is_symlink() or not (item.is_file() or item.is_dir()):
                    raise ValueError(f"Unsupported link or special file: {item}")
                archive.write(item, item.relative_to(source).as_posix())

        with ZipFile(pending) as archive:
            if entry_file not in archive.namelist():
                raise ValueError(f"Archive is missing {entry_file} at its root.")
            damaged = archive.testzip()
            if damaged is not None:
                raise BadZipFile(f"Failed integrity check: {damaged}")

        # A hard link publishes the complete file in one step and never replaces
        # a ZIP created by someone else while we were compressing.
        os.link(pending, output)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Folder containing the installer")
    parser.add_argument("--entry-file", default="setup.exe", help="Root installer filename")
    args = parser.parse_args()
    try:
        result = pack_folder(args.folder, args.entry_file)
    except (OSError, ValueError, BadZipFile) as error:
        parser.error(str(error))
    print(f"Verified archive: {result}")
