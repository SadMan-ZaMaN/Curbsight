"""The web app: HTTP endpoints around the photo -> verdict pipeline.

Run it (from the project root):
    uvicorn app.main:create_app --factory --reload
then open http://127.0.0.1:8000/docs to try every endpoint in the browser.

JSON endpoints live under /api/. The inspector's HTML pages (step 3.2) will use plain paths.
Where data goes: storage/curbsight.db (SQLite) and storage/photos/<id>.jpg, or the folder
named by the CURBSIGHT_STORAGE environment variable.
"""
import os
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel
from sqlmodel import Session, col, select

from app.classes import BIN_TYPES
from app.models import Detection, Inspection, make_engine
from app.pipeline import ROOT, Detector, Problem, analyze, get_cities, get_detector, open_image, summarize
from app.rules import CityRules, Verdict, judge

STORAGE = Path(os.environ.get("CURBSIGHT_STORAGE", ROOT / "storage"))
MAX_UPLOAD_BYTES = 20 * 1024 * 1024     # refuse uploads above 20 MB
PHOTO_MAX_SIDE = 1600                   # the stored copy is at most this big; boxes keep the analysed size


# ---------------------------------------------------------------- what the API sends back (JSON)

class DetectionOut(BaseModel):
    id: int
    item: str
    confidence: float | None
    box: list[float]              # [x1, y1, x2, y2] in pixels of the analysed photo (see image_size)
    source: str                   # "ai" or "inspector"
    kept: bool
    verdict: Verdict              # built from the city's rules file when read, in the requested language


class InspectionOut(BaseModel):
    id: int
    created_at: datetime          # UTC
    city: str
    bin_type: str
    route: str | None
    latitude: float | None
    longitude: float | None
    image_size: tuple[int, int]   # (width, height) the boxes refer to; the stored photo may be smaller
    model: str
    seconds: float
    status: str
    contaminated: bool
    hazard: bool
    photo_url: str
    detections: list[DetectionOut]
    problems: list[Problem]       # wrong items among the kept boxes, hazards first


class CityOut(BaseModel):
    id: str
    name: str
    languages: list[str]
    bins: dict[str, dict[str, str]]   # bin type -> display name per language


# ---------------------------------------------------------------- helpers

def to_out(insp: Inspection, rules: CityRules, lang: str) -> InspectionOut:
    """Database rows -> the JSON the app sends. Verdict texts come from the rules file, in `lang`."""
    detections = []
    for row in insp.detections:
        detections.append(DetectionOut(
            id=row.id, item=row.item, confidence=row.confidence, box=[row.x1, row.y1, row.x2, row.y2],
            source=row.source, kept=row.kept, verdict=judge(rules, row.item, insp.bin_type, lang)))
    problems = summarize([d.verdict for d in detections if d.kept])
    return InspectionOut(
        id=insp.id, created_at=insp.created_at, city=insp.city, bin_type=insp.bin_type, route=insp.route,
        latitude=insp.latitude, longitude=insp.longitude, image_size=(insp.image_width, insp.image_height),
        model=insp.model, seconds=insp.seconds, status=insp.status,
        contaminated=bool(problems), hazard=any(p.hazard for p in problems),
        photo_url=f"/api/inspections/{insp.id}/photo", detections=detections, problems=problems)


def save_photo(img: Image.Image, path: Path) -> None:
    """Store a smaller, clean copy: upright, and without metadata (no GPS, no phone model)."""
    copy = img.copy()
    copy.thumbnail((PHOTO_MAX_SIDE, PHOTO_MAX_SIDE))   # only ever shrinks
    copy.save(path, "JPEG", quality=85)                # no exif= argument, so no metadata is written


# ---------------------------------------------------------------- the app

def create_app(storage: Path = STORAGE, detector: Detector | None = None,
               cities: dict[str, CityRules] | None = None,
               max_upload_bytes: int = MAX_UPLOAD_BYTES) -> FastAPI:
    """Build the app. Tests pass a temporary folder, a fake detector and their own rules."""
    app = FastAPI(title="CurbSight", version="0.1",
                  description="Bin photo -> contaminants -> verdicts under each city's own rules.")
    engine = make_engine(storage / "curbsight.db")
    photos = storage / "photos"
    photos.mkdir(parents=True, exist_ok=True)
    cities = get_cities() if cities is None else cities

    def get_session() -> Iterator[Session]:
        """One database session per request, closed afterwards (FastAPI runs this for us)."""
        with Session(engine) as session:
            yield session

    def rules_for(city: str) -> CityRules:
        if city not in cities:
            raise HTTPException(422, f"unknown city '{city}'; known: {sorted(cities)}")
        return cities[city]

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/cities", response_model=list[CityOut])
    def list_cities() -> list[CityOut]:
        return [CityOut(id=r.jurisdiction.id, name=r.jurisdiction.name, languages=r.languages, bins=r.bins)
                for r in cities.values()]

    @app.post("/api/inspections", status_code=201, response_model=InspectionOut)
    def create_inspection(
        photo: Annotated[UploadFile, File(description="photo of the open bin")],
        city: Annotated[str, Form(description="rules file id, e.g. boise")],
        bin_type: Annotated[str, Form(description="recycling, organics or trash")],
        route: Annotated[str | None, Form()] = None,
        latitude: Annotated[float | None, Form(ge=-90, le=90)] = None,
        longitude: Annotated[float | None, Form(ge=-180, le=180)] = None,
        lang: Annotated[str, Form()] = "en",
        session: Session = Depends(get_session),
    ) -> InspectionOut:
        """Upload a photo: find the items, judge them under the city's rules, save, and return the result."""
        rules = rules_for(city)                       # check the cheap things before reading the file
        if bin_type not in BIN_TYPES:
            raise HTTPException(422, f"unknown bin type '{bin_type}'; expected one of {list(BIN_TYPES)}")
        data = photo.file.read(max_upload_bytes + 1)  # never read more than the limit
        if len(data) > max_upload_bytes:
            raise HTTPException(413, f"photo larger than {max_upload_bytes // (1024 * 1024)} MB")
        try:
            img = open_image(data)
        except (OSError, Image.DecompressionBombError):   # OSError includes "cannot identify image file"
            raise HTTPException(422, "the upload is not a readable image")

        analysis = analyze(img, city, bin_type, lang, detector=detector or get_detector(), cities=cities)

        insp = Inspection(city=city, bin_type=bin_type, route=route, latitude=latitude, longitude=longitude,
                          image_width=analysis.image_size[0], image_height=analysis.image_size[1],
                          model=analysis.model, seconds=analysis.seconds,
                          contaminated=analysis.contaminated, hazard=analysis.hazard)
        session.add(insp)
        for d in analysis.detections:
            x1, y1, x2, y2 = d.box
            session.add(Detection(inspection=insp, item=d.item, confidence=d.confidence,
                                  x1=x1, y1=y1, x2=x2, y2=y2))
        session.flush()                               # the database hands out insp.id (not committed yet)
        save_photo(img, photos / f"{insp.id}.jpg")    # if this fails, the rows are rolled back
        session.commit()
        session.refresh(insp)
        return to_out(insp, rules, lang)

    @app.get("/api/inspections", response_model=list[InspectionOut])
    def list_inspections(limit: Annotated[int, Query(ge=1, le=200)] = 50, lang: str = "en",
                         session: Session = Depends(get_session)) -> list[InspectionOut]:
        """The latest inspections, newest first."""
        rows = session.exec(select(Inspection).order_by(col(Inspection.id).desc()).limit(limit)).all()
        return [to_out(insp, cities[insp.city], lang) for insp in rows]

    @app.get("/api/inspections/{inspection_id}", response_model=InspectionOut)
    def get_inspection(inspection_id: int, lang: str = "en",
                       session: Session = Depends(get_session)) -> InspectionOut:
        insp = session.get(Inspection, inspection_id)
        if insp is None:
            raise HTTPException(404, f"no inspection {inspection_id}")
        return to_out(insp, cities[insp.city], lang)

    @app.get("/api/inspections/{inspection_id}/photo")
    def get_photo(inspection_id: int) -> FileResponse:
        path = photos / f"{inspection_id}.jpg"        # inspection_id is an int, so no "../" tricks
        if not path.exists():
            raise HTTPException(404, f"no photo for inspection {inspection_id}")
        return FileResponse(path, media_type="image/jpeg")

    return app
