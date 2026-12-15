"""Photo -> detections -> verdicts: the step every inspection goes through.

    result = analyze("bin.jpg", city="boise", bin_type="recycling")
    result.contaminated   -> True if anything in the photo is in the wrong bin
    result.problems       -> one entry per wrong item, with the resident-facing fix text
    result.detections     -> every box the model found, each with its verdict

The detector is the trained YOLO model exported to ONNX (a portable model file) and run
with ONNX Runtime. ONNX Runtime and numpy take ~110 MB installed, against ~690 MB for PyTorch
(CPU build), OpenCV and Ultralytics, and it runs fast on a plain CPU. The cost is that we do
YOLO's pre- and post-processing ourselves, below:

    photo --letterbox()--> 640x640 tensor --model--> 8400 candidate boxes
          --decode()--> confident boxes, duplicates removed --scale_boxes()--> boxes on the photo

`ml/export_onnx.py` makes the .onnx file and checks that this code finds the same boxes as
Ultralytics' own predict().

A second model, YOLOE small (`ml/export_yoloe.py`), runs next to it when its file exists: it answers
for hazardous items, textiles and glass, and YOLO11s for everything else (`TwoDetectors`, decision D28).
"""

from __future__ import annotations

import ast
import io
import os
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from pydantic import BaseModel

from app.classes import BIN_TYPES, CLASSES
from app.rules import BinType, CityRules, Verdict, judge, load_all_rules

try:  # optional: lets Pillow open iPhone .HEIC photos
    from pillow_heif import register_heif_opener

    register_heif_opener()
except ImportError:
    pass

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL = ROOT / "ml" / "models" / "curbsight_public_remondis_s.onnx"
SECOND_MODEL = ROOT / "ml" / "models" / "yoloe_s_curbsight.onnx"   # made by `python -m ml.export_yoloe`
FROM_SECOND = ("hazardous", "textile", "glass")   # classes the second model answers for (D28)
RULES_DIR = ROOT / "rules"

PAD_GREY = 114          # the grey Ultralytics fills the letterbox borders with (training used it too)
CONF = 0.25             # Ultralytics' default confidence threshold for predict()
IOU = 0.7               # Ultralytics' default overlap above which a weaker same-class box is a duplicate
MAX_DET = 300           # at most this many boxes per photo

# ONNX Runtime's memory arena keeps working memory for reuse. Measured in Docker with both models:
# 483 MB at peak with it, 271 MB without, about 20% slower. The Docker image turns it off (0), so the
# app fits a 512 MB server.
MEMORY_ARENA = os.environ.get("CURBSIGHT_MEMORY_ARENA", "1") != "0"


# ---------------------------------------------------------------- results (sent to the app as JSON)

class Detection(BaseModel):
    item: str                 # one of app.classes.CLASSES
    confidence: float         # 0..1, how sure the model is
    box: list[float]          # [x1, y1, x2, y2] in pixels of the (upright) photo
    verdict: Verdict          # is this item allowed in this bin, and what to tell the resident


class Problem(BaseModel):
    """One wrong item in the bin; several boxes of the same item become one problem."""
    item: str
    item_name: str            # in the requested language
    count: int                # how many boxes of it
    hazard: bool
    message: str              # the fix text from the city's rules file


class Analysis(BaseModel):
    city: str
    bin_type: BinType
    image_size: tuple[int, int]   # (width, height) of the upright photo
    detections: list[Detection]
    problems: list[Problem]       # hazards first, then the most frequent
    contaminated: bool            # at least one item doesn't belong in this bin
    hazard: bool                  # a battery, vape or other fire risk was seen
    model: str
    seconds: float                # time spent in the detector (pre- and post-processing included)


# ---------------------------------------------------------------- image in

def open_image(src: str | Path | bytes | Image.Image) -> Image.Image:
    """Open a photo from a path, raw bytes (an upload) or a PIL image, upright and in RGB."""
    if isinstance(src, Image.Image):
        img = src
    elif isinstance(src, bytes):
        img = Image.open(io.BytesIO(src))
    else:
        img = Image.open(src)
    img = ImageOps.exif_transpose(img)   # phones store pixels sideways plus a "rotate me" tag
    return img.convert("RGB")


def resize_bilinear(pixels: np.ndarray, new_w: int, new_h: int) -> np.ndarray:
    """Resize an (h, w, 3) uint8 array the way OpenCV's INTER_LINEAR does, which is how YOLO saw
    its training images.

    Each output pixel samples the input at its centre's matching position and blends the 4 nearest
    input pixels. Pillow's resize instead averages over a wider area when shrinking (antialiasing),
    which gives slightly softer images than the model was trained on. Matching OpenCV raised agreement
    with Ultralytics (same .onnx file, 40 photos) from 98% to 100% of boxes.
    """
    h, w = pixels.shape[:2]
    if (new_w, new_h) == (w, h):
        return pixels.copy()                                               # nothing to do (OpenCV skips it too)
    xs = np.clip((np.arange(new_w) + 0.5) * (w / new_w) - 0.5, 0, w - 1)   # source x of each output column
    ys = np.clip((np.arange(new_h) + 0.5) * (h / new_h) - 0.5, 0, h - 1)   # source y of each output row
    x0, y0 = xs.astype(np.intp), ys.astype(np.intp)                        # floor (xs, ys are >= 0)
    x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
    wx = (xs - x0).astype(np.float32)[np.newaxis, :, np.newaxis]           # how far towards x1
    wy = (ys - y0).astype(np.float32)[:, np.newaxis, np.newaxis]           # how far towards y1

    # Pick only the rows we need first (cheap on uint8), then the 4 neighbours of every output pixel.
    # np.take is ~2.5x faster than pixels[y0][:, x0] here (27 ms vs 67 ms for a 12 MP phone photo).
    rows0, rows1 = np.take(pixels, y0, axis=0), np.take(pixels, y1, axis=0)
    a = np.take(rows0, x0, axis=1).astype(np.float32)   # top-left neighbour
    b = np.take(rows0, x1, axis=1).astype(np.float32)   # top-right
    c = np.take(rows1, x0, axis=1).astype(np.float32)   # bottom-left
    d = np.take(rows1, x1, axis=1).astype(np.float32)   # bottom-right
    top = a + (b - a) * wx
    bottom = c + (d - c) * wx
    return np.rint(top + (bottom - top) * wy).astype(np.uint8)


def letterbox(img: Image.Image, size: int) -> tuple[np.ndarray, float, tuple[int, int]]:
    """Shrink the photo to fit a size x size square without distorting it, and pad the rest grey.

    Returns the model input (1, 3, size, size) as float32 in 0..1, the scale factor, and the
    (left, top) padding. scale_boxes() needs both to map boxes back onto the photo.
    """
    w, h = img.size
    scale = min(size / w, size / h)
    new_w, new_h = round(w * scale), round(h * scale)
    left, top = (size - new_w) // 2, (size - new_h) // 2

    canvas = np.full((size, size, 3), PAD_GREY, dtype=np.uint8)
    canvas[top:top + new_h, left:left + new_w] = resize_bilinear(np.asarray(img), new_w, new_h)

    pixels = canvas.astype(np.float32) / 255.0              # (size, size, 3): height, width, colour
    tensor = pixels.transpose(2, 0, 1)[np.newaxis]          # (1, 3, size, size): what the model expects
    return np.ascontiguousarray(tensor), scale, (left, top)


# ---------------------------------------------------------------- model output -> boxes

def box_iou(box: np.ndarray, others: np.ndarray) -> np.ndarray:
    """Intersection over union of one [x1, y1, x2, y2] box with each row of `others`."""
    ix1 = np.maximum(box[0], others[:, 0])
    iy1 = np.maximum(box[1], others[:, 1])
    ix2 = np.minimum(box[2], others[:, 2])
    iy2 = np.minimum(box[3], others[:, 3])
    inter = np.clip(ix2 - ix1, 0, None) * np.clip(iy2 - iy1, 0, None)
    area = (box[2] - box[0]) * (box[3] - box[1])
    areas = (others[:, 2] - others[:, 0]) * (others[:, 3] - others[:, 1])
    return inter / (area + areas - inter + 1e-9)


def non_max_suppression(boxes: np.ndarray, scores: np.ndarray, iou: float) -> list[int]:
    """Greedy NMS: keep the most confident box, drop the others that overlap it by more than `iou`, repeat.

    Returns the indices of the boxes kept, most confident first.
    """
    order = np.argsort(-scores, kind="stable")
    keep: list[int] = []
    while order.size > 0:
        best, rest = order[0], order[1:]
        keep.append(int(best))
        order = rest[box_iou(boxes[best], boxes[rest]) <= iou]
    return keep


def decode(output: np.ndarray, conf: float = CONF, iou: float = IOU,
           max_det: int = MAX_DET) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Turn the raw YOLO output into final boxes (still in letterbox pixels).

    `output` has shape (1, 4 + number of classes, candidates): for each of the 8400 candidate
    boxes, its centre x, centre y, width, height, then one score per class.
    Returns (boxes as [x1, y1, x2, y2], scores, class ids), most confident first.
    """
    if output.shape[1] != 4 + len(CLASSES):
        raise ValueError(f"model output has {output.shape[1] - 4} classes, app/classes.py has {len(CLASSES)}")
    candidates = output[0].T                          # (8400, 4 + classes): one row per candidate
    class_scores = candidates[:, 4:]
    class_ids = class_scores.argmax(axis=1)           # each candidate's most likely class...
    scores = class_scores.max(axis=1)                 # ...and how sure the model is about it

    sure = scores > conf
    xywh, scores, class_ids = candidates[sure, :4], scores[sure], class_ids[sure]
    boxes = np.column_stack([xywh[:, 0] - xywh[:, 2] / 2, xywh[:, 1] - xywh[:, 3] / 2,
                             xywh[:, 0] + xywh[:, 2] / 2, xywh[:, 1] + xywh[:, 3] / 2])

    # Duplicates are removed per class: a bottle inside a bag is two real objects, not a duplicate.
    keep: list[int] = []
    for c in np.unique(class_ids):
        idx = np.flatnonzero(class_ids == c)
        keep += [int(idx[i]) for i in non_max_suppression(boxes[idx], scores[idx], iou)]
    keep = sorted(keep, key=lambda i: -scores[i])[:max_det]
    return boxes[keep], scores[keep], class_ids[keep]


def scale_boxes(boxes: np.ndarray, scale: float, pad: tuple[int, int], width: int, height: int) -> np.ndarray:
    """Undo letterbox(): remove the padding, undo the shrink, keep boxes inside the photo."""
    left, top = pad
    out = (boxes - np.array([left, top, left, top], dtype=np.float32)) / scale
    out[:, [0, 2]] = out[:, [0, 2]].clip(0, width)
    out[:, [1, 3]] = out[:, [1, 3]].clip(0, height)
    return out


# ---------------------------------------------------------------- the detector

@dataclass
class RawDetection:
    item: str
    confidence: float
    box: list[float]


def check_class_names(names: dict[int, str]) -> None:
    """Refuse a model whose classes aren't app/classes.py in the same order.

    A model trained with another order would silently call every bottle a bag.
    """
    model_names = tuple(names[i] for i in sorted(names))
    if model_names != CLASSES:
        raise ValueError(f"model classes {model_names} differ from app/classes.py {CLASSES}")


class Detector:
    """A YOLO model exported to ONNX. Loading takes a moment, so make one and reuse it."""

    def __init__(self, model_path: str | Path = DEFAULT_MODEL, threads: int | None = None,
                 arena: bool = MEMORY_ARENA):
        import onnxruntime as ort   # imported here so the rest of the app works without it

        model_path = Path(model_path)
        if not model_path.exists():
            raise FileNotFoundError(f"{model_path} not found: export it with `python -m ml.export_onnx <model.pt>`"
                                    " or download it with `python -m ml.get_models`")
        options = ort.SessionOptions()
        if threads:                 # None = ONNX Runtime's default: one thread per CPU core
            options.intra_op_num_threads = threads
        options.enable_cpu_mem_arena = arena
        self.session = ort.InferenceSession(str(model_path), options, providers=["CPUExecutionProvider"])
        model_input = self.session.get_inputs()[0]
        self.input_name = model_input.name
        self.size = int(model_input.shape[2])   # 640: the export fixes the input size
        self.name = model_path.stem
        names = self.session.get_modelmeta().custom_metadata_map.get("names")  # Ultralytics stores them
        if names:
            check_class_names(ast.literal_eval(names))

    def detect(self, img: Image.Image, conf: float = CONF) -> list[RawDetection]:
        tensor, scale, pad = letterbox(img, self.size)
        output = self.session.run(None, {self.input_name: tensor})[0]
        boxes, scores, class_ids = decode(output, conf=conf)
        boxes = scale_boxes(boxes, scale, pad, *img.size)
        return [RawDetection(CLASSES[int(c)], round(float(s), 3), [round(float(v), 1) for v in b])
                for b, s, c in zip(boxes, scores, class_ids)]


class TwoDetectors:
    """Two models, one answer: each class comes from exactly one of them (decision D28).

    `main` (YOLO11s) scores 0.78 on plastic bags in bins. `second` (YOLOE small) scores better on
    glass, and on my phone photos found electronics and clothes that YOLO11s missed. Because a class
    never comes from both, the same item can't be reported twice, so no merging across models is needed.
    """

    def __init__(self, main, second, from_second: tuple[str, ...] = FROM_SECOND):
        self.main, self.second = main, second
        self.from_second = frozenset(from_second)
        self.name = f"{main.name}+{second.name}"   # saved with each inspection: which models looked

    def detect(self, img: Image.Image, conf: float = CONF) -> list[RawDetection]:
        found = [d for d in self.main.detect(img, conf=conf) if d.item not in self.from_second]
        found += [d for d in self.second.detect(img, conf=conf) if d.item in self.from_second]
        return sorted(found, key=lambda d: -d.confidence)   # most confident first, like one model


CPU_MAX = Path("/sys/fs/cgroup/cpu.max")   # where Linux (cgroup v2) states a container's CPU limit


def cpu_quota(cpu_max: Path = CPU_MAX) -> float | None:
    """How many CPUs a container may use (0.1 = a tenth of one), or None when nothing limits it.

    os.cpu_count() counts the machine's cores, not the container's share: under a 0.1-CPU limit on a
    16-core server it still says 16. The limit is in cpu.max as "<quota> <period>" in microseconds
    ("10000 100000" = 10 ms of CPU time every 100 ms), or "max <period>" when there is none.
    """
    try:
        quota, period = cpu_max.read_text().split()
    except (OSError, ValueError):     # not Linux, or no such file: no limit we can see
        return None
    if quota == "max":
        return None
    return int(quota) / int(period)


def threads_per_model(models: int, quota: float | None, cores: int | None) -> int | None:
    """Threads for each model: the CPUs we may use, shared between the models, at least 1 each.

    None means ONNX Runtime's own default (one thread per core), kept for a single model on a machine
    with no limit. Two models always get a share: with a full set each, one model's idle threads keep
    spinning while the other runs, and both together took 0.68 s instead of 0.29 s (problem M23).
    """
    if quota is None and models == 1:
        return None
    cpus = quota if quota is not None else (cores or 2)
    return max(1, int(cpus) // models)


@lru_cache(maxsize=None)
def get_detector(model_path: str | Path = DEFAULT_MODEL,
                 second_path: str | Path = SECOND_MODEL) -> Detector | TwoDetectors:
    """Load the models once per process and reuse them for every photo.

    Uses both models when the second one's file exists, and YOLO11s alone when it doesn't.
    """
    models = 2 if Path(second_path).exists() else 1
    quota = cpu_quota()
    threads = threads_per_model(models, quota, os.cpu_count())
    print(f"CurbSight: {models} model(s), {threads or 'default'} thread(s) each "
          f"(CPU limit: {quota if quota is not None else 'none'}, cores seen: {os.cpu_count()})", flush=True)
    if models == 2:
        return TwoDetectors(Detector(model_path, threads=threads), Detector(second_path, threads=threads))
    return Detector(model_path, threads=threads)


@lru_cache(maxsize=None)
def get_cities(folder: str | Path = RULES_DIR) -> dict[str, CityRules]:
    """Load every real city's rules once per process (template files like _example.yaml are left out)."""
    return load_all_rules(folder, include_templates=False)


# ---------------------------------------------------------------- photo -> verdicts

def summarize(verdicts: list[Verdict]) -> list[Problem]:
    """Group the wrong items: three plastic bags are one problem with count 3.

    Takes one verdict per box, so the web app can reuse it for inspections read back from the database.
    """
    problems: dict[str, Problem] = {}
    for v in verdicts:
        if v.ok:
            continue
        if v.item in problems:
            problems[v.item].count += 1
        else:
            problems[v.item] = Problem(item=v.item, item_name=v.item_name, count=1,
                                       hazard=v.hazard, message=v.message or "")
    return sorted(problems.values(), key=lambda p: (not p.hazard, -p.count, p.item))


def analyze(image: str | Path | bytes | Image.Image, city: str, bin_type: BinType, lang: str = "en", *,
            conf: float = CONF, detector: Detector | None = None,
            cities: dict[str, CityRules] | None = None) -> Analysis:
    """Find the items in one bin photo and judge each against the city's rules for that bin.

    `detector` and `cities` default to the shared, loaded-once ones. Tests pass their own.
    """
    cities = get_cities() if cities is None else cities
    if city not in cities:
        raise KeyError(f"unknown city '{city}'; known: {sorted(cities)}")
    if bin_type not in BIN_TYPES:
        raise KeyError(f"unknown bin type '{bin_type}'; expected one of {BIN_TYPES}")
    rules = cities[city]
    detector = get_detector() if detector is None else detector

    img = open_image(image)
    start = time.perf_counter()
    found = detector.detect(img, conf=conf)
    seconds = time.perf_counter() - start

    detections = [Detection(item=f.item, confidence=f.confidence, box=f.box,
                            verdict=judge(rules, f.item, bin_type, lang)) for f in found]
    problems = summarize([d.verdict for d in detections])
    return Analysis(city=city, bin_type=bin_type, image_size=img.size, detections=detections,
                    problems=problems, contaminated=bool(problems),
                    hazard=any(p.hazard for p in problems), model=detector.name,
                    seconds=round(seconds, 3))
