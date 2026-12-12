"""Tests for the Remondis test-set converter (ml/get_remondis.py). Tiny fake zip, no download."""

import io
import zipfile

import pytest
from PIL import Image

from app.classes import CLASSES
from ml.coco2yolo import Mapping
from ml.get_remondis import dhash, keep_distinct, kitti_to_yolo, main, session_of

BAGS = Mapping(to_class={"plastic_bag": "plastic_film"}, background=set(), drop_image=set())


def test_kitti_corners_become_yolo_centre_and_size():
    (line,) = kitti_to_yolo("plastic_bag 0 0 0 100.0 50.0 300.0 150.0 0 0 0 0 0 0 0\n", 400, 200, BAGS)
    assert line == f"{CLASSES.index('plastic_film')} 0.500000 0.500000 0.500000 0.500000"


def test_unknown_kitti_type_is_an_error():
    with pytest.raises(ValueError, match="car"):
        kitti_to_yolo("car 0 0 0 1 1 5 5 0 0 0 0 0 0 0", 10, 10, BAGS)


def test_box_outside_the_image_is_clipped_or_dropped():
    lines = kitti_to_yolo("plastic_bag 0 0 0 350 0 450 100 0 0 0 0 0 0 0\n"
                          "plastic_bag 0 0 0 500 0 600 100 0 0 0 0 0 0 0\n", 400, 200, BAGS)
    assert len(lines) == 1                                  # the second box is fully outside
    assert float(lines[0].split()[3]) == pytest.approx(50 / 400)


def picture(seed: int, size=(64, 48)) -> Image.Image:
    """A blocky test picture: different seeds give clearly different pictures."""
    img = Image.new("L", size)
    for x in range(size[0]):
        for y in range(size[1]):
            img.putpixel((x, y), ((x // 8) * 37 + (y // 8) * 91 + seed * 53) % 256)
    return img


def test_near_copies_are_dropped_and_different_frames_kept():
    a = picture(1)
    a_brighter = a.point(lambda v: min(255, v + 6))   # the same scene, slightly brighter
    b = picture(2)
    hashes = [dhash(a), dhash(a_brighter), dhash(b)]
    assert (hashes[0] ^ hashes[1]).bit_count() <= 8
    assert keep_distinct(hashes, max_bits=8) == [0, 2]


def test_main_on_a_tiny_zip(tmp_path):
    top = "Remondis_Contamination_Dataset (RCD)/"
    zpath = tmp_path / "rcd.zip"

    def jpg(img):
        buf = io.BytesIO()
        img.convert("RGB").save(buf, "JPEG", quality=95)
        return buf.getvalue()

    with zipfile.ZipFile(zpath, "w") as z:
        z.writestr(f"{top}training/image_2/0.jpg", jpg(picture(1)))
        z.writestr(f"{top}training/label_2/0.txt", "plastic_bag 0 0 0 8 8 32 24 0 0 0 0 0 0 0\n")
        z.writestr(f"{top}training/image_2/1.jpg", jpg(picture(1)))          # a copy of frame 0
        z.writestr(f"{top}training/label_2/1.txt", "plastic_bag 0 0 0 9 8 33 24 0 0 0 0 0 0 0\n")
        z.writestr(f"{top}val/image/7.jpg", jpg(picture(5)))
        z.writestr(f"{top}val/label/7.txt", "plastic_bag 0 0 0 0 0 16 16 0 0 0 0 0 0 0\n")

    assert main(["--zip", str(zpath), "--root", str(tmp_path / "out")]) == 0
    out = tmp_path / "out" / "yolo"
    assert sorted(p.name for p in (out / "images").iterdir()) == ["remondis_train_0.jpg", "remondis_val_7.jpg"]
    assert (out / "labels" / "remondis_val_7.txt").read_text(encoding="utf-8").startswith(
        str(CLASSES.index("plastic_film")))
    csv_text = (out / "sources.csv").read_text(encoding="utf-8")
    assert "CC BY 4.0" in csv_text and ",clips_00," in csv_text


@pytest.mark.parametrize("name, session", [
    ("vlcsnap-2022-08-06-16h07m33s654.jpg", "video_2022-08-06_16h"),
    ("remondis_1-2022-07-19-08-12-45.jpg", "truck1_2022-07-19_08h"),
    ("937.jpg", "clips_09"),
    ("12.jpg", "clips_00"),
])
def test_session_is_read_from_the_file_name(name, session):
    assert session_of(name) == session


def test_unknown_file_name_has_no_session():
    with pytest.raises(ValueError):
        session_of("IMG_0001.jpg")
