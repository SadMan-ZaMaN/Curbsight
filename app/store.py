"""What the JSON API and the inspector's pages both do with inspections.

create -> read -> fix (remove a box, add a missed item) -> confirm.

app/api.py (JSON for programs) and app/pages.py (HTML for people) are thin layers over these
functions, so a verdict can never differ between the two. A refused request raises
InspectionError with the HTTP status to answer with; app/main.py turns it into JSON or HTML.
"""
import logging
import secrets
import threading
from collections.abc import Iterator
from typing import BinaryIO
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PIL import Image
from pydantic import BaseModel
from sqlalchemy import Engine
from sqlmodel import Session, select

from app.classes import BIN_TYPES, CLASSES
from app.models import Detection, FrozenVerdict, Inspection, PhotoCheck, ResidentLink, utc_now
from app.pipeline import Detector, Problem, analyze, get_detector, open_image, summarize
from app.quality import measure, warnings
from app.rules import CityRules, Verdict, judge

PHOTO_MAX_SIDE = 1600       # the stored copy is at most this big; boxes keep the analysed size
log = logging.getLogger("curbsight")
# For the inspector: what happened and what to do. The error itself goes to the server's log (M33).
CHECK_FAILED = ("the photo couldn't be checked because of a fault on our side, not in your photo. "
                "Nothing was saved, so send it again")


class InspectionError(Exception):
    """A request we refuse, and the HTTP status to answer with (404, 409, 413, 422, or 503 when the model fails)."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


# One photo at a time: opening, analysing and saving it. On a server with 0.1 CPU and 512 MB, three
# 12 MP photos sent at once took 45-55 s each and filled all 512 MB; one after another, about 6.5 s each.
ONE_PHOTO_AT_A_TIME = threading.Lock()


@dataclass
class Context:
    """What every route needs. create_app() builds one; tests build theirs with fakes."""
    engine: Engine
    photos: Path                          # folder of stored photos, <id>.jpg
    cities: dict[str, CityRules]
    detector: Detector | None             # None = load the real model on the first upload
    max_upload_bytes: int
    public_demo: bool = False             # True on a public link: no locations kept (D32)

    def session(self) -> Iterator[Session]:
        """One database session per request, closed afterwards (used as a FastAPI dependency)."""
        with Session(self.engine) as session:
            yield session

    def rules_for(self, city: str) -> CityRules:
        if city not in self.cities:
            raise InspectionError(422, f"unknown city '{city}'; known: {sorted(self.cities)}")
        return self.cities[city]


# ---------------------------------------------------------------- what gets sent back (JSON, and the pages' data)

class DetectionOut(BaseModel):
    id: int
    item: str
    confidence: float | None      # None for an item the inspector added
    box: list[float] | None       # [x1, y1, x2, y2] in pixels of the analysed photo; None if added by hand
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
    status: str                   # "needs_review" or "confirmed"
    confirmed_at: datetime | None
    contaminated: bool
    hazard: bool
    photo_url: str
    detections: list[DetectionOut]
    problems: list[Problem]       # wrong items among the kept ones, hazards first
    sharpness: float | None       # app/quality.py; None for inspections from before step 4.4
    brightness: float | None
    photo_warnings: list[str]     # "blurry", "dark": the result may have missed items (or invented some)


class CityOut(BaseModel):
    id: str
    name: str
    languages: list[str]
    bins: dict[str, dict[str, str]]   # bin type -> display name per language


def verdict_of(row: Detection, bin_type: str, rules: CityRules, lang: str) -> Verdict:
    """The verdict frozen at confirmation if there is one (D30), else the rules file's verdict now (D19)."""
    if lang not in rules.languages:
        lang = rules.languages[0]                 # the same fallback judge() uses
    for frozen in row.frozen:
        if frozen.lang == lang:
            return Verdict.model_validate_json(frozen.verdict)
    return judge(rules, row.item, bin_type, lang)


def to_out(insp: Inspection, rules: CityRules, lang: str) -> InspectionOut:
    """Database rows -> what the API and the pages show, in `lang`. Texts come from the rules file
    until the inspection is confirmed, then from the verdicts frozen at that moment."""
    detections = []
    for row in insp.detections:
        box = None if row.x1 is None else [row.x1, row.y1, row.x2, row.y2]
        detections.append(DetectionOut(
            id=row.id, item=row.item, confidence=row.confidence, box=box, source=row.source,
            kept=row.kept, verdict=verdict_of(row, insp.bin_type, rules, lang)))
    problems = summarize([d.verdict for d in detections if d.kept])
    check = insp.photo_check
    return InspectionOut(
        id=insp.id, created_at=insp.created_at, city=insp.city, bin_type=insp.bin_type, route=insp.route,
        latitude=insp.latitude, longitude=insp.longitude, image_size=(insp.image_width, insp.image_height),
        model=insp.model, seconds=insp.seconds, status=insp.status, confirmed_at=insp.confirmed_at,
        contaminated=bool(problems), hazard=any(p.hazard for p in problems),
        photo_url=f"/api/inspections/{insp.id}/photo", detections=detections, problems=problems,
        sharpness=check.sharpness if check else None, brightness=check.brightness if check else None,
        photo_warnings=warnings(check.sharpness, check.brightness) if check else [])


def save_photo(img: Image.Image, path: Path) -> None:
    """Store a smaller, clean copy: upright, and without metadata (no GPS, no phone model)."""
    copy = img.copy()
    copy.thumbnail((PHOTO_MAX_SIDE, PHOTO_MAX_SIDE))   # only ever shrinks
    copy.save(path, "JPEG", quality=85)                # no exif= argument, so no metadata is written


def refresh_summary(insp: Inspection, rules: CityRules) -> None:
    """Keep the stored contaminated/hazard columns in step with the kept items (the dashboard counts them)."""
    problems = summarize([judge(rules, d.item, insp.bin_type) for d in insp.detections if d.kept])
    insp.contaminated = bool(problems)
    insp.hazard = any(p.hazard for p in problems)


# ---------------------------------------------------------------- create and read

def create_inspection(ctx: Context, session: Session, photo: BinaryIO, city: str, bin_type: str,
                      route: str | None = None, latitude: float | None = None,
                      longitude: float | None = None) -> Inspection:
    """Upload -> find the items -> judge them -> save rows and a clean photo. Returns the saved inspection."""
    rules = ctx.rules_for(city)                   # check the cheap things before looking at the photo
    if bin_type not in BIN_TYPES:
        raise InspectionError(422, f"unknown bin type '{bin_type}'; expected one of {list(BIN_TYPES)}")
    data = photo.read(ctx.max_upload_bytes + 1)    # never read more than the limit
    if len(data) > ctx.max_upload_bytes:
        raise InspectionError(413, f"photo larger than {ctx.max_upload_bytes // (1024 * 1024)} MB")
    if ctx.public_demo:                           # anyone can read a public demo's inspections (D32)
        latitude = longitude = None

    with ONE_PHOTO_AT_A_TIME:                     # everything that holds the full-size photo in memory
        try:
            img = open_image(data)
        except (OSError, Image.DecompressionBombError):   # OSError includes "cannot identify image file"
            raise InspectionError(422, "the upload is not a readable image")
        try:                                      # the one call we don't control: model files, ONNX Runtime
            analysis = analyze(img, city, bin_type, detector=ctx.detector or get_detector(), cities=ctx.cities)
        except Exception:
            # 503: the photo is fine and nothing was saved, so trying again is the right move (M33).
            log.exception("analysing an upload failed (city=%s, bin=%s)", city, bin_type)
            raise InspectionError(503, CHECK_FAILED)

        insp = Inspection(city=city, bin_type=bin_type, route=route or None, latitude=latitude, longitude=longitude,
                          image_width=analysis.image_size[0], image_height=analysis.image_size[1],
                          model=analysis.model, seconds=analysis.seconds,
                          contaminated=analysis.contaminated, hazard=analysis.hazard)
        session.add(insp)
        for d in analysis.detections:
            x1, y1, x2, y2 = d.box
            session.add(Detection(inspection=insp, item=d.item, confidence=d.confidence, x1=x1, y1=y1, x2=x2, y2=y2))
        session.flush()                           # the database hands out insp.id (not committed yet)
        sharpness, brightness = measure(img)      # warn, never refuse: a blurry photo can still show a battery
        session.add(PhotoCheck(inspection_id=insp.id, sharpness=sharpness, brightness=brightness))
        save_photo(img, ctx.photos / f"{insp.id}.jpg")    # if this fails, the rows are rolled back
    session.commit()
    session.refresh(insp)
    return insp


def get_inspection(session: Session, inspection_id: int) -> Inspection:
    insp = session.get(Inspection, inspection_id)
    if insp is None:
        raise InspectionError(404, f"no inspection {inspection_id}")
    return insp


def resident_token(session: Session, insp: Inspection) -> str:
    """The token of a confirmed inspection's resident link. Confirming makes it; an inspection confirmed
    before links existed (step 3.4's database) gets one the first time its notice is opened."""
    link = session.exec(select(ResidentLink).where(ResidentLink.inspection_id == insp.id)).first()
    if link is None:
        link = ResidentLink(token=secrets.token_urlsafe(32), inspection_id=insp.id)
        session.add(link)
        session.commit()
    return link.token


def inspection_by_token(session: Session, token: str) -> Inspection:
    """The inspection a resident link points to. An unknown token is a plain 404, which says nothing
    about whether that token, or any other, exists."""
    link = session.get(ResidentLink, token)
    if link is None:
        raise InspectionError(404, "this notice link isn't valid")
    return get_inspection(session, link.inspection_id)


# ---------------------------------------------------------------- the inspector's review

def _editable(insp: Inspection) -> None:
    if insp.status == "confirmed":
        raise InspectionError(409, f"inspection {insp.id} is already confirmed and can't be changed")


def toggle_detection(ctx: Context, session: Session, insp: Inspection, detection_id: int) -> None:
    """Remove a wrong box, or put a removed one back."""
    _editable(insp)
    detection = session.get(Detection, detection_id)
    if detection is None or detection.inspection_id != insp.id:   # never touch another inspection's items
        raise InspectionError(404, f"inspection {insp.id} has no item {detection_id}")
    detection.kept = not detection.kept
    session.add(detection)
    refresh_summary(insp, ctx.rules_for(insp.city))
    session.add(insp)
    session.commit()


def add_item(ctx: Context, session: Session, insp: Inspection, item: str) -> None:
    """The inspector saw something the model missed: add it, without a box."""
    _editable(insp)
    if item not in CLASSES:
        raise InspectionError(422, f"unknown item '{item}'")
    session.add(Detection(inspection=insp, item=item, source="inspector"))
    session.flush()
    session.refresh(insp)
    refresh_summary(insp, ctx.rules_for(insp.city))
    session.add(insp)
    session.commit()


def confirm(ctx: Context, session: Session, insp: Inspection) -> None:
    """The inspector has checked every item: lock it, and freeze every item's verdict in every language
    the city has (D30), so its notice keeps saying what it said. Confirming twice changes nothing."""
    if insp.status == "confirmed":
        return
    rules = ctx.rules_for(insp.city)
    refresh_summary(insp, rules)
    for row in insp.detections:                   # removed boxes too: the screen shows them
        for lang in rules.languages:
            verdict = judge(rules, row.item, insp.bin_type, lang)
            session.add(FrozenVerdict(detection_id=row.id, lang=lang, verdict=verdict.model_dump_json()))
    # The resident's link (D33): 32 random bytes, so it can't be guessed from the inspection's number.
    session.add(ResidentLink(token=secrets.token_urlsafe(32), inspection_id=insp.id))
    insp.status = "confirmed"
    insp.confirmed_at = utc_now()
    session.add(insp)
    session.commit()
