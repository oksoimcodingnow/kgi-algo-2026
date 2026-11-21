"""Local Windows 10 fix: lets TradeSim read marketInfo/.../COM7.csv from COM7__win.csv.

Loaded automatically by the workspace .venv. Not part of the strategy and never submitted to KGI.
"""
import builtins
import os
import re

_RESERVED_CSV = re.compile(
    r"^(?P<head>(?:.*[\\/])?marketInfo[\\/](?:.*[\\/])?)(?P<stem>CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])\.csv$",
    re.IGNORECASE,
)
_real_open = builtins.open
_real_isfile = os.path.isfile
_real_exists = os.path.exists


def _redirect(path):
    if isinstance(path, os.PathLike):
        path = os.fspath(path)
    if isinstance(path, str):
        # Match the raw path: os.path.abspath turns a reserved name into \\.\COM7.
        match = _RESERVED_CSV.match(path)
        if match:
            return f"{match['head']}{match['stem']}__win.csv"
    return path


def _open(file, *args, **kwargs):
    return _real_open(_redirect(file) if not isinstance(file, int) else file, *args, **kwargs)


def _isfile(path):
    return _real_isfile(_redirect(path) if not isinstance(path, int) else path)


def _exists(path):
    return _real_exists(_redirect(path) if not isinstance(path, int) else path)


if os.name == "nt":
    builtins.open = _open
    os.path.isfile = _isfile
    os.path.exists = _exists
