"""Download the two model files the web app needs from the project's GitHub release, and check them.

The .onnx files are too big for git (38 MB each), so they are attached to a GitHub release instead
(decision D31). Run from the project root:

    python -m ml.get_models

A file that is already there with the right checksum is left alone, so running it twice is harmless.
A download whose checksum is wrong is deleted and refused: a broken or swapped file never reaches the app.
"""
import hashlib
import sys
import urllib.request
from pathlib import Path

RELEASE_URL = "https://github.com/SadMan-ZaMaN/Curbsight/releases/download/models-v1/"
MODELS_DIR = Path(__file__).resolve().parent / "models"
FILES = {   # file name -> SHA-256 of the file as I exported it
    "curbsight_public_remondis_s.onnx": "d522c4f326e652df16c4b2b6dbafde0669a1cf7b0fccbfbd54a14d829461ea54",
    "yoloe_s_curbsight.onnx": "fa27e58b6c1aebd44ba778c67375ccc47af0744fb02a6d6ecadd8536d9b6ae25",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):    # 1 MB at a time, not the whole file
            digest.update(block)
    return digest.hexdigest()


def fetch(name: str, expected: str, base_url: str = RELEASE_URL, folder: Path = MODELS_DIR) -> bool:
    """Make sure folder/name exists with the expected checksum. Returns True if it had to download it."""
    target = folder / name
    if target.exists() and sha256(target) == expected:
        return False
    folder.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(name + ".part")      # a cut-off download never has the real name
    urllib.request.urlretrieve(base_url + name, partial)
    got = sha256(partial)
    if got != expected:
        partial.unlink()
        raise ValueError(f"{name}: checksum {got[:12]}… is not the expected {expected[:12]}…; download refused")
    partial.replace(target)
    return True


def main() -> None:
    for name, expected in FILES.items():
        downloaded = fetch(name, expected)
        print(f"{name}: {'downloaded and checked' if downloaded else 'already here, checked'}")


if __name__ == "__main__":
    sys.exit(main())
