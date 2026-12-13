"""Code version: a hash of the app's own source (scout/*.py and ui.py), shown in the footer and
used to notice a redeploy (see app.py)."""

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def code_version() -> str:
    files = sorted((ROOT / "scout").glob("*.py")) + [ROOT / "ui.py"]
    return hashlib.sha1(b"".join(f.read_bytes() for f in files)).hexdigest()[:12]
