"""Tests for the city dashboard and the SB 1383 records (app/dashboard.py, app/charts.py, app/records.py).

The charts are arithmetic before they are pictures, so most of these check numbers: where a value lands
on the chart, how long a bar is, what the CSV says. The page tests check what a city manager would read.
"""
import base64
import csv
import hashlib
import io
import json
import re
from datetime import date, timedelta
from pathlib import Path

import pytest

from app import charts, records, sim
from tests.test_api import CITIES, FILM, GLASS, make_client
from tests.test_pages import HTMX, take_photo

APP = Path(__file__).resolve().parent.parent / "app"
DAYS = [date(2026, 10, 5) + timedelta(days=7 * w) for w in range(8)]


def read_csv(response) -> list[dict]:
    text = response.content.decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text)))


# ---------------------------------------------------------------- chart arithmetic

def test_a_rate_lands_where_the_straight_line_scale_puts_it():
    chart = charts.trend_chart(DAYS, [charts.Series("tagged", "Tagged", [0.20] + [0.0] * 6 + [0.30])])
    first, *_, last = chart.series[0].points.split()
    # 20% of a 0-30% axis is two thirds of the way up from y=200 to y=12: 200 - 188 * 2/3 = 74.7
    assert first == "36.0,74.7"
    assert last == f"{charts.WIDTH - charts.RIGHT}.0,{charts.TOP}.0"     # 30% is the top edge, week 8 the right
    assert chart.ticks[0] == (charts.BOTTOM, "0%")                        # the axis starts at 0
    assert [label for _, label in chart.dates] == ["Oct 5", "Oct 19", "Nov 2", "Nov 16"]


def test_end_labels_that_would_overlap_are_dropped_and_apart_they_stay():
    close = charts.trend_chart(DAYS, [charts.Series("tagged", "A", [0.2] * 7 + [0.100]),
                                      charts.Series("control", "B", [0.2] * 7 + [0.105])])
    assert [s.end_label for s in close.series] == ["", ""]
    apart = charts.trend_chart(DAYS, [charts.Series("tagged", "A", [0.2] * 7 + [0.075]),
                                      charts.Series("control", "B", [0.2] * 7 + [0.162])])
    assert [s.end_label for s in apart.series] == ["7.5%", "16.2%"]
    assert apart.columns[0]["readings"] == [("tagged", "A", "20.0%"), ("control", "B", "20.0%")]


def test_bars_are_proportional_to_the_largest():
    assert charts.bars([("Film", 256), ("Bags", 128), ("Foam", 0)]) == [
        {"name": "Film", "count": 256, "width": 100.0},
        {"name": "Bags", "count": 128, "width": 50.0},
        {"name": "Foam", "count": 0, "width": 0.0}]
    assert charts.bars([]) == []


# ---------------------------------------------------------------- the page

def test_the_dashboard_shows_spokanes_effect_on_the_simulated_city_and_says_it_is_simulated(tmp_path):
    r = make_client(tmp_path).get("/dashboard")
    assert r.status_code == 200
    page = r.text
    assert page.count("Simulated data") >= 4                  # the banner, the map, both charts
    assert "−12.5 points" in page and "−4.6 points" in page   # seed 1383: tagged and control, week 1 to 8
    assert "3,840" in page and "634" in page and "272" in page
    assert "plastic" in page.lower() and "Glass" not in page  # SF takes glass: never a contaminant there
    rows = re.findall(r'<rect class="hit"', page)
    assert len(rows) == 8                                     # a readout for every week
    assert "<table" in page                                   # the numbers without hovering


def test_the_map_data_agrees_with_the_simulated_city(tmp_path):
    page = make_client(tmp_path).get("/dashboard").text
    data = json.loads(re.search(r'<script type="application/json" id="map-data">(.*?)</script>', page, re.S).group(1))
    assert len(data["routes"]) == 6 and len(data["carts"]) == 480 and len(data["dates"]) == 8
    for cart in data["carts"]:
        assert cart["weeks_contaminated"] == len(cart["contaminated_in"])
        assert cart["contaminated_last"] == (8 in cart["contaminated_in"])
    assert sum(len(c["contaminated_in"]) for c in data["carts"]) == 634


def test_the_map_follows_openstreetmaps_tile_policy(tmp_path):
    r = make_client(tmp_path).get("/dashboard")
    script = (APP / "static" / "dashboard.js").read_text(encoding="utf-8")
    assert '"https://tile.openstreetmap.org/{z}/{x}/{y}.png"' in script          # the exact URL
    assert "openstreetmap.org/copyright" in script and "contributors" in script  # attribution on the map
    assert "Referrer-Policy" not in r.headers           # browsers must be able to send the Referer
    assert '/static/vendor/leaflet-1.9.4/leaflet.js' in r.text and "cdn" not in r.text.lower()


def test_the_leaflet_copy_is_the_published_one():
    # The SHA-256 Leaflet publishes for 1.9.4 (leafletjs.com, checked 2026-12-16).
    digest = hashlib.sha256((APP / "static/vendor/leaflet-1.9.4/leaflet.js").read_bytes()).digest()
    assert base64.b64encode(digest).decode() == "20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo="


# ---------------------------------------------------------------- the SB 1383 records

def test_the_simulated_records_are_every_inspection_and_say_simulated_on_every_row(tmp_path):
    r = make_client(tmp_path).get("/dashboard/records.csv")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert "SIMULATED" in r.headers["content-disposition"]
    assert r.headers["cache-control"] == "no-store"
    assert r.content.startswith(b"\xef\xbb\xbf")                 # Excel reads it as UTF-8
    rows = read_csv(r)
    assert list(rows[0]) == records.COLUMNS
    assert len(rows) == 3840 and {row["simulated"] for row in rows} == {"yes"}
    assert sum(row["contaminated"] == "yes" for row in rows) == 634
    tagged = {r.id for r in sim.simulated_city(CITIES[sim.CITY]).routes if r.tagged}
    notices = [row for row in rows if row["notice_issued"] == "yes"]
    assert len(notices) == 272
    assert all(row["contaminated"] == "yes" and row["route"] in tagged for row in notices)
    assert all((row["prohibited_contaminants"] == "") == (row["contaminated"] == "no") for row in rows)
    assert not any("Glass" in row["prohibited_contaminants"] for row in rows)


def test_only_confirmed_inspections_are_records_each_with_its_notice(tmp_path):
    client = make_client(tmp_path, FILM, GLASS)
    take_photo(client, city="boise", route="R4")
    take_photo(client, city="boise", route="R5")
    client.post("/inspections/2/confirm", headers=HTMX)          # only the second is checked by the inspector
    rows = read_csv(client.get("/inspections.csv"))
    assert len(rows) == 1
    row = rows[0]
    assert row["simulated"] == "no" and row["inspection"] == "2" and row["route"] == "R5"
    assert row["contaminated"] == "yes" and row["notice_issued"] == "yes"
    assert row["prohibited_contaminants"] == "Glass bottles & jars; Plastic bags & film"   # the notice's order
    assert row["notice"] == "http://testserver/inspections/2/notice"
    assert row["inspected_at"].endswith("Z")                     # UTC, said so
    assert client.get(row["notice"]).status_code == 200


def test_a_route_typed_as_a_formula_is_written_as_text(tmp_path):
    client = make_client(tmp_path, FILM)
    take_photo(client, city="boise", route='=HYPERLINK("http://evil.example","Click")')
    client.post("/inspections/1/confirm", headers=HTMX)
    row = read_csv(client.get("/inspections.csv"))[0]
    assert row["route"] == "'" + '=HYPERLINK("http://evil.example","Click")'


@pytest.mark.parametrize("typed", ["=1+2", "+1", "-1", "@SUM(A1)", "\tR1", "\rR1", "\nR1", "＝1+2", "＠x"])
def test_text_starting_like_a_formula_gets_a_quote(typed):
    assert records.safe_text(typed) == "'" + typed


def test_ordinary_text_is_left_alone():
    assert records.safe_text("R4") == "R4"
    assert records.safe_text("Route 4 - north") == "Route 4 - north"   # only the first character matters
    assert records.safe_text(None) == "" and records.safe_text("") == ""


def test_the_inspectors_screen_links_to_the_dashboard(tmp_path):
    assert 'href="/dashboard"' in make_client(tmp_path).get("/").text


def test_the_crosshair_never_takes_the_pointer_from_its_week():
    # Found on 2026-12-16 in a browser: the crosshair line drawn on hover sat on top of the hover column,
    # took the pointer from it and made the readout flicker (step 3.7, devlog).
    page = (APP / "templates" / "dashboard.html").read_text(encoding="utf-8")
    rule = re.search(r"\.trend \.cross \{([^}]*)\}", page).group(1)
    assert "pointer-events: none" in rule
