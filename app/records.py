"""SB 1383 route-review records as CSV (step 3.7, concept 21).

California's rules (14 CCR §18984.6) ask a city to keep its route reviews and copies of every notice in
its Implementation Record, for five years (§18995.2). These rows are one inspected cart each, in columns a
spreadsheet opens. The same columns serve the simulated city (every row says simulated = yes) and the
real, confirmed inspections.

Not covered: whether the cart's contents were thrown away (§18984.6(a)(5)). The hauler decides that, not
the inspector, so there is no column for it, rather than an empty one that reads as "none".
"""
import csv
import io
from collections.abc import Callable, Iterable

from app.models import Inspection
from app.rules import CityRules
from app.sim import SimCity
from app.store import to_out

COLUMNS = ["simulated", "inspection", "inspected_at", "city", "route", "cart", "container",
           "latitude", "longitude", "contaminated", "prohibited_contaminants", "hazard",
           "notice_issued", "notice"]

# A cell starting with one of these is run as a formula by Excel or Google Sheets (OWASP: CSV injection).
# The full-width forms count in some locales.
FORMULA_START = ("=", "+", "-", "@", "\t", "\r", "\n", "＝", "＋", "－", "＠")


def safe_text(value: str | None) -> str:
    """Text a person typed (a route name) -> text a spreadsheet shows as text, never runs as a formula.
    Only for text: a longitude like -122.49 is written as a number and stays one."""
    if not value:
        return ""
    return "'" + value if value.startswith(FORMULA_START) else value


def yes(flag: bool) -> str:
    return "yes" if flag else "no"


def sim_rows(city: SimCity, rules: CityRules) -> list[dict]:
    """Every simulated inspection (3,840 for the default city), one row each."""
    rows = []
    for v in city.visits:
        rows.append({
            "simulated": "yes",
            "inspection": f"SIM-{v.cart}-W{v.week}",
            "inspected_at": v.date.isoformat(),
            "city": city.city,
            "route": v.route,
            "cart": v.cart,
            "container": v.bin_type,
            "latitude": v.latitude,
            "longitude": v.longitude,
            "contaminated": yes(v.contaminated),
            "prohibited_contaminants": "; ".join(rules.items[item].name["en"] for item in v.items),
            "hazard": yes("hazardous" in v.items),
            "notice_issued": yes(v.notice),
            "notice": "",                                 # a made-up visit has no notice to keep a copy of
        })
    return rows


def inspection_rows(inspections: Iterable[Inspection], rules_for: Callable[[str], CityRules],
                    notice_url: Callable[[int], str]) -> list[dict]:
    """Confirmed inspections only: until the inspector confirms, the items are the camera's guesses,
    not a record. The notice link is the copy §18984.6(a)(4) asks for; its texts were frozen at
    confirmation (D30), so it shows what the resident was given."""
    rows = []
    for insp in inspections:
        if insp.status != "confirmed":
            continue
        out = to_out(insp, rules_for(insp.city), "en")
        rows.append({
            "simulated": "no",
            "inspection": out.id,
            "inspected_at": out.created_at.isoformat().replace("+00:00", "Z"),
            "city": out.city,
            "route": safe_text(out.route),
            "cart": "",                                   # the app doesn't ask for a cart or address number
            "container": out.bin_type,
            "latitude": "" if out.latitude is None else out.latitude,
            "longitude": "" if out.longitude is None else out.longitude,
            "contaminated": yes(out.contaminated),
            "prohibited_contaminants": "; ".join(
                p.item_name if p.count == 1 else f"{p.item_name} x{p.count}" for p in out.problems),
            "hazard": yes(out.hazard),
            "notice_issued": yes(out.contaminated),       # a notice is owed for every contaminated cart
            "notice": notice_url(out.id),
        })
    return rows


def to_csv(rows: list[dict]) -> bytes:
    """Rows -> CSV bytes. Starts with a byte-order mark, so Excel reads it as UTF-8 (a Chinese route name
    would otherwise turn into nonsense). The csv module quotes any cell holding a comma or a quote."""
    text = io.StringIO()
    writer = csv.DictWriter(text, fieldnames=COLUMNS, lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(rows)
    return text.getvalue().encode("utf-8-sig")
