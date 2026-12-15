"""Tests for the inspector's screen (app/pages.py, app/templates/): photo -> boxes -> fix -> confirm.

The screen is HTML, so these tests read HTML. They check what the inspector would see and what
ends up in the database, with the same fake detector and temporary storage as tests/test_api.py.
"""
import html
import re
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.main import create_app
from app.models import Detection, FrozenVerdict, Inspection, ResidentLink, make_engine
from app.pages import NOTICE_TEXT, crop, notice_date, qr_svg, tag_spots
from app.pipeline import RawDetection
from app.rules import Verdict
from tests.test_api import CITIES, FILM, GLASS, FakeDetector, jpeg, make_client

HTMX = {"HX-Request": "true"}     # what HTMX sends with every request it makes
APP = Path(__file__).resolve().parent.parent / "app"


def take_photo(client, photo=None, **fields):
    """What the screen sends when the inspector picks a photo."""
    form = {"city": "boise", "bin_type": "recycling", **fields}
    return client.post("/inspect", data=form, headers=HTMX,
                       files={"photo": ("cart.jpg", photo if photo is not None else jpeg(), "image/jpeg")})


def stored(tmp_path):
    with Session(make_engine(tmp_path / "curbsight.db")) as s:
        return s.exec(select(Inspection)).all(), s.exec(select(Detection).order_by(Detection.id)).all()


def heading(html: str) -> str:
    return re.search(r"<h1[^>]*>\s*(.*?)\s*</h1>", html, re.S).group(1)


# ---------------------------------------------------------------- the empty screen

def test_screen_offers_the_real_cities_but_not_the_template(tmp_path):
    app = create_app(storage=tmp_path, detector=FakeDetector())   # the app's own rules loading, not CITIES
    r = TestClient(app).get("/")
    assert r.status_code == 200 and r.text.startswith("<!doctype html>")
    assert '<option value="boise"' in r.text and '<option value="san_francisco"' in r.text
    assert "example_city" not in r.text
    assert re.search(r'id="bin-recycling"\s+checked', r.text)         # the first cart is chosen
    assert "data-restore" in r.text           # the empty screen restores the last city/route/cart
    assert "Take photo" in r.text


@pytest.mark.parametrize("public_demo", [True, False])
def test_a_public_demo_says_photos_are_public_and_asks_for_no_location(tmp_path, public_demo):
    page = TestClient(create_app(storage=tmp_path, detector=FakeDetector(), public_demo=public_demo)).get("/").text
    assert ("Anyone with this link can see the photos" in page) is public_demo
    assert ("data-public-demo" in page) is public_demo        # inspect.js then never asks for the location
    assert ("Location not saved" in page) is public_demo


def test_every_file_the_page_loads_is_served(tmp_path):
    client = make_client(tmp_path)
    page = client.get("/").text
    paths = set(re.findall(r'(?:src|href)="(/static/[^"]+)"', page))
    assert len(paths) >= 4                    # tailwind, the font, htmx, inspect.js
    for path in paths:
        assert client.get(path).status_code == 200, path


# ---------------------------------------------------------------- a photo

def test_photo_gives_numbered_boxes_at_the_right_places(tmp_path):
    r = take_photo(make_client(tmp_path, GLASS, FILM))
    assert r.status_code == 201
    assert r.headers["HX-Push-Url"] == "/inspections/1"        # the address bar follows, so reload works
    assert r.text.lstrip().startswith('<main id="work"') and "<html" not in r.text   # a fragment, not a page
    # GLASS is [10, 20, 60, 80] on a 400 x 300 photo: 10/400 = 2.50 %, 20/300 = 6.67 %, 50/400, 60/300
    assert "left:2.50%; top:6.67%; width:12.50%; height:20.00%" in r.text
    assert re.findall(r"<b>(\d+)</b>", r.text) == ["1", "2"]   # box numbers match the list rows
    assert heading(r.text) == "2 wrong items"                   # glass and film both belong in Boise's trash
    assert r.text.count("/inspections/1/detections/") == 2      # one Remove button per item


def test_refused_photo_shows_a_message_and_saves_nothing(tmp_path):
    client = make_client(tmp_path, GLASS)
    r = take_photo(client, photo=b"this is not a photo")
    assert r.status_code == 422
    assert "The upload is not a readable image." in r.text
    assert r.text.lstrip().startswith('<main id="work"')
    assert stored(tmp_path) == ([], [])


def test_a_refusal_without_htmx_gets_the_whole_screen(tmp_path):
    r = make_client(tmp_path).get("/inspections/99")
    assert r.status_code == 404
    assert r.text.startswith("<!doctype html>") and "No inspection 99." in r.text


def shown_region(css: str, width: int, height: int) -> tuple[float, float, float, float]:
    """Work backwards from crop()'s CSS to the part of the photo a square thumbnail shows, in pixels."""
    sx, sy, px, py = (float(v) / 100 for v in re.findall(r"([\d.]+)%", css))
    # The thumbnail is 1 x 1; the photo is drawn sx x sy, shifted by (1 - sx) * px (CSS background-position).
    off_x, off_y = (1 - sx) * px, (1 - sy) * py
    return (-off_x / sx * width, -off_y / sy * height, (1 - off_x) / sx * width, (1 - off_y) / sy * height)


TOL = 0.05      # pixels; crop() rounds its CSS to 0.01 %


def test_each_close_up_shows_its_whole_box():
    for box in ([253.7, 210.6, 268.0, 256.4],          # the real glass bottle in taco_1451 (640 x 480)
                [0.0, 0.0, 30.0, 12.0],                # in a corner: the square can't be centred
                [600.0, 400.0, 640.0, 480.0]):         # in the other corner
        x1, y1, x2, y2 = box
        left, top, right, bottom = shown_region(crop(box, 640, 480), 640, 480)
        assert left <= x1 + TOL and top <= y1 + TOL and right >= x2 - TOL and bottom >= y2 - TOL, box
        assert left >= -TOL and top >= -TOL and right <= 640 + TOL and bottom <= 480 + TOL, box   # no blank edge
        assert abs((right - left) - (bottom - top)) < TOL, box                                     # square


def test_a_box_too_wide_for_a_square_shows_its_middle():
    # A box as big as the whole 640 x 480 photo can't fit in a square cut from it: show the middle 480 x 480.
    left, top, right, bottom = shown_region(crop([0.0, 0.0, 640.0, 480.0], 640, 480), 640, 480)
    assert abs(left - 80) < TOL and abs(right - 560) < TOL and abs(top) < TOL and abs(bottom - 480) < TOL


# ---------------------------------------------------------------- box numbers (M18, M19)

def boxes_at(*boxes):
    """Stand-ins for detections: tag_spots only reads .id and .box."""
    return [SimpleNamespace(id=i, box=box) for i, box in enumerate(boxes, start=1)]


BOTTLE = [254.0, 211.0, 268.0, 256.0]     # the real bottle in taco_1451.jpg (640 x 480), about 9 x 28 px on a phone


def test_numbers_of_boxes_stacked_on_one_bottle_never_cover_each_other():
    # The model can put 2, 3 or more boxes on one bottle (M16); only 2 fitted the old odd/even rule (M19).
    spots = tag_spots(boxes_at(BOTTLE, BOTTLE, BOTTLE, BOTTLE), 640, 480)
    assert list(spots.values()) == [("above", 0), ("below", 0), ("above", 1), ("below", 1)]


def test_boxes_far_apart_all_keep_the_usual_spot():
    spots = tag_spots(boxes_at([20.0, 200.0, 60.0, 260.0], BOTTLE, [500.0, 300.0, 600.0, 400.0]), 640, 480)
    assert set(spots.values()) == {("above", 0)}


def test_a_number_never_leaves_the_photo():
    spots = tag_spots(boxes_at([100.0, 0.0, 200.0, 50.0],      # touches the top edge: no room above
                                [0.0, 0.0, 640.0, 480.0],       # the whole photo: no room above or below
                                [610.0, 200.0, 640.0, 260.0]),  # at the right edge: no room for a tag there
                      640, 480)
    assert spots == {1: ("below", 0), 2: ("inside", 0), 3: ("above", -1)}


def test_the_screen_draws_each_number_where_tag_spots_says(tmp_path):
    bottle = RawDetection("glass", 0.75, [100.0, 100.0, 120.0, 160.0])   # mid-photo on the 400 x 300 test photo
    r = take_photo(make_client(tmp_path, bottle, bottle, bottle))
    boxes = re.findall(r'<div class="box ([^"]*)"[^>]*\s+style="([^"]*)"', r.text)
    assert [(c.split()[-1], "--shift:1" in s) for c, s in boxes] == [("wrong", False), ("below", False), ("wrong", True)]
    assert re.findall(r"<b>(\d+)</b>", r.text) == ["1", "2", "3"]


# ---------------------------------------------------------------- fixing what the model got wrong

def test_removing_a_box_updates_the_verdict_and_the_database(tmp_path):
    client = make_client(tmp_path, GLASS)
    take_photo(client)
    (detection,) = stored(tmp_path)[1]

    r = client.post(f"/inspections/1/detections/{detection.id}/toggle", headers=HTMX)
    assert r.status_code == 200
    assert heading(r.text) == "Nothing wrong found"
    assert re.search(r'class="box wrong\s+removed\b', r.text)   # drawn dashed, not deleted
    assert ">Restore<" in r.text
    (insp,), (row,) = stored(tmp_path)
    assert not row.kept and not insp.contaminated              # the dashboard counts the stored summary

    r = client.post(f"/inspections/1/detections/{detection.id}/toggle", headers=HTMX)
    assert heading(r.text) == "1 wrong item"
    assert stored(tmp_path)[0][0].contaminated


def test_an_added_item_has_no_box_and_a_hazard_goes_first(tmp_path):
    client = make_client(tmp_path, GLASS)
    take_photo(client)
    r = client.post("/inspections/1/items", data={"item": "hazardous"}, headers=HTMX)
    assert r.status_code == 200
    assert heading(r.text) == "Hazard in this cart"
    assert re.findall(r"<b>(\d+)</b>", r.text) == ["1"]         # still one box on the photo
    assert "Added by you" in r.text
    problems = re.findall(r'<p class="font-bold">([^<]+)', r.text)
    assert problems[0].startswith("Batteries")                  # the fire risk is the first thing shown
    (insp,), rows = stored(tmp_path)
    assert insp.hazard and rows[1].source == "inspector" and rows[1].x1 is None

    body = client.get("/api/inspections/1").json()              # the JSON API agrees
    added = body["detections"][1]
    assert added["box"] is None and added["confidence"] is None and added["source"] == "inspector"


def test_unknown_item_is_refused(tmp_path):
    client = make_client(tmp_path, GLASS)
    take_photo(client)
    r = client.post("/inspections/1/items", data={"item": "banana"}, headers=HTMX)
    assert r.status_code == 422 and "Unknown item &#39;banana&#39;." in r.text
    assert len(stored(tmp_path)[1]) == 1


def test_an_inspection_cannot_touch_another_inspections_items(tmp_path):
    client = make_client(tmp_path, GLASS)
    take_photo(client)
    take_photo(client)
    other = stored(tmp_path)[1][1]                              # belongs to inspection 2
    r = client.post(f"/inspections/1/detections/{other.id}/toggle", headers=HTMX)
    assert r.status_code == 404
    assert stored(tmp_path)[1][1].kept


# ---------------------------------------------------------------- confirming

def test_confirm_locks_the_inspection(tmp_path):
    client = make_client(tmp_path, GLASS)
    take_photo(client)
    r = client.post("/inspections/1/confirm", headers=HTMX)
    assert r.status_code == 200
    assert "Confirmed" in r.text and "Next cart" in r.text
    assert "/detections/" not in r.text and 'name="item"' not in r.text   # nothing left to change
    first = stored(tmp_path)[0][0]
    assert first.status == "confirmed" and first.confirmed_at is not None

    (detection,) = stored(tmp_path)[1]
    r = client.post(f"/inspections/1/detections/{detection.id}/toggle", headers=HTMX)
    assert r.status_code == 409 and "already confirmed" in r.text
    assert client.post("/inspections/1/items", data={"item": "glass"}, headers=HTMX).status_code == 409
    assert stored(tmp_path)[1][0].kept and len(stored(tmp_path)[1]) == 1

    assert client.post("/inspections/1/confirm", headers=HTMX).status_code == 200    # a double tap is harmless
    assert stored(tmp_path)[0][0].confirmed_at == first.confirmed_at


# ---------------------------------------------------------------- reloading, and what the inspector typed

def test_a_saved_inspection_reloads_as_the_whole_screen(tmp_path):
    client = make_client(tmp_path, GLASS)
    take_photo(client, bin_type="organics", route="R4")
    r = client.get("/inspections/1")
    assert r.status_code == 200 and r.text.startswith("<!doctype html>")
    assert re.search(r'id="bin-organics"\s+checked', r.text)
    assert 'value="R4"' in r.text
    assert "data-restore" not in r.text       # show this inspection's choices, not the remembered ones
    assert "left:2.50%" in r.text


def test_what_the_inspector_types_is_shown_as_text_not_run(tmp_path):
    client = make_client(tmp_path, GLASS)
    take_photo(client, route='<script>alert("x")</script>')
    r = client.get("/inspections/1")
    assert "<script>alert" not in r.text
    assert "&lt;script&gt;alert(&#34;x&#34;)&lt;/script&gt;" in r.text


# ---------------------------------------------------------------- the resident's notice (step 3.4)

FOOD = RawDetection("food_waste", 0.8, [300.0, 40.0, 380.0, 120.0])
JAR = RawDetection("glass", 0.6, [200.0, 200.0, 260.0, 280.0])


def name(city, item):
    return html.escape(CITIES[city].items[item].name["en"])


def test_the_notice_needs_a_confirmed_inspection(tmp_path):
    client = make_client(tmp_path, GLASS)
    take_photo(client)
    assert "/inspections/1/notice" not in client.get("/inspections/1").text
    r = client.get("/inspections/1/notice")
    assert r.status_code == 409 and "confirm it first" in r.text
    r = client.post("/inspections/1/confirm", headers=HTMX)
    assert 'href="/inspections/1/notice"' in r.text             # the confirmed screen links to it
    r = client.get("/inspections/1/notice")
    assert r.status_code == 200 and r.text.startswith("<!doctype html>")
    assert heading(r.text) == "Please take this out of the cart"


def test_the_notice_marks_only_kept_wrong_items_numbered_by_their_row(tmp_path):
    client = make_client(tmp_path, FOOD, GLASS, JAR, FILM)     # food waste is fine in Boise's compost cart
    take_photo(client, bin_type="organics")
    jar = stored(tmp_path)[1][2]
    client.post(f"/inspections/1/detections/{jar.id}/toggle", headers=HTMX)    # the inspector removed one glass box
    client.post("/inspections/1/items", data={"item": "hazardous"}, headers=HTMX)
    client.post("/inspections/1/confirm", headers=HTMX)
    r = client.get("/inspections/1/notice")
    assert heading(r.text) == "Please take these out of the cart"
    rows = re.findall(r'<p class="text-lg font-bold leading-snug">([^<]+)', r.text)
    assert [row.strip() for row in rows] == [name("boise", "hazardous"), name("boise", "glass"),
                                             name("boise", "plastic_film")]   # the hazard first
    assert re.findall(r"<b>(\d+)</b>", r.text) == ["2", "3"]     # each box carries its item's row number
    assert name("boise", "food_waste") not in r.text            # fine in this cart: not the resident's concern
    assert "× 2" not in r.text                                  # the removed glass box isn't counted


def test_two_boxes_of_one_item_share_its_number(tmp_path):
    client = make_client(tmp_path, GLASS, JAR)
    take_photo(client)
    client.post("/inspections/1/confirm", headers=HTMX)
    r = client.get("/inspections/1/notice")
    assert re.findall(r"<b>(\d+)</b>", r.text) == ["1", "1"] and "× 2" in r.text


def test_a_clean_cart_gets_a_thank_you_notice(tmp_path):
    client = make_client(tmp_path)
    take_photo(client)
    client.post("/inspections/1/confirm", headers=HTMX)
    r = client.get("/inspections/1/notice")
    assert heading(r.text).startswith("Thank you")
    assert 'class="box ' not in r.text and "<ol" not in r.text


def test_confirming_freezes_every_verdict_in_every_language(tmp_path):
    client = make_client(tmp_path, GLASS, FILM)
    take_photo(client)
    with Session(make_engine(tmp_path / "curbsight.db")) as s:
        assert s.exec(select(FrozenVerdict)).all() == []       # nothing frozen while the inspector checks
    client.post("/inspections/1/confirm", headers=HTMX)
    with Session(make_engine(tmp_path / "curbsight.db")) as s:
        frozen = s.exec(select(FrozenVerdict)).all()
    assert sorted((f.detection_id, f.lang) for f in frozen) == [(1, "en"), (1, "es"), (2, "en"), (2, "es")]
    spanish = Verdict.model_validate_json(next(f.verdict for f in frozen if (f.detection_id, f.lang) == (1, "es")))
    assert spanish.item == "glass" and not spanish.ok and spanish.message.startswith("El vidrio")


def test_a_rules_change_after_confirmation_does_not_change_the_notice(tmp_path):
    cities = dict(CITIES)                                       # this app's own copy, so the swap stays here
    client = TestClient(create_app(storage=tmp_path, detector=FakeDetector(GLASS), cities=cities))
    take_photo(client)                                          # 1: confirmed below
    take_photo(client)                                          # 2: still being checked
    client.post("/inspections/1/confirm", headers=HTMX)
    message = client.get("/api/inspections/1").json()["detections"][0]["verdict"]["message"]

    takes_glass = CITIES["boise"].model_copy(deep=True)         # Boise starts taking glass in the blue cart
    takes_glass.items["glass"].belongs_in = ["recycling"]
    cities["boise"] = takes_glass

    confirmed = client.get("/api/inspections/1").json()["detections"][0]["verdict"]
    assert not confirmed["ok"] and confirmed["message"] == message   # what the resident was told
    assert client.get("/api/inspections/2").json()["detections"][0]["verdict"]["ok"]   # open ones follow the rules
    assert heading(client.get("/inspections/1/notice").text) == "Please take this out of the cart"


# ---------------------------------------------------------------- the resident's language and link (step 3.5)

def confirmed_notice(tmp_path, city="san_francisco", *found):
    client = make_client(tmp_path, *(found or (FILM,)))
    take_photo(client, city=city)
    client.post("/inspections/1/confirm", headers=HTMX)
    return client


def tokens(tmp_path):
    with Session(make_engine(tmp_path / "curbsight.db")) as s:
        return {link.inspection_id: link.token for link in s.exec(select(ResidentLink)).all()}


def test_the_notice_comes_in_the_residents_language(tmp_path):
    client = confirmed_notice(tmp_path)                         # plastic film in San Francisco's blue cart
    film = CITIES["san_francisco"].items["plastic_film"].name
    for lang, html_lang in [("es", "es"), ("zh", "zh-Hant")]:
        page = client.get(f"/inspections/1/notice?lang={lang}").text
        assert f'<html lang="{html_lang}">' in page
        assert heading(page) == NOTICE_TEXT[lang]["take_one"]
        assert html.escape(film[lang]) in page                  # the item's name from the frozen verdicts
        assert html.escape(film["en"]) not in page and "Print notice" not in page   # nothing left in English
    english = client.get("/inspections/1/notice?lang=fr").text  # a language the city doesn't have: its first
    assert '<html lang="en">' in english and heading(english) == "Please take this out of the cart"


def test_every_city_language_has_the_notices_sentences():
    for city in CITIES.values():
        for lang in city.languages:
            assert lang in NOTICE_TEXT, f"{city.jurisdiction.id} uses {lang}: add it to NOTICE_TEXT in app/pages.py"
            assert NOTICE_TEXT[lang].keys() == NOTICE_TEXT["en"].keys(), lang


def test_dates_are_written_the_languages_way():
    day = date(2026, 12, 15)
    assert [notice_date(day, lang) for lang in ("en", "es", "zh")] == ["Dec 15, 2026", "15 dic 2026", "2026年12月15日"]


def test_confirming_makes_one_unguessable_link_per_inspection(tmp_path):
    client = make_client(tmp_path, FILM)
    take_photo(client, city="san_francisco")
    take_photo(client, city="san_francisco")
    assert tokens(tmp_path) == {}                               # nothing to link to while it can still change
    client.post("/inspections/1/confirm", headers=HTMX)
    client.post("/inspections/1/confirm", headers=HTMX)         # a double tap makes no second link
    client.post("/inspections/2/confirm", headers=HTMX)
    links = tokens(tmp_path)
    assert sorted(links) == [1, 2] and links[1] != links[2]
    assert all(len(t) == 43 for t in links.values())            # 32 random bytes (Python's secrets docs)


def test_the_qr_code_holds_the_residents_link_in_the_chosen_language(tmp_path):
    client = confirmed_notice(tmp_path)
    token = tokens(tmp_path)[1]
    english = client.get("/inspections/1/notice").text
    assert qr_svg(f"http://testserver/r/{token}") in english    # the first language needs no ?lang=
    spanish = client.get("/inspections/1/notice?lang=es").text
    assert qr_svg(f"http://testserver/r/{token}?lang=es") in spanish
    assert "English · Español · 中文" in english                  # the languages the page offers


def test_the_residents_page_is_the_notice_without_the_inspectors_links(tmp_path):
    client = confirmed_notice(tmp_path)
    token = tokens(tmp_path)[1]
    r = client.get(f"/r/{token}?lang=zh")
    assert r.status_code == 200 and heading(r.text) == NOTICE_TEXT["zh"]["take_one"]
    assert 'href="/inspections/1"' not in r.text and "/api/inspections" not in r.text
    assert "<svg" not in r.text                                 # no QR code pointing at itself
    assert r.headers["Referrer-Policy"] == "no-referrer"
    assert f'src="/r/{token}/photo"' in r.text
    photo = client.get(f"/r/{token}/photo")
    assert photo.status_code == 200 and photo.headers["content-type"] == "image/jpeg"


def test_a_wrong_link_finds_nothing(tmp_path):
    client = confirmed_notice(tmp_path)
    token = tokens(tmp_path)[1]
    for path in ["/r/1", f"/r/{token[:-1]}x", f"/r/{token[:-1]}x/photo"]:
        assert client.get(path).status_code == 404, path


def test_a_notice_confirmed_before_links_existed_gets_one(tmp_path):
    client = confirmed_notice(tmp_path)
    with Session(make_engine(tmp_path / "curbsight.db")) as s:   # as in a step 3.4 database
        for link in s.exec(select(ResidentLink)).all():
            s.delete(link)
        s.commit()
    assert client.get("/inspections/1/notice").status_code == 200
    token = tokens(tmp_path)[1]
    assert client.get(f"/r/{token}").status_code == 200
