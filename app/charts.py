"""Chart geometry for the dashboard: numbers in, pixel positions out (step 3.7, concept 21).

The charts are SVG written by a template. This module only does the arithmetic, so a test can check
that 20% lands where it should without a browser. SVG's y axis points down: a bigger value has a
smaller y.
"""
import math
from dataclasses import dataclass
from datetime import date

# The trend chart's drawing area, in SVG units (the <svg> scales to the screen's width).
WIDTH, HEIGHT = 340, 230
LEFT, RIGHT, TOP, BOTTOM = 36, 52, 12, 200    # plot edges: room for "30%" on the left, "16.2%" on the right
TICKS = [0.0, 0.10, 0.20, 0.30]               # y axis: always from 0, so a fall isn't exaggerated
MIN_LABEL_GAP = 14                            # end labels closer than this would overlap: drop them


def scale(value: float, lo: float, hi: float, start: float, end: float) -> float:
    """A straight-line scale: lo -> start, hi -> end. For y, start is the bottom and end the top."""
    return start + (value - lo) / (hi - lo) * (end - start)


def pct_label(value: float) -> str:
    return f"{value * 100:.1f}%"


def short_date(day: date) -> str:
    return f"{day:%b} {day.day}"            # "Oct 5": no leading zero, on Windows and Linux alike


@dataclass
class Series:
    key: str          # CSS class: "tagged" or "control"
    name: str
    values: list[float]
    points: str = ""          # "x,y x,y ..." for <polyline>
    end: tuple[float, float] = (0, 0)
    end_label: str = ""       # empty when it would collide with the other series' label


@dataclass
class TrendChart:
    width: int
    height: int
    left: int
    right: int
    top: int
    bottom: int
    ticks: list[tuple[float, str]]        # (y, "10%")
    dates: list[tuple[float, str]]        # (x, "Oct 5") for every other week
    columns: list[dict]                   # one hover column per week: x, left, width, date and readings
    series: list[Series]


def trend_chart(days: list[date], series: list[Series], top_value: float = TICKS[-1]) -> TrendChart:
    """Weekly rates -> polylines, axis ticks and one hover column per week."""
    n = len(days)
    plot_right = WIDTH - RIGHT

    def x(i: int) -> float:
        return round(scale(i, 0, n - 1, LEFT, plot_right), 1)

    def y(v: float) -> float:
        return round(scale(v, 0, top_value, BOTTOM, TOP), 1)

    for s in series:
        s.points = " ".join(f"{x(i)},{y(v)}" for i, v in enumerate(s.values))
        s.end = (x(n - 1), y(s.values[-1]))
        s.end_label = pct_label(s.values[-1])
    ends = sorted(s.end[1] for s in series)
    if any(b - a < MIN_LABEL_GAP for a, b in zip(ends, ends[1:])):
        for s in series:             # the legend, the hover readout and the table still give the values
            s.end_label = ""

    step = (plot_right - LEFT) / (n - 1)
    columns = []
    for i, day in enumerate(days):
        columns.append({"x": x(i), "left": round(x(i) - step / 2, 1), "width": round(step, 1),
                        "date": short_date(day),
                        "readings": [(s.key, s.name, pct_label(s.values[i])) for s in series]})
    return TrendChart(width=WIDTH, height=HEIGHT, left=LEFT, right=plot_right, top=TOP, bottom=BOTTOM,
                      ticks=[(y(t), f"{t * 100:.0f}%") for t in TICKS if t <= top_value],
                      dates=[(x(i), short_date(d)) for i, d in enumerate(days) if i % 2 == 0],
                      columns=columns, series=series)


def bars(counts: list[tuple[str, int]]) -> list[dict]:
    """Top-contaminants rows: name, count and bar length as a share of the largest (100 = full width)."""
    if not counts:
        return []
    biggest = max(count for _, count in counts)
    return [{"name": name, "count": count, "width": round(count / biggest * 100, 1)} for name, count in counts]


# ---------------------------------------------------------------- the impact estimate: a dot with its range

IV_WIDTH, IV_LEFT, IV_RIGHT = 340, 12, 328
IV_ROW, IV_TOP = 46, 20                       # each row's height; room above for the axis labels


def nice_floor(value: float, step: float) -> float:
    return math.floor(value / step) * step


def nice_ceil(value: float, step: float) -> float:
    return math.ceil(value / step) * step


def interval_chart(rows: list[tuple[str, float, float, float]], step: float = 5.0) -> dict:
    """Rows of (name, estimate, low, high) in points -> x positions on one shared axis that always shows 0,
    so a reader sees at once whether a range crosses "no effect"."""
    lo = nice_floor(min([low for _, _, low, _ in rows] + [0.0]), step)
    hi = nice_ceil(max([high for _, _, _, high in rows] + [0.0]), step)

    def x(v: float) -> float:
        return round(scale(v, lo, hi, IV_LEFT, IV_RIGHT), 1)

    ticks = []
    v = lo
    while v <= hi + 1e-9:
        ticks.append((x(v), "0" if abs(v) < 1e-9 else f"{v:+.0f}".replace("-", "−")))
        v += step
    drawn = []
    for i, (name, est, low, high) in enumerate(rows):
        y = IV_TOP + IV_ROW * i + IV_ROW / 2 + 6
        drawn.append({"name": name, "y": y, "x": x(est), "x1": x(low), "x2": x(high),
                      "label": points_label(est), "range": f"{points_label(low)} to {points_label(high)}"})
    return {"width": IV_WIDTH, "height": IV_TOP + IV_ROW * len(rows) + 8, "zero": x(0.0),
            "ticks": ticks, "rows": drawn, "top": IV_TOP}


def points_label(value: float) -> str:
    """-10.04 -> "−10.0", with a real minus sign; 0.8 -> "+0.8"."""
    return f"{value:+.1f}".replace("-", "−")
