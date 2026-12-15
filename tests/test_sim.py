"""Tests for the simulated city (app/sim.py): reproducible, labelled, and only what we said we'd put in."""
from statistics import mean

from app import sim
from app.rules import judge
from tests.test_api import CITIES, make_client

SF = CITIES["san_francisco"]
CITY = sim.simulate(SF)


def test_the_same_seed_makes_the_same_city_and_another_seed_does_not():
    assert sim.simulate(SF) == CITY
    assert sim.simulate(SF, seed=7) != CITY


def test_six_routes_eighty_carts_eight_weeks_half_of_them_tagged():
    assert len(CITY.visits) == 6 * 80 * 8
    assert [r.tagged for r in CITY.routes] == [True, False, True, False, True, False]
    assert {v.date.weekday() for v in CITY.visits} == {0}            # every inspection on a Monday
    assert len({v.cart for v in CITY.visits}) == 480


def test_the_chances_put_in_are_spokanes_effects_from_twenty_percent():
    tagged = [offset for _, t, offset, _ in sim.ROUTES if t]
    control = [offset for _, t, offset, _ in sim.ROUTES if not t]
    assert round(mean(tagged), 9) == round(mean(control), 9) == 0    # both groups start alike (0.03 - 0.01 - 0.02 isn't exactly 0 in floats)
    for group, drop in [(True, 0.129), (False, 0.034)]:
        first, last = sim.chance(0, group, 1), sim.chance(0, group, sim.WEEKS)   # a route with offset 0
        assert round(first, 3) == 0.20 and round(first - last, 3) == drop
    weights = dict(zip(sim.HABITS, sim.HABIT_WEIGHTS))
    assert sum(h * w for h, w in weights.items()) / sum(weights.values()) == 1.0   # habits don't shift the rate


def test_what_comes_out_is_close_to_what_went_in():
    tagged, control = sim.weekly_rates(CITY, tagged=True), sim.weekly_rates(CITY, tagged=False)
    assert 0.16 <= mean(sim.weekly_rates(CITY)[:1]) <= 0.24          # about 20 % in week 1
    assert -0.18 <= tagged[-1] - tagged[0] <= -0.08                  # 12.9 points went in (one week's noise: a few points)
    assert -0.08 <= control[-1] - control[0] <= 0.01                 # 3.4 points went in


def test_only_items_wrong_in_this_cart_and_notices_only_on_tagged_routes():
    tagged = {r.id for r in CITY.routes if r.tagged}
    for v in CITY.visits:
        assert v.contaminated == bool(v.items) and len(v.items) <= 3
        assert all(not judge(SF, item, v.bin_type, "en").ok for item in v.items)   # never glass in SF's blue cart
        assert v.notice == (v.contaminated and v.route in tagged)


def test_carts_stay_on_their_route_in_the_sunset():
    lines = {r.id: r.line for r in CITY.routes}
    for v in CITY.visits:
        (lat, west), (_, east) = lines[v.route]
        assert abs(v.latitude - lat) <= 1.01e-4 and west - 1e-4 <= v.longitude <= east + 1e-4   # 11 m, plus rounding


def test_the_api_says_it_is_simulated_and_stays_small(tmp_path):
    r = make_client(tmp_path).get("/api/simulated")
    data = r.json()
    assert r.status_code == 200 and data["simulated"] is True and data["label"] == "Simulated data"
    assert "Spokane" in data["note"] and len(r.content) < 100_000      # a summary, not 3,840 visits
    assert len(data["carts"]) == 480 and len(data["routes"]) == 6 and len(data["dates"]) == 8
    assert data["tagged_rates"] == sim.weekly_rates(CITY, tagged=True)
    assert data["top_items"][0][0] == "plastic_film"
    assert sum(n for _, n in data["top_items"]) == sum(len(v.items) for v in CITY.visits)
