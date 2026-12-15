"""Tests for the impact estimate (app/impact.py) and its chart: difference-in-differences with a bootstrap
confidence interval (step 4.1, concept 22). Small hand-made cities check the arithmetic; the simulated city
checks that the estimate finds the effect that was put in."""
from datetime import date

from app import charts, impact, sim
from tests.test_api import CITIES, make_client


def tiny_city(weeks_by_cart: dict[str, list[bool]], tagged_routes: set[str]) -> sim.SimCity:
    """A hand-made city: cart "R1-01" is on route R1; one bool per week, True = contaminated."""
    routes = sorted({cart.split("-")[0] for cart in weeks_by_cart})
    visits = []
    for cart, weeks in weeks_by_cart.items():
        for week, dirty in enumerate(weeks, start=1):
            visits.append(sim.SimVisit(route=cart.split("-")[0], cart=cart, week=week, date=date(2026, 10, week),
                                       latitude=0, longitude=0, bin_type="recycling", contaminated=dirty,
                                       items=["plastic_film"] if dirty else [], notice=False))
    return sim.SimCity(city="test", bin_type="recycling", seed=0, weeks=len(next(iter(weeks_by_cart.values()))),
                       first_week=date(2026, 10, 1),
                       routes=[sim.SimRoute(id=r, tagged=r in tagged_routes, line=[(0, 0), (0, 1)]) for r in routes],
                       visits=visits)


def test_each_carts_change_is_after_minus_before_in_its_own_group():
    city = tiny_city({"T-1": [True, True, False, False],    # tagged: dirty, then clean     -> -1
                      "T-2": [True, False, False, False],   # half the first weeks dirty    -> -0.5
                      "C-1": [True, True, True, False],     # control                       -> -0.5
                      "C-2": [False, False, False, False]}, tagged_routes={"T"})
    tagged, control = impact.cart_changes(city, before=[1, 2], after=[3, 4])
    assert sorted(tagged) == [-1.0, -0.5] and sorted(control) == [-0.5, 0.0]
    assert impact.did(tagged, control) == -0.75 - (-0.25)        # tags' extra change: -0.5


def test_the_bootstrap_is_repeatable_and_brackets_the_estimate():
    tagged, control = [-1.0, 0.0, -0.5, 0.0, -1.0] * 20, [0.0, -0.5, 0.0, 0.0, 0.5] * 20
    first = impact.bootstrap_ci(tagged, control)
    assert first == impact.bootstrap_ci(tagged, control)                      # same seed, same interval
    assert first != impact.bootstrap_ci(tagged, control, seed=7)
    low, high = first
    assert low < impact.did(tagged, control) < high


def test_no_spread_in_the_data_means_no_spread_in_the_interval():
    low, high = impact.bootstrap_ci([-1.0] * 50, [0.0] * 50, draws=200)
    assert low == high == -1.0


def test_fewer_carts_give_a_wider_interval():
    tagged, control = [-1.0, 0.0, 0.0, -1.0, 0.0], [0.0, 0.0, -1.0, 0.0, 0.0]
    narrow = impact.bootstrap_ci(tagged * 40, control * 40)
    wide = impact.bootstrap_ci(tagged * 4, control * 4)
    assert wide[1] - wide[0] > 2 * (narrow[1] - narrow[0])


def test_the_effect_put_in_follows_the_straight_line():
    full = -(sim.TAGGED_DROP - sim.CONTROL_DROP)                              # -0.095 from week 1 to week 8
    assert abs(impact.effect_put_in([1], [8]) - full) < 1e-12
    assert abs(impact.effect_put_in([1, 2], [7, 8]) - full * 6 / 7) < 1e-12   # averages cover 6/7 of the line


def test_on_the_simulated_city_two_inspections_each_side_find_the_effect_and_one_cannot_tell():
    two, one = impact.estimates(sim.simulated_city(CITIES[sim.CITY]))
    assert two.carts == one.carts == (240, 240)
    assert round(two.did * 100, 1) == -10.0                                  # seed 1383 (2026-12-16)
    assert two.low <= two.put_in <= two.high and two.clear_of_zero           # contains -8.1, misses 0
    assert one.low < 0 < one.high and not one.clear_of_zero                  # -16.7 to +0.8
    assert abs(two.did - (two.tagged_change - two.control_change)) < 1e-12


def test_the_interval_chart_always_shows_zero():
    # The whole range is above +5, so the axis would start at +5 if zero weren't added on purpose.
    # (A first version used 1.2 to 6.1, which rounds down to 0 anyway: deliberate bug row 83 broke no test.)
    chart = charts.interval_chart([("A", 8.0, 6.2, 11.1)])
    labels = [label for _, label in chart["ticks"]]
    assert labels == ["0", "+5", "+10", "+15"] and chart["zero"] == charts.IV_LEFT
    row = chart["rows"][0]
    assert row["x1"] < row["x"] < row["x2"] and row["range"] == "+6.2 to +11.1"


def test_the_dashboard_says_what_tagging_did_and_when_the_data_cannot_tell(tmp_path):
    page = make_client(tmp_path).get("/dashboard").text
    assert "Did the tags work?" in page
    assert "−10.0 points" in page and "95% interval −16.5 to −3.8" in page
    # The first is said only when the interval misses zero, the second only when it doesn't. A key named
    # like a dict method (`clear`) once made both depend on nothing (Jinja found dict.clear, always true).
    assert "Zero is outside the interval" in page
    assert "it includes zero, so that" in page
    assert "the interval contains it" in page
