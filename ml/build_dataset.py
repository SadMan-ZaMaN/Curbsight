"""Merge every labeled source into ONE YOLO dataset that training can read.

    python -m ml.build_dataset            # all public sources, plus own photos once they are split
    python -m ml.build_dataset --zip      # also make ml/data/curbsight_yolo.zip for Kaggle
    python -m ml.build_dataset --exclude mendeley   # leave a public source out (for comparisons)

Where each source goes (each source is a folder with images/ and labels/ side by side):
  remondis   real bin contents (truck hopper cameras)  -> its last recording sessions -> test_bins,
                                                          the rest 90% train / 10% val
  taco       litter photos                             -> 3 whole photo sessions -> test_public,
                                                          the rest 90% train / 10% val
  mendeley   synthetic                                 -> train only: never used to score
  any other  (bower, ...)                              -> 90% train / 10% val, by image
  own        ml/data/images + ml/data/labels           -> follows ml/data/splits.csv
             (train / val / test -> test_own), once ml/split.py has locked the split

Every test folder is scored separately: each answers a different question (concept note 08).

Output (gitignored):
  ml/data/merged/images/<split>/<source>_<name>.jpg   split = train, val, test_bins, test_public, test_own
  ml/data/merged/labels/<split>/<source>_<name>.txt
  ml/data/merged/data.yaml       class names in app/classes.py order; `test` lists the test folders
  ml/data/merged/sources.csv     where every image came from, its license, its split
"""

from __future__ import annotations

import argparse
import csv
import random
import shutil
from collections import Counter
from pathlib import Path

import yaml

from app.classes import CLASSES

SPLITS = ("train", "val", "test_bins", "test_public", "test_own")
TEST_SPLITS = tuple(s for s in SPLITS if s.startswith("test"))

TRAIN_ONLY = {"mendeley"}               # synthetic: may help learning, never used to score
# Whole recording sessions held out for testing, so near-identical shots can't sit in both
# train and test. The rest of the source is split 90/10 into train and val.
HOLD_OUT = {
    # TACO photo sessions: these three together hold the most classes
    # (film, foam, rope, soiled paper, glass, a little food and clothing).
    "taco": ("test_public", ("batch_3", "batch_4", "batch_9")),
    # Remondis: the LAST session of each kind (split by time). 431 frames, 1,156 bag boxes.
    # The two truck hours have no bags: they measure false alarms on an empty hopper.
    "remondis": ("test_bins", ("video_2022-08-06_16h", "truck1_2022-07-19_09h", "truck1_2022-07-19_10h",
                               "clips_09", "clips_10", "clips_11")),
}


def public_split(stems: list[str], val_frac: float, seed: int = 0) -> dict[str, str]:
    """Stem -> 'train' or 'val'. Sorted first so the result never depends on folder order."""
    stems = sorted(stems)
    shuffled = stems[:]
    random.Random(seed).shuffle(shuffled)
    n_val = round(len(stems) * val_frac)
    val = set(shuffled[:n_val])
    return {s: ("val" if s in val else "train") for s in stems}


def split_for(source: str, stems: list[str], groups: dict[str, str], val_frac: float,
              seed: int = 0) -> dict[str, str]:
    """Stem -> split for one public source, following TRAIN_ONLY and HOLD_OUT."""
    if source in TRAIN_ONLY:
        return {s: "train" for s in stems}
    test_split, held = HOLD_OUT.get(source, ("", ()))
    test = {s for s in stems if groups.get(s) in set(held)}
    split = public_split([s for s in stems if s not in test], val_frac, seed)
    split.update({s: test_split for s in test})
    return split


def read_own_split(path: Path) -> dict[str, str]:
    """Image stem -> split, from ml/split.py's locked splits.csv. Its 'test' becomes 'test_own'."""
    with path.open(encoding="utf-8") as f:
        return {Path(r["image"]).stem: ("test_own" if r["split"] == "test" else r["split"])
                for r in csv.DictReader(f)}


def read_sources(src: Path) -> tuple[dict[str, list[str]], dict[str, str]]:
    """From a source's sources.csv: stem -> [dataset, license], and stem -> group.

    The group is the `group` column when the source writes one (Remondis: its recording
    session), else the folder of the original file (TACO: 'batch_3/000012.jpg' -> 'batch_3'),
    else ''.
    """
    p = src / "sources.csv"
    if not p.exists():
        return {}, {}
    licenses, groups = {}, {}
    with p.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            stem = Path(r["image"]).stem
            licenses[stem] = [r["dataset"], r["license"]]
            original = r.get("original_file", "")
            groups[stem] = r.get("group") or (original.rsplit("/", 1)[0] if "/" in original else "")
    return licenses, groups


def copy_source(name: str, img_dir: Path, lbl_dir: Path, split_of: dict[str, str], out: Path,
                licenses: dict[str, list[str]]) -> list[list[str]]:
    """Copy images + labels of one source into out/{images,labels}/<split>/. Returns sources.csv rows."""
    rows = []
    for img in sorted(img_dir.glob("*.jpg")):
        split = split_of.get(img.stem)
        lbl = lbl_dir / f"{img.stem}.txt"
        if split is None or not lbl.exists():
            continue
        new = f"{name}_{img.stem}" if not img.stem.startswith(f"{name}_") else img.stem
        shutil.copyfile(img, out / "images" / split / f"{new}.jpg")
        shutil.copyfile(lbl, out / "labels" / split / f"{new}.txt")
        rows.append([f"{new}.jpg", split, *licenses.get(img.stem, [name, "own photo"])])
    return rows


def write_data_yaml(out: Path, test_splits: list[str]) -> Path:
    cfg = {"path": ".", "train": "images/train", "val": "images/val",
           "names": {i: c for i, c in enumerate(CLASSES)}}
    if test_splits:
        cfg["test"] = [f"images/{s}" for s in test_splits]
    p = out / "data.yaml"
    p.write_text("# Written by ml/build_dataset.py. On Kaggle, set `path` to the dataset folder.\n"
                 "# Score each test folder on its own (see ml/train_kaggle.ipynb).\n"
                 + yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--public", type=Path, default=Path("ml/data/public"))
    parser.add_argument("--own-images", type=Path, default=Path("ml/data/images"))
    parser.add_argument("--own-labels", type=Path, default=Path("ml/data/labels"))
    parser.add_argument("--own-split", type=Path, default=Path("ml/data/splits.csv"))
    parser.add_argument("--out", type=Path, default=Path("ml/data/merged"))
    parser.add_argument("--val-frac", type=float, default=0.10)
    parser.add_argument("--zip", action="store_true", help="also write <out>/../curbsight_yolo.zip")
    parser.add_argument("--exclude", action="append", default=[], metavar="SOURCE",
                        help="skip ml/data/public/SOURCE (repeatable), e.g. --exclude mendeley")
    args = parser.parse_args(argv)

    if args.out.exists():
        shutil.rmtree(args.out)      # always rebuilt from scratch: no stale files
    for kind in ("images", "labels"):
        for split in SPLITS:
            (args.out / kind / split).mkdir(parents=True, exist_ok=True)

    rows: list[list[str]] = []
    for src in sorted(p for p in args.public.glob("*/yolo") if (p / "images").is_dir()):
        name = src.parent.name
        if name in args.exclude:
            print(f"Skipping {name} (--exclude)")
            continue
        licenses, groups = read_sources(src)
        stems = [p.stem for p in (src / "images").glob("*.jpg")]
        rows += copy_source(name, src / "images", src / "labels", split_for(name, stems, groups, args.val_frac),
                            args.out, licenses)

    if args.own_split.exists():
        rows += copy_source("own", args.own_images, args.own_labels, read_own_split(args.own_split),
                            args.out, {})
    else:
        print(f"NOTE: {args.own_split} not found: no own photos yet (public data only).")

    with (args.out / "sources.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["image", "split", "dataset", "license"])
        w.writerows(rows)
    used_tests = [s for s in TEST_SPLITS if any(r[1] == s for r in rows)]
    write_data_yaml(args.out, used_tests)

    print(f"\n{'split':<12} {'images':>7}   " + " ".join(f"{c[:8]:>8}" for c in CLASSES))
    for split in SPLITS:
        boxes = Counter()
        files = list((args.out / "labels" / split).glob("*.txt"))
        for p in files:
            boxes.update(int(line.split()[0]) for line in p.read_text(encoding="utf-8").splitlines() if line.strip())
        print(f"{split:<12} {len(files):>7}   " + " ".join(f"{boxes[i]:>8}" for i in range(len(CLASSES))))
    print("\nby source:", dict(Counter(r[2] for r in rows)))

    if args.zip:
        archive = shutil.make_archive(str(args.out.parent / "curbsight_yolo"), "zip", root_dir=args.out)
        print(f"Zip for Kaggle: {archive} ({Path(archive).stat().st_size / 1e6:.0f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
