"""The city's dashboard and the SB 1383 record exports (step 3.7, concept 21, decision D35).

/dashboard                 the simulated city: map, trend, top contaminants (all labelled "Simulated data")
/dashboard/records.csv     the simulated city's inspections as SB 1383 records (simulated = yes on every row)
/inspections.csv           the real, confirmed inspections in the same columns, each with its notice link
"""
from fastapi import Depends, FastAPI, Request, Response
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select

from app import charts, impact, records, sim
from app.models import Inspection
from app.store import Context

TAGGED, CONTROL = "Tagged routes", "Control routes (no tags)"


def csv_response(body: bytes, filename: str) -> Response:
    """A file download. no-store: a city's records shouldn't sit in a shared computer's cache."""
    return Response(body, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"',
                             "Cache-Control": "no-store"})


def register_dashboard(app: FastAPI, ctx: Context, templates: Jinja2Templates) -> None:

    def city_and_rules():
        rules = ctx.rules_for(sim.CITY)
        return sim.simulated_city(rules), rules

    @app.get("/dashboard", response_class=HTMLResponse)
    def dashboard(request: Request) -> HTMLResponse:
        city, rules = city_and_rules()
        summary = sim.summarize_city(city)
        visits = city.visits
        dirty = sum(v.contaminated for v in visits)
        tagged = summary.tagged_rates
        control = summary.control_rates
        trend = charts.trend_chart(summary.dates, [charts.Series("tagged", TAGGED, tagged),
                                                   charts.Series("control", CONTROL, control)])
        top = charts.bars([(rules.items[item].name["en"], count) for item, count in summary.top_items])
        found = impact.estimates(city)          # [two inspections each side (the headline), one each side]
        ranges = charts.interval_chart([(e.name, e.did * 100, e.low * 100, e.high * 100) for e in found])
        return templates.TemplateResponse(request, "dashboard.html", {
            "summary": summary, "trend": trend, "top": top,
            "city_name": rules.jurisdiction.name, "bin_name": rules.bins[sim.BIN_TYPE]["en"],
            "carts": len(summary.carts), "visits": len(visits), "weeks": city.weeks,
            "dirty": dirty, "dirty_share": charts.pct_label(dirty / len(visits)),
            "notices": sum(v.notice for v in visits),
            "change": {"tagged": round((tagged[-1] - tagged[0]) * 100, 1),
                       "control": round((control[-1] - control[0]) * 100, 1),
                       "tagged_from": charts.pct_label(tagged[0]), "tagged_to": charts.pct_label(tagged[-1]),
                       "control_from": charts.pct_label(control[0]), "control_to": charts.pct_label(control[-1])},
            "dates": [charts.short_date(d) for d in summary.dates],
            # Key names mustn't be dict methods (clear, values, items, ...): Jinja's `x.clear` finds the method first.
            "impact": [{"name": e.name, "carts": e.carts, "clear_of_zero": e.clear_of_zero,
                        "tagged": charts.points_label(e.tagged_change * 100),
                        "control": charts.points_label(e.control_change * 100),
                        "did": charts.points_label(e.did * 100), "low": charts.points_label(e.low * 100),
                        "high": charts.points_label(e.high * 100), "put_in": charts.points_label(e.put_in * 100),
                        "contains_put_in": e.low <= e.put_in <= e.high} for e in found],
            "ranges": ranges, "draws": impact.DRAWS,
            "map_data": {"routes": [r.model_dump() for r in summary.routes],
                         "carts": [c.model_dump() for c in summary.carts],
                         "dates": [charts.short_date(d) for d in summary.dates]},
        })

    @app.get("/dashboard/records.csv")
    def simulated_records() -> Response:
        city, rules = city_and_rules()
        return csv_response(records.to_csv(records.sim_rows(city, rules)),
                            f"curbsight-SIMULATED-route-reviews-{city.city}.csv")

    @app.get("/inspections.csv")
    def inspection_records(request: Request, session: Session = Depends(ctx.session)) -> Response:
        rows = session.exec(select(Inspection).order_by(Inspection.id)).all()
        return csv_response(
            records.to_csv(records.inspection_rows(
                rows, ctx.rules_for, lambda i: str(request.url_for("notice", inspection_id=i)))),
            "curbsight-route-reviews.csv")
