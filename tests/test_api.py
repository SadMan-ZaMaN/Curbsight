"""Tests for the web app (app/main.py): upload -> analyse -> save -> read back.

Each test gets its own temporary storage folder and a fake detector, so no model file is needed
and nothing is written to the real storage/.
"""
import io
import threading
import time
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlmodel import Session, select

import app.store as store
from app.main import create_app
from app.models import Detection, Inspection
from app.pipeline import RawDetection
from app.rules import load_all_rules

CITIES = load_all_rules(Path(__file__).resolve().parent.parent / "rules")
GPS_TAG = 0x8825
ORIENTATION_TAG = 0x0112


class FakeDetector:
    """Stands in for the YOLO model: returns the boxes the test gives it."""
    name = "fake"

    def __init__(self, *found):
        self.found = list(found)

    def detect(self, img, conf=0.25):
        return self.found


def jpeg(w=400, h=300, exif=None) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (90, 120, 200)).save(buf, "JPEG", **({"exif": exif} if exif else {}))
    return buf.getvalue()


def make_client(tmp_path, *found, **kwargs):
    app = create_app(storage=tmp_path, detector=FakeDetector(*found), cities=CITIES, **kwargs)
    return TestClient(app)


def upload(client, photo=None, **fields):
    form = {"city": "boise", "bin_type": "recycling", **fields}
    return client.post("/api/inspections", data=form,
                       files={"photo": ("cart.jpg", photo if photo is not None else jpeg(), "image/jpeg")})


def rows(tmp_path):
    from app.models import make_engine
    with Session(make_engine(tmp_path / "curbsight.db")) as s:
        return s.exec(select(Inspection)).all(), s.exec(select(Detection)).all()


GLASS = RawDetection("glass", 0.75, [10.0, 20.0, 60.0, 80.0])
FILM = RawDetection("plastic_film", 0.5, [100.0, 100.0, 200.0, 180.0])


# ---------------------------------------------------------------- upload

def test_upload_is_analysed_saved_and_returned(tmp_path):
    client = make_client(tmp_path, GLASS, FILM)
    r = upload(client, route="R4", latitude=43.6, longitude=-116.2)
    assert r.status_code == 201
    body = r.json()
    assert [d["item"] for d in body["detections"]] == ["glass", "plastic_film"]
    assert body["detections"][0]["box"] == [10.0, 20.0, 60.0, 80.0]
    assert body["contaminated"] and not body["hazard"]
    assert {p["item"] for p in body["problems"]} == {"glass", "plastic_film"}   # both wrong in Boise's blue cart
    assert body["route"] == "R4" and body["latitude"] == 43.6
    assert body["image_size"] == [400, 300]
    assert (tmp_path / "photos" / f"{body['id']}.jpg").exists()
    inspections, detections = rows(tmp_path)
    assert len(inspections) == 1 and len(detections) == 2
    assert all(d.inspection_id == body["id"] for d in detections)


def test_photos_are_analysed_one_at_a_time(tmp_path):
    """Three uploads at once must not run the models side by side (on a small server: 45-55 s each, memory full)."""
    class SlowDetector(FakeDetector):
        def __init__(self):
            super().__init__()
            self.count = threading.Lock()
            self.running = self.most = 0

        def detect(self, img, conf=0.25):
            with self.count:
                self.running += 1
                self.most = max(self.most, self.running)
            time.sleep(0.2)                            # long enough for the other uploads to arrive
            with self.count:
                self.running -= 1
            return []

    detector = SlowDetector()
    client = TestClient(create_app(storage=tmp_path, detector=detector, cities=CITIES))
    codes = []
    uploads = [threading.Thread(target=lambda: codes.append(upload(client).status_code)) for _ in range(3)]
    for t in uploads:
        t.start()
    for t in uploads:
        t.join()
    assert codes == [201, 201, 201]
    assert detector.most == 1


def test_a_public_demo_keeps_no_location(tmp_path):
    """Anyone can read a public demo's inspections, so a visitor's location must never be stored (D32)."""
    client = make_client(tmp_path, GLASS, public_demo=True)
    body = upload(client, route="R4", latitude=43.6, longitude=-116.2).json()
    assert body["latitude"] is None and body["longitude"] is None
    assert body["route"] == "R4"                               # everything else is kept as usual
    inspections, _ = rows(tmp_path)
    assert inspections[0].latitude is None and inspections[0].longitude is None
    listed = client.get("/api/inspections").json()
    assert listed[0]["latitude"] is None


def test_same_upload_is_fine_in_san_francisco(tmp_path):
    client = make_client(tmp_path, GLASS)
    body = upload(client, city="san_francisco").json()
    assert body["detections"][0]["verdict"]["ok"]          # SF takes glass in the blue cart
    assert not body["contaminated"] and body["problems"] == []


def test_created_at_says_it_is_utc(tmp_path):
    body = upload(make_client(tmp_path)).json()
    assert datetime.fromisoformat(body["created_at"]).utcoffset().total_seconds() == 0


# ---------------------------------------------------------------- refused uploads save nothing

@pytest.mark.parametrize("fields, status", [
    ({"city": "bosie"}, 422),                     # typo in the city
    ({"bin_type": "compost"}, 422),               # not one of our bin types
    ({"latitude": "200"}, 422),                   # outside -90..90
])
def test_bad_fields_are_refused_and_nothing_is_saved(tmp_path, fields, status):
    r = upload(make_client(tmp_path, GLASS), **fields)
    assert r.status_code == status
    assert rows(tmp_path) == ([], [])
    assert list((tmp_path / "photos").iterdir()) == []


def test_not_an_image_is_refused(tmp_path):
    r = upload(make_client(tmp_path, GLASS), photo=b"%PDF-1.7 definitely not a photo")
    assert r.status_code == 422
    assert "not a readable image" in r.json()["detail"]
    assert rows(tmp_path) == ([], [])


def test_too_large_upload_is_refused(tmp_path):
    r = upload(make_client(tmp_path, GLASS, max_upload_bytes=1000), photo=jpeg(800, 600))
    assert r.status_code == 413
    assert rows(tmp_path) == ([], [])


def test_failed_photo_save_leaves_no_rows(tmp_path, monkeypatch):
    def broken_save(img, path):
        raise OSError("disk full")
    monkeypatch.setattr(store, "save_photo", broken_save)
    client = TestClient(create_app(storage=tmp_path, detector=FakeDetector(GLASS), cities=CITIES),
                        raise_server_exceptions=False)
    assert upload(client).status_code == 500
    assert rows(tmp_path) == ([], [])             # the flushed rows were rolled back


# ---------------------------------------------------------------- the stored photo

def test_stored_photo_is_upright_smaller_and_has_no_metadata(tmp_path):
    exif = Image.Exif()
    exif[ORIENTATION_TAG] = 6                     # "rotate 90° to display", as phones save portrait photos
    exif[GPS_TAG] = {1: "N", 2: (43.0, 36.0, 0.0)}   # where the photo was taken
    client = make_client(tmp_path, GLASS)
    body = upload(client, photo=jpeg(4000, 3000, exif=exif)).json()
    assert body["image_size"] == [3000, 4000]     # boxes refer to the upright, full-size photo
    r = client.get(body["photo_url"])
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    stored = Image.open(io.BytesIO(r.content))
    assert stored.size == (1200, 1600)            # upright, longest side 1600
    assert len(stored.getexif()) == 0             # no GPS, no orientation, nothing


# ---------------------------------------------------------------- reading back

def test_saved_inspection_reads_back_the_same(tmp_path):
    client = make_client(tmp_path, GLASS, FILM)
    created = upload(client).json()
    read = client.get(f"/api/inspections/{created['id']}").json()
    assert read == created


def test_texts_follow_the_language_asked_for_on_read(tmp_path):
    client = make_client(tmp_path, GLASS)
    created = upload(client).json()
    es = client.get(f"/api/inspections/{created['id']}", params={"lang": "es"}).json()
    assert es["detections"][0]["verdict"]["item_name"] != created["detections"][0]["verdict"]["item_name"]
    assert es["problems"][0]["message"] == CITIES["boise"].items["glass"].fix["es"]


def test_list_is_newest_first_and_limited(tmp_path):
    client = make_client(tmp_path, GLASS)
    ids = [upload(client, route=f"R{i}").json()["id"] for i in range(3)]
    listed = client.get("/api/inspections", params={"limit": 2}).json()
    assert [i["id"] for i in listed] == [ids[2], ids[1]]


def test_missing_inspection_and_photo_are_404(tmp_path):
    client = make_client(tmp_path)
    assert client.get("/api/inspections/99").status_code == 404
    assert client.get("/api/inspections/99/photo").status_code == 404


def test_cities_lists_the_real_cities_but_not_the_template(tmp_path):
    client = TestClient(create_app(storage=tmp_path, detector=FakeDetector()))   # the app's own rules loading
    by_id = {c["id"]: c for c in client.get("/api/cities").json()}
    assert set(by_id) == {"boise", "san_francisco"}          # no fictional "example_city" in the menu
    assert set(by_id["boise"]["bins"]) == {"recycling", "organics", "trash"}
