"""Export a trained model to ONNX for the app, and check the app finds the same boxes as Ultralytics.

    python -m ml.export_onnx ml/models/curbsight_public_remondis_s.pt
    python -m ml.export_onnx ml/models/curbsight_public_remondis_s.pt --check 60

Writes the .onnx file next to the .pt (both are gitignored). Then, on --check sample photos from
ml/data/public, it compares app/pipeline.py's boxes with two references:
  1. Ultralytics running the same .onnx file: tests our letterbox/decode/NMS code on its own;
  2. Ultralytics running the original .pt: tests the whole path the app takes (export included).
A box counts as "the same" if it has the same class and overlaps by IoU >= 0.9.

Needs Ultralytics (and so PyTorch), which the app itself doesn't: run it on Kaggle or in a separate
environment with `pip install ultralytics onnx onnxslim onnxruntime`.
"""

from __future__ import annotations

import argparse
import random
import statistics
import time
from pathlib import Path

import numpy as np

from app.classes import CLASSES
from app.pipeline import CONF, IOU, Detector, box_iou, open_image

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "ml" / "data" / "public"
SAME_BOX = 0.9
CLASS_ID = {name: i for i, name in enumerate(CLASSES)}


def sample_photos(n: int, seed: int = 0) -> list[Path]:
    """n photos spread over the real-photo datasets (Remondis bin contents, TACO litter)."""
    photos = sorted(PUBLIC.glob("remondis/yolo/images/*.jpg")) + sorted(PUBLIC.glob("taco/yolo/images/*.jpg"))
    return random.Random(seed).sample(photos, min(n, len(photos)))


def match(ours: list[tuple[int, float, np.ndarray]], ref: list[tuple[int, float, np.ndarray]]) -> list[tuple[float, float]]:
    """Pair each reference box with our unused box of the same class that overlaps it most.

    Returns (IoU, confidence difference) for every pair with IoU >= SAME_BOX.
    """
    used: set[int] = set()
    pairs = []
    for cls, conf, box in ref:
        best, best_iou = None, SAME_BOX
        for j, (c2, _, b2) in enumerate(ours):
            if j in used or c2 != cls:
                continue
            iou = float(box_iou(box, b2[np.newaxis])[0])
            if iou >= best_iou:
                best, best_iou = j, iou
        if best is not None:
            used.add(best)
            pairs.append((best_iou, abs(ours[best][1] - conf)))
    return pairs


def ultralytics_boxes(model, path: Path) -> list[tuple[int, float, np.ndarray]]:
    r = model.predict(str(path), conf=CONF, iou=IOU, imgsz=640, verbose=False)[0]
    return [(int(c), float(s), b) for b, s, c in zip(r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy(),
                                                    r.boxes.cls.cpu().numpy())]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("model", type=Path, help="trained .pt file, e.g. ml/models/curbsight_public_remondis_s.pt")
    ap.add_argument("--check", type=int, default=40, help="photos to compare on (0 = export only)")
    args = ap.parse_args(argv)

    try:
        from ultralytics import YOLO
    except ImportError:
        print("Needs Ultralytics: pip install ultralytics onnx onnxslim onnxruntime (not part of the app)")
        return 1

    onnx_path = Path(YOLO(str(args.model)).export(format="onnx", imgsz=640, dynamic=False, simplify=True))
    print(f"exported {onnx_path} ({onnx_path.stat().st_size / 1e6:.1f} MB)")
    if args.check <= 0:
        return 0

    photos = sample_photos(args.check)
    if not photos:
        print(f"no photos under {PUBLIC} to check on")
        return 1
    detector = Detector(onnx_path)
    references = {"same .onnx in Ultralytics": YOLO(str(onnx_path), task="detect"),
                  "original .pt in Ultralytics": YOLO(str(args.model))}
    ours_all, timings = {}, []
    for path in photos:
        img = open_image(path)
        start = time.perf_counter()
        found = detector.detect(img)
        timings.append(time.perf_counter() - start)
        ours_all[path] = [(CLASS_ID[d.item], d.confidence, np.array(d.box)) for d in found]

    print(f"\nours: {sum(len(v) for v in ours_all.values())} boxes on {len(photos)} photos; "
          f"CPU time per photo: median {statistics.median(timings[1:] or timings) * 1000:.0f} ms")
    for label, model in references.items():
        n_ref = n_ours = 0
        pairs = []
        for path in photos:
            ref = ultralytics_boxes(model, path)
            n_ref += len(ref)
            n_ours += len(ours_all[path])
            pairs += match(ours_all[path], ref)
        share = len(pairs) / n_ref if n_ref else 1.0
        conf_diff = max((d for _, d in pairs), default=0.0)
        print(f"vs {label:<28} reference {n_ref} boxes, ours {n_ours}, same box (IoU >= {SAME_BOX}): "
              f"{len(pairs)} = {share:.1%}; mean IoU {statistics.mean(i for i, _ in pairs) if pairs else 0:.3f}; "
              f"largest confidence difference {conf_diff:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
