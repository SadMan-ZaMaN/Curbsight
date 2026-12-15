"""The JSON API under /api/: for programs (and /docs). The inspector's screens are in app/pages.py.

Every route is a thin layer over app/store.py.
"""
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, Query, UploadFile
from fastapi.responses import FileResponse
from sqlmodel import Session, col, select

from app import sim, store
from app.models import Inspection
from app.store import CityOut, Context, InspectionError, InspectionOut


def register_api(app: FastAPI, ctx: Context) -> None:
    """Add the /api/ routes to `app`."""

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/cities", response_model=list[CityOut])
    def list_cities() -> list[CityOut]:
        return [CityOut(id=r.jurisdiction.id, name=r.jurisdiction.name, languages=r.languages, bins=r.bins)
                for r in ctx.cities.values()]

    @app.get("/api/simulated", response_model=sim.SimSummary)
    def simulated() -> sim.SimSummary:
        """SIMULATED DATA for the dashboard: a made-up city's eight weeks of inspections (app/sim.py)."""
        return sim.summarize_city(sim.simulated_city(ctx.rules_for(sim.CITY)))

    @app.post("/api/inspections", status_code=201, response_model=InspectionOut)
    def create_inspection(
        photo: Annotated[UploadFile, File(description="photo of the open bin")],
        city: Annotated[str, Form(description="rules file id, e.g. boise")],
        bin_type: Annotated[str, Form(description="recycling, organics or trash")],
        route: Annotated[str | None, Form()] = None,
        latitude: Annotated[float | None, Form(ge=-90, le=90)] = None,
        longitude: Annotated[float | None, Form(ge=-180, le=180)] = None,
        lang: Annotated[str, Form()] = "en",
        session: Session = Depends(ctx.session),
    ) -> InspectionOut:
        """Upload a photo: find the items, judge them under the city's rules, save, and return the result."""
        insp = store.create_inspection(ctx, session, photo.file, city, bin_type, route, latitude, longitude)
        return store.to_out(insp, ctx.rules_for(city), lang)

    @app.get("/api/inspections", response_model=list[InspectionOut])
    def list_inspections(limit: Annotated[int, Query(ge=1, le=200)] = 50, lang: str = "en",
                         session: Session = Depends(ctx.session)) -> list[InspectionOut]:
        """The latest inspections, newest first."""
        rows = session.exec(select(Inspection).order_by(col(Inspection.id).desc()).limit(limit)).all()
        return [store.to_out(insp, ctx.cities[insp.city], lang) for insp in rows]

    @app.get("/api/inspections/{inspection_id}", response_model=InspectionOut)
    def get_inspection(inspection_id: int, lang: str = "en",
                       session: Session = Depends(ctx.session)) -> InspectionOut:
        insp = store.get_inspection(session, inspection_id)
        return store.to_out(insp, ctx.cities[insp.city], lang)

    @app.get("/api/inspections/{inspection_id}/photo")
    def get_photo(inspection_id: int) -> FileResponse:
        path = ctx.photos / f"{inspection_id}.jpg"    # inspection_id is an int, so no "../" tricks
        if not path.exists():
            raise InspectionError(404, f"no photo for inspection {inspection_id}")
        return FileResponse(path, media_type="image/jpeg")
