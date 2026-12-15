"""Tests for the photo -> detections -> verdicts pipeline (app/pipeline.py)."""

import io
import os
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from app.classes import CLASSES
from app.pipeline import (DEFAULT_MODEL, PAD_GREY, SECOND_MODEL, Detector, RawDetection, TwoDetectors, analyze,
                          check_class_names, cpu_quota, decode, get_detector, letterbox, open_image,
                          resize_bilinear, scale_boxes, threads_per_model)
from app.rules import load_all_rules

RULES_DIR = Path(__file__).resolve().parent.parent / "rules"
CITIES = load_all_rules(RULES_DIR)


class FakeDetector:
    """Stands in for the YOLO model: returns whatever items the test gives it."""
    name = "fake"

    def __init__(self, *items):
        self.items = items

    def detect(self, img, conf=0.25):
        return [RawDetection(item, 0.9, [10.0, 10.0, 50.0, 50.0]) for item in self.items]


def photo(w=200, h=100, colour=(200, 30, 30)):
    return Image.new("RGB", (w, h), colour)


def raw_output(rows):
    """Build a fake model output (1, 4 + classes, candidates) from (cx, cy, w, h, class id, score) rows."""
    out = np.zeros((1, 4 + len(CLASSES), len(rows)), dtype=np.float32)
    for j, (cx, cy, w, h, cls, score) in enumerate(rows):
        out[0, :4, j] = [cx, cy, w, h]
        out[0, 4 + cls, j] = score
    return out


# ---------------------------------------------------------------- image in

def test_letterbox_fits_the_photo_and_pads_it_grey():
    tensor, scale, pad = letterbox(photo(1000, 500), 640)
    assert tensor.shape == (1, 3, 640, 640) and tensor.dtype == np.float32
    assert scale == pytest.approx(0.64)
    assert pad == (0, 160)                                             # 640 x 320 photo, centred
    assert tensor[0, :, 0, 320] == pytest.approx([PAD_GREY / 255] * 3)  # top border is grey
    assert tensor[0, :, 320, 320] == pytest.approx([200 / 255, 30 / 255, 30 / 255])  # middle is the photo


def test_resize_blends_neighbours_like_opencv():
    row = np.array([[[0] * 3, [100] * 3]], dtype=np.uint8)              # 1 x 2 photo: black, grey
    assert resize_bilinear(row, 4, 1)[0, :, 0].tolist() == [0, 25, 75, 100]
    row = np.array([[[0] * 3, [100] * 3, [200] * 3, [250] * 3]], dtype=np.uint8)
    assert resize_bilinear(row, 2, 1)[0, :, 0].tolist() == [50, 225]   # halving averages neighbour pairs


def test_boxes_map_back_onto_the_original_photo():
    _, scale, pad = letterbox(photo(1000, 500), 640)
    on_photo = np.array([[100, 50, 300, 250]], dtype=np.float32)
    in_letterbox = on_photo * scale + np.array([pad[0], pad[1], pad[0], pad[1]])
    back = scale_boxes(in_letterbox, scale, pad, 1000, 500)
    assert back == pytest.approx(on_photo, abs=0.01)


def test_boxes_are_clipped_to_the_photo():
    back = scale_boxes(np.array([[-20, 100, 700, 600]], dtype=np.float32), 0.64, (0, 160), 1000, 500)
    assert back[0].tolist() == pytest.approx([0, 0, 1000, 500])


def test_phone_rotation_tag_is_applied():
    exif = Image.Exif()
    exif[0x0112] = 6                       # "rotate 90° to display": how phones save portrait photos
    buf = io.BytesIO()
    photo(200, 100).save(buf, "JPEG", exif=exif)
    assert open_image(buf.getvalue()).size == (100, 200)


# ---------------------------------------------------------------- model output -> boxes

def test_overlapping_boxes_of_the_same_item_become_one():
    out = raw_output([(100, 100, 50, 50, 0, 0.9),    # film
                      (102, 101, 50, 50, 0, 0.8),    # the same film again, slightly shifted
                      (300, 300, 40, 40, 0, 0.6)])   # another film elsewhere
    boxes, scores, classes = decode(out)
    assert scores.tolist() == pytest.approx([0.9, 0.6])
    assert boxes[0].tolist() == pytest.approx([75, 75, 125, 125])   # centre/size -> corners


def test_overlapping_boxes_of_different_items_are_both_kept():
    out = raw_output([(100, 100, 50, 50, 0, 0.9),    # film
                      (101, 100, 50, 50, 8, 0.7)])   # glass at the same spot: a bottle in a bag
    _, _, classes = decode(out)
    assert sorted(classes.tolist()) == [0, 8]


def test_unsure_boxes_are_dropped():
    out = raw_output([(100, 100, 50, 50, 2, 0.9), (300, 300, 50, 50, 3, 0.2)])
    _, scores, classes = decode(out, conf=0.25)
    assert classes.tolist() == [2]


def test_wrong_number_of_classes_is_refused():
    with pytest.raises(ValueError, match="classes"):
        decode(np.zeros((1, 4 + 80, 10), dtype=np.float32))   # a COCO model, not ours


def test_model_with_reordered_classes_is_refused():
    check_class_names(dict(enumerate(CLASSES)))
    swapped = dict(enumerate(CLASSES)) | {0: CLASSES[1], 1: CLASSES[0]}
    with pytest.raises(ValueError, match="differ"):
        check_class_names(swapped)


# ---------------------------------------------------------------- photo -> verdicts

def test_same_photo_gets_a_different_verdict_in_another_city():
    seen = FakeDetector("glass")
    sf = analyze(photo(), "san_francisco", "recycling", detector=seen, cities=CITIES)
    boise = analyze(photo(), "boise", "recycling", detector=seen, cities=CITIES)
    assert not sf.contaminated                    # SF takes glass in the blue cart
    assert boise.contaminated                     # Boise doesn't
    assert boise.problems[0].item == "glass"
    assert "Glass Only" in boise.problems[0].message


def test_several_boxes_of_one_item_are_one_problem_and_hazards_come_first():
    seen = FakeDetector("plastic_film", "plastic_film", "plastic_film", "hazardous")
    result = analyze(photo(), "boise", "recycling", detector=seen, cities=CITIES)
    assert [(p.item, p.count) for p in result.problems] == [("hazardous", 1), ("plastic_film", 3)]
    assert result.hazard
    assert len(result.detections) == 4


def test_empty_bin_is_clean():
    result = analyze(photo(), "boise", "organics", detector=FakeDetector(), cities=CITIES)
    assert not result.contaminated and not result.hazard and result.problems == []


def test_messages_come_in_the_requested_language():
    result = analyze(photo(), "boise", "recycling", lang="es", detector=FakeDetector("glass"), cities=CITIES)
    assert result.problems[0].item_name == "Botellas y frascos de vidrio"


def test_unknown_city_or_bin_type_is_refused():
    with pytest.raises(KeyError, match="city"):
        analyze(photo(), "atlantis", "recycling", detector=FakeDetector(), cities=CITIES)
    with pytest.raises(KeyError, match="bin type"):
        analyze(photo(), "boise", "compost", detector=FakeDetector(), cities=CITIES)


def test_result_converts_to_json():
    result = analyze(photo(), "boise", "recycling", detector=FakeDetector("glass"), cities=CITIES)
    assert '"contaminated":true' in result.model_dump_json()


# ---------------------------------------------------------------- two models (D28)

class ScoredDetector:
    """A fake model with a name, returning the (item, confidence) pairs the test gives it."""

    def __init__(self, name, *found):
        self.name, self.found = name, found

    def detect(self, img, conf=0.25):
        return [RawDetection(item, c, [10.0, 10.0, 50.0, 50.0]) for item, c in self.found]


def test_each_class_comes_from_exactly_one_model():
    main = ScoredDetector("yolo", ("plastic_film", 0.8), ("hazardous", 0.7), ("glass", 0.6))
    second = ScoredDetector("yoloe", ("hazardous", 0.5), ("bagged_material", 0.9), ("textile", 0.4))
    found = TwoDetectors(main, second).detect(photo())
    assert sorted(d.item for d in found) == ["hazardous", "plastic_film", "textile"]
    assert [d.confidence for d in found if d.item == "hazardous"] == [0.5]   # the second model's, not main's


def test_two_models_answer_most_confident_first():
    main = ScoredDetector("yolo", ("plastic_film", 0.3), ("foam", 0.9))
    second = ScoredDetector("yoloe", ("glass", 0.6))
    assert [d.confidence for d in TwoDetectors(main, second).detect(photo())] == [0.9, 0.6, 0.3]


def test_an_inspection_records_both_models():
    two = TwoDetectors(ScoredDetector("yolo"), ScoredDetector("yoloe", ("glass", 0.6)))
    result = analyze(photo(), "boise", "recycling", detector=two, cities=CITIES)
    assert result.model == "yolo+yoloe"
    assert [d.item for d in result.detections] == ["glass"]


@pytest.mark.skipif(not DEFAULT_MODEL.exists(), reason="no exported model; run `python -m ml.export_onnx`")
def test_without_the_second_model_file_only_yolo11s_runs(tmp_path):
    detector = get_detector.__wrapped__(DEFAULT_MODEL, tmp_path / "missing.onnx")   # skip the cache
    assert isinstance(detector, Detector)


# ---------------------------------------------------------------- CPU and memory in a container

@pytest.mark.parametrize("text, expected", [
    ("10000 100000\n", 0.1),       # Render's free server: a tenth of one CPU
    ("200000 100000\n", 2.0),      # two CPUs
    ("max 100000\n", None),        # no limit
])
def test_cpu_quota_reads_the_containers_limit(tmp_path, text, expected):
    cpu_max = tmp_path / "cpu.max"
    cpu_max.write_text(text)
    assert cpu_quota(cpu_max) == expected


def test_no_cgroup_file_means_no_limit(tmp_path):
    assert cpu_quota(tmp_path / "missing") is None       # Windows, macOS, or a machine with no limit


@pytest.mark.parametrize("models, quota, cores, expected", [
    (2, 0.1, 16, 1),        # a tenth of a CPU on a 16-core server: never 8 threads each (87 s a photo, not 6)
    (2, 2.0, 64, 1),        # 2 CPUs: one each, whatever the server's core count
    (2, None, 16, 8),       # my laptop: half the cores each (M23)
    (1, None, 16, None),    # one model, no limit: ONNX Runtime's own default
    (1, 0.1, 16, 1),
    (1, 4.0, 16, 4),
])
def test_threads_follow_the_cpu_limit_not_the_core_count(models, quota, cores, expected):
    assert threads_per_model(models, quota, cores) == expected


@pytest.mark.skipif(not DEFAULT_MODEL.exists(), reason="no exported model; run `python -m ml.export_onnx`")
def test_the_memory_arena_can_be_switched_off():
    assert Detector(DEFAULT_MODEL, arena=False).session.get_session_options().enable_cpu_mem_arena is False
    assert Detector(DEFAULT_MODEL, arena=True).session.get_session_options().enable_cpu_mem_arena is True


# ---------------------------------------------------------------- the real model (if exported)

@pytest.mark.skipif(not DEFAULT_MODEL.exists(), reason="no exported model; run `python -m ml.export_onnx`")
def test_real_model_runs_on_a_photo():
    detector = Detector()
    result = analyze(photo(800, 600, (90, 90, 90)), "boise", "trash", detector=detector, cities=CITIES)
    assert result.model == DEFAULT_MODEL.stem
    for d in result.detections:
        assert d.item in CLASSES
        assert 0 <= d.box[0] <= d.box[2] <= 800 and 0 <= d.box[1] <= d.box[3] <= 600


@pytest.mark.skipif(not (DEFAULT_MODEL.exists() and SECOND_MODEL.exists()),
                    reason="needs both models; run `python -m ml.export_onnx` and `python -m ml.export_yoloe`")
def test_both_real_models_run_on_a_photo():
    detector = get_detector.__wrapped__()
    assert isinstance(detector, TwoDetectors)
    share = threads_per_model(2, cpu_quota(), os.cpu_count())   # M23: with a full set each, their threads fight
    for model in (detector.main, detector.second):
        assert model.session.get_session_options().intra_op_num_threads == share
    result = analyze(photo(800, 600, (90, 90, 90)), "boise", "trash", detector=detector, cities=CITIES)
    assert result.model == f"{DEFAULT_MODEL.stem}+{SECOND_MODEL.stem}"
    for d in result.detections:
        assert d.item in CLASSES


# Two glass jars on a floor: TACO batch_3, held out of training (CC BY 4.0). The city-switch demo photo.
DEMO_PHOTO = Path(__file__).resolve().parent.parent / "ml" / "data" / "public" / "taco" / "yolo" / "images" / "taco_0839.jpg"


@pytest.mark.skipif(not (DEFAULT_MODEL.exists() and SECOND_MODEL.exists() and DEMO_PHOTO.exists()),
                    reason="needs both models and the TACO photos in ml/data")
def test_the_demo_photo_changes_verdict_with_the_city():
    """The demo (M25): the same two jars are wrong in Boise's recycling cart and fine in San Francisco's."""
    detector = get_detector.__wrapped__()
    img = open_image(DEMO_PHOTO.read_bytes())
    boise = analyze(img, "boise", "recycling", detector=detector, cities=CITIES)
    sf = analyze(img, "san_francisco", "recycling", detector=detector, cities=CITIES)
    assert [d.item for d in boise.detections] == ["glass", "glass"]
    assert boise.contaminated and not sf.contaminated
