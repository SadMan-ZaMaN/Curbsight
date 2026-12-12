"""Convert the Remondis Contamination Dataset (CC BY 4.0) to YOLO: real bin contents, plastic bags boxed.

Download the zip yourself (about 400 MB, put it on a drive with room), then:
    python -m ml.get_remondis --zip "C:/path/to/rcd.zip"

    Zip:  https://zenodo.org/records/8248169/files/Remondis_Contamination_Dataset%20(RCD).zip?download=1
    Page: https://zenodo.org/records/8248169

The photos come from cameras in collection-truck hoppers: real bin contents after tipping,
with plastic bags boxed. They are frames from videos, so many are near-copies of each other
and about 2,000 show an empty hopper. We keep one frame per near-identical group (a
"difference hash", see dhash) and cap empty frames at 10%.

Labels are KITTI text files: one line per box, `type truncated occluded alpha left top right bottom ...`
in pixels. We only need the type and the four box numbers.

Every frame gets a recording session (session_of), written to sources.csv as `group`.
ml/build_dataset.py holds out the LAST session of each kind as the test set `test_bins`
and trains on the earlier ones, so no test session is ever trained on (split by time).

Output (gitignored):
    ml/data/public/remondis/yolo/images/remondis_train_0.jpg
    ml/data/public/remondis/yolo/labels/remondis_train_0.txt
    ml/data/public/remondis/yolo/sources.csv
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import shutil
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath

from PIL import Image

from app.classes import CLASSES
from ml.coco2yolo import ImageLabels, Mapping, cap_background, coco_to_yolo_box, load_mapping

PARTS = {"training/image_2": "train", "val/image": "val"}   # folder in the zip -> name prefix


def session_of(file_name: str) -> str:
    """Which recording session a frame came from, read from its file name.

    vlcsnap-2022-08-06-16h07m33s654.jpg  -> video_2022-08-06_16h    (video snapshots, by hour)
    remondis_1-2022-07-19-08-12-45.jpg   -> truck1_2022-07-19_08h   (one truck's camera, by hour)
    937.jpg                              -> clips_09                (original set: blocks of 100;
                                                                     neighbouring numbers are one clip)
    """
    m = re.match(r"vlcsnap-(\d{4}-\d\d-\d\d)-(\d\d)h", file_name)
    if m:
        return f"video_{m.group(1)}_{m.group(2)}h"
    m = re.match(r"remondis_(\d+)-(\d{4}-\d\d-\d\d)-(\d\d)-", file_name)
    if m:
        return f"truck{m.group(1)}_{m.group(2)}_{m.group(3)}h"
    m = re.fullmatch(r"(\d+)\.jpg", file_name)
    if m:
        return f"clips_{int(m.group(1)) // 100:02d}"
    raise ValueError(f"can't tell the recording session of {file_name!r}")


def kitti_to_yolo(text: str, img_w: int, img_h: int, mapping: Mapping) -> list[str]:
    """KITTI label text -> our YOLO lines. Unknown types raise; boxes are clipped to the image."""
    out = []
    for line in text.splitlines():
        parts = line.split()
        if not parts:
            continue
        if len(parts) < 8:
            raise ValueError(f"bad KITTI line: {line!r}")
        name = parts[0]
        if name not in mapping.to_class and name not in mapping.background:
            raise ValueError(f"type {name!r} is not in the remondis section of ml/class_map.yaml")
        ours = mapping.to_class.get(name)
        if ours is None:
            continue
        left, top, right, bottom = (float(v) for v in parts[4:8])
        box = coco_to_yolo_box([left, top, right - left, bottom - top], img_w, img_h)
        if box is not None:
            out.append(f"{CLASSES.index(ours)} " + " ".join(f"{v:.6f}" for v in box))
    return out


def dhash(img: Image.Image) -> int:
    """64-bit 'difference hash': shrink to 9x8 grey pixels, one bit per 'is the next pixel brighter?'.

    Two frames of the same scene give hashes that differ in only a few bits, even after small
    changes in light or JPEG noise. Different scenes differ in about half the bits (~32).
    """
    g = img.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    px = list(g.tobytes())          # "L" mode: one byte (0-255) per pixel
    bits = 0
    for row in range(8):
        for col in range(8):
            bits = (bits << 1) | (px[row * 9 + col + 1] > px[row * 9 + col])
    return bits


def keep_distinct(hashes: list[int], max_bits: int) -> list[int]:
    """Indexes of the frames to keep: a frame is dropped if it is within max_bits of one already kept."""
    kept: list[int] = []
    for i, h in enumerate(hashes):
        if all((h ^ hashes[j]).bit_count() > max_bits for j in kept):
            kept.append(i)
    return kept


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--zip", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=Path("ml/data/public/remondis"))
    parser.add_argument("--max-bits", type=int, default=8,
                        help="frames whose hashes differ by at most this many bits count as copies (default 8)")
    parser.add_argument("--max-background", type=float, default=0.10)
    args = parser.parse_args(argv)

    mapping = load_mapping("remondis", ["plastic_bag"])
    z = zipfile.ZipFile(args.zip)

    frames = []   # (zip image path, new name, label lines, hash)
    for name in sorted(z.namelist()):
        p = PurePosixPath(name)
        part = next((v for k, v in PARTS.items() if str(p.parent).endswith(k)), None)
        if part is None or p.suffix.lower() != ".jpg":
            continue
        label_dir = "label_2" if part == "train" else "label"
        label_name = str(p.parent.parent / label_dir / f"{p.stem}.txt")
        img = Image.open(io.BytesIO(z.read(name)))
        lines = kitti_to_yolo(z.read(label_name).decode("utf-8"), *img.size, mapping)
        frames.append((name, f"remondis_{part}_{p.stem}", lines, dhash(img)))

    kept = keep_distinct([f[3] for f in frames], args.max_bits)
    items = cap_background([ImageLabels(i, frames[i][2]) for i in kept], args.max_background)

    out = args.root / "yolo"
    if out.exists():
        shutil.rmtree(out)
    (out / "images").mkdir(parents=True)
    (out / "labels").mkdir(parents=True)
    rows = []
    for item in items:
        src, new, lines, _ = frames[item.image_id]
        (out / "images" / f"{new}.jpg").write_bytes(z.read(src))
        (out / "labels" / f"{new}.txt").write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        original = PurePosixPath(src).name
        rows.append([f"{new}.jpg", "Remondis Contamination Dataset", original, session_of(original),
                     mapping.meta["source"], mapping.meta["license"], mapping.meta["license_url"]])
    with (out / "sources.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["image", "dataset", "original_file", "group", "url", "license", "license_url"])
        w.writerows(sorted(rows))

    boxes = Counter(CLASSES[int(line.split()[0])] for item in items for line in item.lines)
    with_boxes = sum(1 for f in frames if f[2])
    print(f"Read {len(frames)} frames ({with_boxes} with bags, {len(frames) - with_boxes} empty).")
    print(f"Kept {len(kept)} distinct frames (near-copies within {args.max_bits} bits dropped), "
          f"then {len(items)} after capping empty frames at {args.max_background:.0%}.")
    print(f"Wrote {len(items)} images -> {out / 'images'}: {sum(1 for i in items if not i.lines)} empty, "
          f"{boxes.get('plastic_film', 0)} plastic_film boxes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
