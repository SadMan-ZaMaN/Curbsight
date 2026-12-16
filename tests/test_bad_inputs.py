"""Step 4.4: what the inspector sees when the input, or the app, isn't fine.

A model that fails (M33), a photo too blurry or too dark to trust, and a photo in which the camera finds
nothing at all. Each must say what happened and what to do next, and never fail silently.
"""
import io
import json
import logging
import re
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image, ImageFilter
from sqlmodel import Session

from app.main import create_app
from app.models import PhotoCheck, make_engine
from app.quality import BLURRY_BELOW, DARK_BELOW, measure, warnings
from tests.test_api import CITIES, GLASS, FakeDetector, jpeg, make_client, rows, upload
from tests.test_pages import heading, take_photo

APP = Path(__file__).resolve().parent.parent / "app"


class BrokenDetector(FakeDetector):
    """A model that raises, the way ONNX Runtime does on a corrupt model file or a bad input."""

    def detect(self, img, conf=0.25):
        raise RuntimeError("[ONNXRuntimeError] : 2 : INVALID_ARGUMENT : simulated")


def broken_client(tmp_path):
    return TestClient(create_app(storage=tmp_path, detector=BrokenDetector(), cities=CITIES))


# ---------------------------------------------------------------- a model that fails (M33)

def test_a_failing_model_gets_a_clear_answer_and_nothing_is_saved(tmp_path, caplog):
    client = broken_client(tmp_path)
    with caplog.at_level(logging.ERROR, logger="curbsight"):
        r = upload(client)
    assert r.status_code == 503                                   # not a bare 500
    assert "couldn't be checked" in r.json()["detail"]
    assert "Nothing was saved" in r.json()["detail"]
    assert rows(tmp_path) == ([], [])                             # no half-saved inspection
    assert list((tmp_path / "photos").iterdir()) == []
    assert "INVALID_ARGUMENT" in caplog.text                      # the real error is in the server's log


def test_on_the_screen_a_failing_model_shows_the_message_and_offers_to_send_again(tmp_path):
    r = take_photo(broken_client(tmp_path))
    assert r.status_code == 503
    assert heading(r.text) == "That didn't go through"
    assert "be checked because of a fault on our side" in r.text   # (the apostrophe is escaped in HTML)
    assert "data-resend" in r.text                                # "Send again" reuses the photo


def test_a_refused_photo_is_not_offered_again(tmp_path):
    """Sending the same unreadable file again can't help, so only a new photo is offered."""
    r = take_photo(make_client(tmp_path), photo=b"not an image")
    assert r.status_code == 422
    assert "data-resend" not in r.text


def htmx_rules() -> list[dict]:
    page = (APP / "templates" / "base.html").read_text(encoding="utf-8")
    return json.loads(re.search(r"name=\"htmx-config\" content='(.*?)'", page).group(1))["responseHandling"]


def swapped(code: int) -> bool:
    """What HTMX does with an answer: the first rule whose pattern matches the whole code decides."""
    for rule in htmx_rules():
        if re.fullmatch(rule["code"], str(code)):
            return rule["swap"]
    return False


def test_the_screen_shows_our_503_but_never_swaps_in_a_bare_server_error():
    assert swapped(503)                    # our message, written for the inspector
    assert not swapped(500)                # FastAPI's plain "Internal Server Error": inspect.js shows its own
    assert not swapped(502)                # the host's proxy page while the server wakes up
    assert swapped(422) and swapped(201)   # unchanged


def test_the_screen_has_a_message_for_when_the_server_cant_be_reached(tmp_path):
    page = TestClient(create_app(storage=tmp_path, detector=FakeDetector(), cities=CITIES)).get("/").text
    template = re.search(r'<template id="send-failed">(.*?)</template>', page, re.S).group(1)
    assert 'id="work"' in template and "data-resend" in template
    script = (APP / "static" / "inspect.js").read_text(encoding="utf-8")
    for event in ("htmx:responseError", "htmx:sendError", "htmx:timeout"):
        assert event in script


# ---------------------------------------------------------------- nothing found

def test_when_the_camera_finds_nothing_the_screen_says_so_and_that_it_proves_nothing(tmp_path):
    html = take_photo(make_client(tmp_path)).text
    assert heading(html) == "No items found"
    assert "doesn't mean the cart is clean" in html
    assert "Nothing wrong found" not in html


def test_items_found_and_all_fine_still_say_nothing_wrong(tmp_path):
    html = take_photo(make_client(tmp_path, GLASS), city="san_francisco").text   # SF takes glass in blue
    assert heading(html) == "Nothing wrong found"
    assert "1 item found, fine in this cart" in html
    assert "doesn't mean the cart is clean" not in html


# ---------------------------------------------------------------- blurry or dark photos

def noise_jpeg(w=400, h=300, scale=1.0, seed=0) -> bytes:
    """A photo full of sharp detail (random pixels), `scale` times as bright."""
    pixels = np.random.default_rng(seed).integers(0, 256, (h, w, 3)) * scale
    buf = io.BytesIO()
    Image.fromarray(pixels.astype(np.uint8)).save(buf, "JPEG", quality=95)
    return buf.getvalue()


def test_sharpness_is_the_variance_of_the_laplacian_worked_by_hand():
    # A step from black to white: the two inner pixels' Laplacians are +255 (dark side) and -255 (bright
    # side), so their variance is 255^2 = 65025, and the mean grey level is 127.5.
    step = np.array([[0, 0, 255, 255]] * 3, dtype=np.uint8)
    assert measure(Image.fromarray(step).convert("RGB")) == (65025.0, 127.5)
    flat = Image.new("RGB", (50, 40), (90, 120, 200))
    assert measure(flat) == (0.0, 120.0)        # no edges at all; Pillow's grey of that blue is 120


def test_blur_lowers_sharpness_and_a_big_photo_is_measured_at_640_pixels():
    sharp = Image.open(io.BytesIO(noise_jpeg(1600, 1200))).convert("RGB")
    blurred = sharp.filter(ImageFilter.GaussianBlur(5))        # radius 2 at 640 px
    assert measure(sharp)[0] > 1000 > BLURRY_BELOW > measure(blurred)[0]
    big = sharp.resize((3200, 2400))
    # Same scene, 4x the pixels. 11.4% apart when written (3462 against 3907): pixel-sized noise is the worst
    # case for resizing. Without the shrink to 640 px, they would differ many times over.
    assert abs(measure(big)[0] - measure(sharp)[0]) / measure(sharp)[0] < 0.2


def test_warnings_start_exactly_at_the_measured_thresholds():
    assert warnings(BLURRY_BELOW - 0.1, DARK_BELOW) == ["blurry"]
    assert warnings(BLURRY_BELOW, DARK_BELOW - 0.1) == ["dark"]
    assert warnings(BLURRY_BELOW, DARK_BELOW) == []
    assert warnings(0, 0) == ["dark"]        # darkness lowers sharpness too: one cause, one warning


def test_a_blurry_or_dark_upload_is_analysed_saved_and_warned_about(tmp_path):
    client = make_client(tmp_path, GLASS)
    flat = upload(client).json()                                  # jpeg(): one flat colour, no edges
    dark = upload(client, photo=noise_jpeg(scale=0.1)).json()
    fine = upload(client, photo=noise_jpeg()).json()
    assert flat["photo_warnings"] == ["blurry"] and flat["sharpness"] == 0.0
    assert dark["photo_warnings"] == ["dark"] and dark["brightness"] < DARK_BELOW
    assert fine["photo_warnings"] == []
    assert flat["detections"] and flat["status"] == "needs_review"     # warned, not refused

    page = client.get(f"/inspections/{flat['id']}").text                # the warning survives a reload
    assert "This photo looks blurry" in page and "Take a new one if you can." in page
    assert "This photo is very dark" in client.get(f"/inspections/{dark['id']}").text
    assert 'role="note"' not in client.get(f"/inspections/{fine['id']}").text


def test_an_inspection_from_before_the_photo_check_has_no_warning(tmp_path):
    client = make_client(tmp_path, GLASS)
    insp_id = upload(client).json()["id"]
    with Session(make_engine(tmp_path / "curbsight.db")) as s:
        s.delete(s.get(PhotoCheck, insp_id))
        s.commit()
    body = client.get(f"/api/inspections/{insp_id}").json()
    assert body["photo_warnings"] == [] and body["sharpness"] is None


# ---------------------------------------------------------------- "Location off" (M21)

def location_help(public_demo=False, tmp_path=None):
    app = create_app(storage=tmp_path, detector=FakeDetector(), cities=CITIES, public_demo=public_demo)
    page = TestClient(app).get("/").text
    match = re.search(r'<div id="gps-help" hidden[^>]*>(.*?)</div>', page, re.S)
    return match.group(1) if match else None


def test_location_off_has_a_sentence_for_every_reason_the_script_can_give(tmp_path):
    help_html = location_help(tmp_path=tmp_path)
    in_page = set(re.findall(r'data-reason="(\w+)"', help_html))
    script = (APP / "static" / "inspect.js").read_text(encoding="utf-8")
    codes = dict(re.findall(r'(\d): "(\w+)"', re.search(r"var REASONS = \{(.*?)\}", script).group(1)))
    from_checks = set(re.findall(r'locationOff\("(\w+)"\)', script))
    assert codes == {"1": "denied", "2": "unavailable", "3": "timeout"}  # GeolocationPositionError.code (MDN)
    assert from_checks == {"insecure", "unsupported"}
    assert in_page == set(codes.values()) | from_checks                  # no reason shown as a blank hint
    assert 'id="gps-retry"' in help_html and "Try again" in help_html
    assert "Photos are still checked and saved, without a location." in help_html


def test_a_blocked_location_says_where_to_change_it_and_mentions_chat_apps(tmp_path):
    help_html = location_help(tmp_path=tmp_path)
    denied = re.search(r'data-reason="denied">(.*?)</p>', help_html, re.S).group(1)
    assert "site settings" in denied                     # asking again won't show the prompt after a Block
    assert "Open this page in Chrome" in denied          # M20: a chat app's browser never shows the prompt


def test_a_public_demo_never_asks_for_location_so_it_has_no_location_help(tmp_path):
    assert location_help(public_demo=True, tmp_path=tmp_path) is None
