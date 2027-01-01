"""Keep all locally supplied or generated assets outside the public checkout."""
import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PROFILE = REPO / "profiles/vins-1.9.1"

def workspace(value=None):
    if not __debug__:
        raise RuntimeError("Do not run these builders with Python -O.")
    raw = value or os.environ.get("ELDEN_MUSIC_WORKSPACE")
    if not raw:
        raise ValueError("Set ELDEN_MUSIC_WORKSPACE or provide --workspace.")
    target = Path(raw).expanduser().resolve()
    if target == REPO or REPO in target.parents or target in REPO.parents:
        raise ValueError("Choose a dedicated workspace outside the checkout.")
    target.mkdir(parents=True, exist_ok=True)
    return target
