"""Build the app's second detector: YOLOE small, knowing exactly our 9 classes, exported to ONNX.

YOLOE is an open-vocabulary YOLO: instead of training it on our classes, we give it the class names
as text. Each class's prompts below are the words of its definition in app/classes.py. They were fixed
before any test score. A text model turns each prompt into 512 numbers, and the prompts of one class
are averaged into one embedding, so the model keeps our 9 classes in app/classes.py order and the
app can load it like YOLO11s. The app only takes hazardous, textile and glass from it (app/pipeline.py).

    python -m ml.export_yoloe                 # writes ml/models/yoloe_s_curbsight.pt and .onnx, then checks it

The published YOLOE weights are segmentation models. Loading them into Ultralytics' detection-only
YOLOE drops the mask branch, so the output is (1, 4 + 9, 8400), exactly what the app's decode() expects.

Needs Ultralytics (and so PyTorch), which the app itself doesn't: run it in a separate environment
with `pip install ultralytics onnx onnxslim onnxruntime`. On the first run Ultralytics downloads
the YOLOE weights (28 MB) and MobileCLIP's text model (572 MB) into the current folder, so this
script works in --work (a temporary folder by default), not in the repo.
"""

from __future__ import annotations

import argparse
import os
import tempfile
from pathlib import Path

from app.classes import CLASSES
from ml import export_onnx

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "ml" / "models"

PROMPTS = {   # class -> its definition in app/classes.py, as phrases (fixed 2026-12-14, before any score)
    "plastic_film":    ["plastic bag", "plastic film", "plastic wrap"],
    "bagged_material": ["tied garbage bag", "bag full of trash"],
    "food_waste":      ["food scraps", "food waste"],
    "foam":            ["styrofoam", "polystyrene foam"],
    "tangler":         ["garden hose", "electric cord", "string lights", "rope"],
    "hazardous":       ["battery", "vape", "electronic device"],
    "textile":         ["clothing", "fabric", "shoe"],
    "soiled_paper":    ["greasy pizza box", "used paper napkin"],
    "glass":           ["glass bottle", "glass jar"],
}
assert list(PROMPTS) == list(CLASSES), "PROMPTS must follow app/classes.py order"


def build(size: str):
    """Load YOLOE (detection only) and give it our 9 classes, one averaged embedding per class."""
    import torch
    import torch.nn.functional as F
    from ultralytics import YOLOE

    model = YOLOE(f"yoloe-11{size}.yaml").load(f"yoloe-11{size}-seg.pt")
    per_class = []
    for name in CLASSES:
        pe = model.get_text_pe(PROMPTS[name])[0]                # (prompts, 512), each of length 1
        per_class.append(F.normalize(pe.mean(dim=0), dim=-1))   # their average, made length 1 again
    model.set_classes(list(CLASSES), torch.stack(per_class)[None])
    return model


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--size", default="s", choices=["s", "m", "l"], help="YOLOE size (the app uses s)")
    ap.add_argument("--work", type=Path, default=Path(tempfile.gettempdir()) / "curbsight-yoloe",
                    help="where Ultralytics may download its files (about 600 MB)")
    ap.add_argument("--check", type=int, default=40, help="photos to compare on (0 = export only)")
    args = ap.parse_args(argv)

    try:
        import ultralytics  # noqa: F401
    except ImportError:
        print("Needs Ultralytics: pip install ultralytics onnx onnxslim onnxruntime (not part of the app)")
        return 1

    pt_path = MODELS / f"yoloe_{args.size}_curbsight.pt"
    MODELS.mkdir(parents=True, exist_ok=True)
    args.work.mkdir(parents=True, exist_ok=True)
    here = Path.cwd()
    os.chdir(args.work)               # downloads land here, not in the repo
    try:
        model = build(args.size)
        model.save(str(pt_path))
        print(f"saved {pt_path} | classes {list(model.names.values())}")
        return export_onnx.main([str(pt_path), "--check", str(args.check)])   # writes the .onnx next to it
    finally:
        os.chdir(here)


if __name__ == "__main__":
    raise SystemExit(main())
