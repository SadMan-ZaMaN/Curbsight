"""Did tagging work? Difference-in-differences with a bootstrap confidence interval (step 4.1, concept 22).

DiD = (change on tagged routes) − (change on control routes). Subtracting the control routes removes
whatever happened to every route (the season, a mailed flyer). The bootstrap resamples carts, each with its
own before and after, 2,000 times; the middle 95% of the answers is the confidence interval.

Run on the SIMULATED city (app/sim.py), it shows the method and what a city would see. It is not evidence
that CurbSight's notices work: that needs a real pilot.
"""
import random
import statistics
from dataclasses import dataclass

from app import sim

DRAWS = 2000        # bootstrap resamples
LEVEL = 0.95        # a 95% confidence interval


def cart_changes(city: sim.SimCity, before: list[int], after: list[int]) -> tuple[list[float], list[float]]:
    """Each cart's change: its share of contaminated inspections in `after` minus in `before`.
    Returns (tagged carts' changes, control carts' changes)."""
    tagged_routes = {r.id for r in city.routes if r.tagged}
    weeks: dict[str, dict[int, bool]] = {}
    route_of: dict[str, str] = {}
    for v in city.visits:
        weeks.setdefault(v.cart, {})[v.week] = v.contaminated
        route_of[v.cart] = v.route
    tagged, control = [], []
    for cart, seen in weeks.items():
        change = (statistics.mean(seen[w] for w in after)
                  - statistics.mean(seen[w] for w in before))
        if route_of[cart] in tagged_routes:
            tagged.append(change)
        else:
            control.append(change)
    return tagged, control


def did(tagged: list[float], control: list[float]) -> float:
    return statistics.mean(tagged) - statistics.mean(control)


def bootstrap_ci(tagged: list[float], control: list[float], draws: int = DRAWS,
                 seed: int = sim.SEED) -> tuple[float, float]:
    """Percentile bootstrap: resample each group's carts with replacement, recompute the DiD, keep the
    middle 95%. Our own seeded generator, so the same data always gives the same interval."""
    rng = random.Random(seed)
    results = []
    for _ in range(draws):
        results.append(did(rng.choices(tagged, k=len(tagged)), rng.choices(control, k=len(control))))
    # quantiles(n=40) cuts the sorted results into 40 equal parts: the first cut is 2.5%, the last 97.5%.
    cuts = statistics.quantiles(results, n=40, method="inclusive")
    return cuts[0], cuts[-1]


def effect_put_in(before: list[int], after: list[int]) -> float:
    """The DiD the simulation was built to produce over these weeks. Each route's chance falls in a straight
    line from week 1 to the last week, so averaged weeks cover only part of the whole drop."""
    def share_of_drop(weeks: list[int]) -> float:
        return statistics.mean((w - 1) / (sim.WEEKS - 1) for w in weeks)
    return -(sim.TAGGED_DROP - sim.CONTROL_DROP) * (share_of_drop(after) - share_of_drop(before))


@dataclass
class Estimate:
    name: str
    before: list[int]
    after: list[int]
    carts: tuple[int, int]          # (tagged, control)
    tagged_change: float
    control_change: float
    did: float
    low: float
    high: float
    put_in: float                   # what the simulation was built to produce

    @property
    def clear_of_zero(self) -> bool:
        """True when the whole interval is on one side of zero: the data can tell an effect from none."""
        return self.high < 0 or self.low > 0


def estimate(city: sim.SimCity, name: str, before: list[int], after: list[int]) -> Estimate:
    tagged, control = cart_changes(city, before, after)
    low, high = bootstrap_ci(tagged, control)
    return Estimate(name=name, before=before, after=after, carts=(len(tagged), len(control)),
                    tagged_change=statistics.mean(tagged), control_change=statistics.mean(control),
                    did=did(tagged, control), low=low, high=high, put_in=effect_put_in(before, after))


_made: dict[int, list[Estimate]] = {}


def estimates(city: sim.SimCity) -> list[Estimate]:
    """The two designs the dashboard compares: two inspections each side (the headline), and one."""
    if id(city) not in _made:
        last = city.weeks
        _made[id(city)] = [
            estimate(city, "Two inspections before, two after", [1, 2], [last - 1, last]),
            estimate(city, "One inspection before, one after", [1], [last]),
        ]
    return _made[id(city)]
