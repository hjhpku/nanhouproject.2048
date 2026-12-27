"""Read live game files or a published archive, without extracting ZIP entries."""
import hashlib
import json
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent

# spec.json records the runner used at match time, before the portable wrapper
# existed. Only the exact published spec and transcripts use this exception.
ARCHIVES = {
    ("paired", "match.py"): (
        "049fffa40760bd0167e65b0a7a862601fda84dcbe989bd24d4eb13019a1115ca",
        "9ec935612447acd74e4761adbda1addc67f240119c2e16910c0d2ad15316ba5e",
    ),
    ("switch-paired", "crossover.py"): (
        "ef6b1c0d9e4f50944988fe612b6c94ca1dc44fe3756b53aa141cc380b26fa094",
        "313709ea2e0336e9c2b7b0de67753b49b077be3aa2e4588a256cd7df6110686e",
    ),
}

def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_runner(folder: Path, filename: str) -> None:
    """Verify the pinned recording bundle or a local experiment's actual runner."""
    folder = Path(folder)
    spec = folder / "spec.json"
    games = folder / "games.zip"
    if games.is_file():
        expected = ARCHIVES.get((folder.name, filename))
        if expected != (_sha(spec), _sha(games)):
            raise ValueError(f"Unrecognized or modified archive: {folder}")
    else:
        recorded = json.loads(spec.read_bytes())
        support = {name: _sha(ROOT / name) for name in ("contest.py", "shared.py")}
        if recorded["runner"] != _sha(ROOT / filename) or recorded.get("runner_support") != support:
            raise ValueError(f"Runner or support code differs from the one in {spec}")


@lru_cache(maxsize=4)
def _bundle(path: Path):
    # These small local bundles contain only flat JSON files. Close the file
    # immediately, so Windows users can move the directory after loading.
    with ZipFile(path) as z:
        return {key: z.read(key) for key in z.namelist()}


def read_game(folder: Path, filename: str) -> dict:
    folder = Path(folder)
    zip_path = folder / "games.zip"
    if zip_path.is_file():
        return json.loads(_bundle(zip_path)[filename])
    return json.loads((folder / filename).read_bytes())


def has_game(folder: Path, filename: str) -> bool:
    folder = Path(folder)
    zip_path = folder / "games.zip"
    if zip_path.is_file():
        return filename in _bundle(zip_path)
    return (folder / filename).is_file()
