"""Pack an offline game. Run python web/build.py from a checkout with NumPy."""
import base64
import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MODEL = ROOT / "zero/artifacts/models/zero-v100/final.npz"
EXPECTED = "beeea9a7fece6b37374b4b52137a38afb66e8340943969af4ad8d7e0fd16bc80"


def read(name):
    return (HERE / name).read_text(encoding="utf-8")


def weights():
    if hashlib.sha256(MODEL.read_bytes()).hexdigest() != EXPECTED:
        raise ValueError("Expected the frozen generation-500 model")
    entries = {}
    with np.load(MODEL, allow_pickle=False) as model:
        for i in range(5):
            for tag in ("w", "b"):
                name = tag + str(i)
                matrix = model[name].astype("<f4", copy=False)
                entries[name] = dict(shape=matrix.shape, data=base64.b64encode(matrix.tobytes()).decode("ascii"))
    return json.dumps(entries, separators=(",", ":"))


def build():
    worker = "\n".join([
        "'use strict';",
        "globalThis.ZERO_WEIGHTS=" + weights() + ";",
        read("rules.js"), read("zero.js"), read("legacy.js"),
        """self.onmessage = ({data}) => {
          try {
            const ai = data.ai === 'zero' ? ZeroAI : LegacyAI;
            self.postMessage({action: ai.choose(data.board, data.ply, data.seq)});
          } catch (e) {self.postMessage({error: String(e)});}
        };"""
    ])
    page = read("page.html")
    for marker, value in [
        ("<!--__ART__-->", read("art.svg")), ("/*__STYLE__*/", read("style.css")),
        ("/*__RULES__*/", read("rules.js")), ("/*__WORKER__*/", worker),
        ("/*__APP__*/", read("ui.js")),
    ]:
        if page.count(marker) != 1 or "</script" in value.lower():
            raise ValueError(marker)
        page = page.replace(marker, value)
    target = HERE / "index.html"
    target.write_text(page, encoding="utf-8", newline="\n")
    print(target, target.stat().st_size, "bytes")


if __name__ == "__main__":
    build()
