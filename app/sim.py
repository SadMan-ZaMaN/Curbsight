"""A simulated city for the dashboard: eight weeks of cart inspections on six routes. SIMULATED DATA.

Nobody has given us a city's inspection records, so the dashboard runs on made-up ones (decision D34).
Only two numbers come from a real study; everything else is our assumption, written down below.

From Spokane County and City's 2020 cart-tagging study (30 routes, audited before and after tagging):
  routes with customised tags: contamination fell 12.9 percentage points on average
  routes without tags (education by mail only): 3.4 points

Our assumptions (not measured anywhere):
  - 20 % of carts contaminated in week 1 (the middle of the usual 15-25 % range)
  - the effect grows in a straight line from week 1 to week 8
  - routes and carts differ (offsets and a fixed habit per cart), so the same carts tend to repeat
  - which items, and how often (ITEM_WEIGHTS)
  - where: six lines in San Francisco's Sunset district, no real addresses

Same seed, same city: the data is identical on every run, every server and in the tests.
"""
import random
from datetime import date, timedelta

from pydantic import BaseModel

from app.rules import CityRules, judge

LABEL = "Simulated data"
SEED = 1383                     # any fixed number would do; this one is the law's
CITY = "san_francisco"
BIN_TYPE = "recycling"
WEEKS = 8
CARTS_PER_ROUTE = 80
FIRST_WEEK = date(2026, 10, 5)  # a Monday; week w is inspected FIRST_WEEK + 7 (w - 1) days

START_RATE = 0.20               # assumption
TAGGED_DROP = 0.129             # Spokane, customised tags
CONTROL_DROP = 0.034            # Spokane, no tags

# id, tagged?, offset from START_RATE, latitude of the route's line. Offsets average 0 in each group,
# so tagged and control routes start alike (Spokane chose its routes by their past contamination).
ROUTES = [
    ("R1", True, +0.04, 37.7620),
    ("R2", False, +0.03, 37.7580),
    ("R3", True, -0.02, 37.7540),
    ("R4", False, -0.01, 37.7500),
    ("R5", True, -0.02, 37.7450),
    ("R6", False, -0.02, 37.7400),
]
WEST, EAST = -122.5000, -122.4800   # each route runs east-west between these longitudes (inland, the Sunset)

# How often each item is the wrong one, when a cart is contaminated. Our assumption: film and bagged
# recyclables most, hazards rare. Items the city accepts in this cart (glass in SF's blue cart) are skipped.
ITEM_WEIGHTS = {
    "plastic_film": 30, "bagged_material": 20, "food_waste": 12, "soiled_paper": 12,
    "foam": 8, "tangler": 8, "textile": 6, "hazardous": 4, "glass": 10,
}
HABITS, HABIT_WEIGHTS = [0.5, 1.0, 3.5], [5, 4, 1]     # 0.5*0.5 + 0.4*1.0 + 0.1*3.5 = 1.0
EXTRA_ITEM = 0.35               # chance of a second wrong item, and again of a third


class SimRoute(BaseModel):
    id: str
    tagged: bool                # tagged routes get a notice on every contaminated cart
    line: list[tuple[float, float]]     # (latitude, longitude) of its two ends, for the map


class SimVisit(BaseModel):
    route: str
    cart: str                   # e.g. "R1-07"
    week: int                   # 1..WEEKS
    date: date
    latitude: float
    longitude: float
    bin_type: str
    contaminated: bool
    items: list[str]            # the wrong items found, empty if clean
    notice: bool                # a tag was left (tagged routes only)


class SimCity(BaseModel):
    simulated: bool = True
    label: str = LABEL
    city: str
    bin_type: str
    seed: int
    weeks: int
    first_week: date
    routes: list[SimRoute]
    visits: list[SimVisit]


def chance(offset: float, tagged: bool, week: int) -> float:
    """The route's chance that a typical cart is contaminated in `week`, before the cart's own habit."""
    drop = TAGGED_DROP if tagged else CONTROL_DROP
    return START_RATE + offset - drop * (week - 1) / (WEEKS - 1)


def wrong_items(rules: CityRules, bin_type: str) -> tuple[list[str], list[int]]:
    """The items and weights to draw from: only items the city's rules say don't belong in this cart."""
    items = [item for item in ITEM_WEIGHTS if not judge(rules, item, bin_type, "en").ok]
    return items, [ITEM_WEIGHTS[item] for item in items]


def simulate(rules: CityRules, seed: int = SEED) -> SimCity:
    rng = random.Random(seed)   # our own generator: other code's random numbers can't shift ours
    items, weights = wrong_items(rules, BIN_TYPE)
    routes, visits = [], []
    for route_id, tagged, offset, lat in ROUTES:
        routes.append(SimRoute(id=route_id, tagged=tagged, line=[(lat, WEST), (lat, EAST)]))
        for n in range(1, CARTS_PER_ROUTE + 1):
            # Evenly along the line, a few metres off it (about 0.0001 degrees = 11 m), and a fixed habit:
            # half the carts are careful (x0.5), 4 in 10 average (x1.0), 1 in 10 careless (x3.5); the mix averages 1.
            lon = WEST + (EAST - WEST) * (n - 0.5) / CARTS_PER_ROUTE
            cart_lat, cart_lon = lat + rng.uniform(-1e-4, 1e-4), lon + rng.uniform(-5e-5, 5e-5)
            habit = rng.choices(HABITS, weights=HABIT_WEIGHTS)[0]
            for week in range(1, WEEKS + 1):
                p = min(1.0, max(0.0, chance(offset, tagged, week) * habit))
                contaminated = rng.random() < p
                found = []
                if contaminated:
                    found.append(rng.choices(items, weights=weights)[0])
                    while len(found) < 3 and rng.random() < EXTRA_ITEM:
                        found.append(rng.choices(items, weights=weights)[0])
                visits.append(SimVisit(
                    route=route_id, cart=f"{route_id}-{n:02d}", week=week,
                    date=FIRST_WEEK + timedelta(days=7 * (week - 1)),
                    latitude=round(cart_lat, 6), longitude=round(cart_lon, 6), bin_type=BIN_TYPE,
                    contaminated=contaminated, items=sorted(set(found)), notice=contaminated and tagged))
    return SimCity(city=CITY, bin_type=BIN_TYPE, seed=seed, weeks=WEEKS, first_week=FIRST_WEEK,
                   routes=routes, visits=visits)


_made: dict[int, SimCity] = {}


def simulated_city(rules: CityRules) -> SimCity:
    """The simulated city, made once per process and rules object (3,840 visits, in memory; nothing is
    stored). Keyed by id(): a rules object can't be a dictionary key itself (it isn't hashable)."""
    if id(rules) not in _made:
        _made[id(rules)] = simulate(rules)
    return _made[id(rules)]


def weekly_rates(city: SimCity, tagged: bool | None = None, route: str | None = None) -> list[float]:
    """Share of inspected carts that were contaminated, week by week, for one group or route (or all)."""
    tagged_routes = {r.id for r in city.routes if r.tagged}
    rates = []
    for week in range(1, city.weeks + 1):
        seen = [v for v in city.visits if v.week == week
                and (tagged is None or (v.route in tagged_routes) == tagged)
                and (route is None or v.route == route)]
        rates.append(sum(v.contaminated for v in seen) / len(seen))
    return rates


# ---------------------------------------------------------------- what the dashboard reads

class SimCart(BaseModel):
    route: str
    cart: str
    latitude: float
    longitude: float
    contaminated_last: bool     # at the last inspection
    weeks_contaminated: int     # how many of the inspections found something
    contaminated_in: list[int]  # which weeks found something, for the map's week slider


class SimRouteSummary(BaseModel):
    id: str
    tagged: bool
    line: list[tuple[float, float]]
    rates: list[float]          # share of its carts contaminated, week by week


class SimSummary(BaseModel):
    simulated: bool = True
    label: str = LABEL
    note: str = ("Made-up inspections for showing the dashboard. Only the size of the tagging effect comes "
                 "from a real study (Spokane, 2020: -12.9 points with customised tags, -3.4 without tags).")
    city: str
    bin_type: str
    dates: list[date]           # inspection date of each week
    routes: list[SimRouteSummary]
    tagged_rates: list[float]   # all tagged routes together, week by week
    control_rates: list[float]
    top_items: list[tuple[str, int]]    # wrong items over all 8 weeks, most common first
    carts: list[SimCart]


def summarize_city(city: SimCity) -> SimSummary:
    """The few kilobytes the dashboard needs, instead of every visit (about 660 KB as JSON)."""
    counts: dict[str, int] = {}
    for v in city.visits:
        for item in v.items:
            counts[item] = counts.get(item, 0) + 1
    last: dict[str, SimVisit] = {}
    weeks: dict[str, list[int]] = {}
    for v in city.visits:                       # in week order within each cart, so the last one wins
        last[v.cart] = v
        weeks.setdefault(v.cart, [])
        if v.contaminated:
            weeks[v.cart].append(v.week)
    return SimSummary(
        city=city.city, bin_type=city.bin_type,
        dates=[city.first_week + timedelta(days=7 * w) for w in range(city.weeks)],
        routes=[SimRouteSummary(id=r.id, tagged=r.tagged, line=r.line, rates=weekly_rates(city, route=r.id))
                for r in city.routes],
        tagged_rates=weekly_rates(city, tagged=True), control_rates=weekly_rates(city, tagged=False),
        top_items=sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])),
        carts=[SimCart(route=v.route, cart=v.cart, latitude=v.latitude, longitude=v.longitude,
                       contaminated_last=v.contaminated, weeks_contaminated=len(weeks[v.cart]),
                       contaminated_in=weeks[v.cart])
               for v in last.values()],
    )
