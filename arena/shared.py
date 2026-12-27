"""Shared locations and integrity checks for the frozen Arena players."""

import hashlib
from pathlib import Path
import sys


BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
ZERO_SRC = ROOT / "zero" / "src"
SOURCE_PATHS = {
    "champion.py": ROOT / "legacy" / "champion.py",
    "duel.py": ZERO_SRC / "duel.py",
    "features.py": ZERO_SRC / "features.py",
    "final.npz": ROOT / "zero" / "artifacts" / "models" / "zero-v100" / "final.npz",
    "official.py": BASE / "official.py",
    "player.py": ZERO_SRC / "player.py",
}
FROZEN_HASHES = {
    "champion.py": "25823d75b2b4d50b406e449f76111f1b9fbdf691ae8611dd6b920437bb8e9b7e",
    "duel.py": "b4940ed218e23f4bf9ba9243e399c164b765a7c6527400aea5c1c97d12f61483",
    "features.py": "253e82f29425f7670a0838f5e40b668ff8dc2a18e4ef45c4eff28a606c33d74b",
    "final.npz": "beeea9a7fece6b37374b4b52137a38afb66e8340943969af4ad8d7e0fd16bc80",
    "official.py": "61785ae5bae770abe33d2bce975bdb3859a7542f748aad42f9d4c58d96ed606b",
    "player.py": "a31894f2a4c44be57facbde90f78b6d7059813b2a6ef76bdd782a7e41af7eee2",
}
TIME_LIMIT_NS = 5_000_000_000
DEFAULT_START = 973161000

# Support both python arena/tool.py and python -m arena.tool.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from zero.src import duel


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_sources(recorded: dict[str, str] | None = None) -> dict[str, str]:
    """Verify the six released files and, if supplied, the spec that names them."""
    if recorded is not None and recorded != FROZEN_HASHES:
        raise ValueError("spec.json does not name the six frozen Arena sources")
    for name, path in SOURCE_PATHS.items():
        if sha(path) != FROZEN_HASHES[name]:
            relative = path.relative_to(ROOT).as_posix()
            raise ValueError(f"frozen source hash mismatch: {relative}")
    return dict(FROZEN_HASHES)


def verify_time_limit(spec: dict) -> None:
    if spec["time_limit_ns"] != TIME_LIMIT_NS or spec["includes_setup"] is not True:
        raise ValueError("expected a five-second limit per side including setup")
