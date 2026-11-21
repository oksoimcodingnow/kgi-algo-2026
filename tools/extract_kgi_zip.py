"""Extract a KGI TradeSim zip on Windows 10, where COM7.csv is a reserved file name.

Use this instead of Windows "Extract All" for tradeSim*.zip, tradeSim_history.zip and tradeSim_ticks.zip:
    python tools/extract_kgi_zip.py <zip> tradesim

Reserved names are saved as e.g. COM7__win.csv. kgi_win_compat.py redirects TradeSim's reads to them.
"""
import re
import shutil
import sys
import zipfile
from pathlib import Path, PurePosixPath

RESERVED = re.compile(r"^(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])$", re.IGNORECASE)


def safe_parts(name):
    parts = PurePosixPath(name.replace("\\", "/")).parts
    if not parts or parts[0] == "/" or ".." in parts or any(":" in p for p in parts):
        raise ValueError(f"unsafe path in zip: {name}")
    stem, dot, ext = parts[-1].partition(".")
    if RESERVED.match(stem):
        return (*parts[:-1], f"{stem}__win{dot}{ext}"), True
    return parts, False


def main(zip_path, dest):
    dest = Path(dest).resolve()
    written = renamed = 0
    with zipfile.ZipFile(zip_path) as archive:
        members = [(info, safe_parts(info.filename)) for info in archive.infolist() if not info.is_dir()]
        for info, (parts, was_reserved) in members:
            target = dest.joinpath(*parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, open(target, "wb") as out:
                shutil.copyfileobj(source, out)
            written += 1
            renamed += int(was_reserved)
    print(f"extracted {written} files to {dest} ({renamed} reserved names renamed)")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
