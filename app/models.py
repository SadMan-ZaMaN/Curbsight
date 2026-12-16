"""Database tables: what CurbSight remembers about each inspection.

The database stores facts: which item, where in the photo, how sure the model was, and
who added it. The resident-facing text ("Glass is not accepted in ...") is not stored:
it comes from the city's rules file when an inspection is read, in the language asked for.
Once the inspector confirms, each verdict is frozen (FrozenVerdict), so a sent notice never changes.

SQLite keeps everything in one file. SQLModel makes each class both a database table and
a Pydantic model.
"""
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy import Engine
from sqlmodel import Field, Relationship, SQLModel, create_engine


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Inspection(SQLModel, table=True):
    """One photo of one bin, taken by an inspector."""
    id: int | None = Field(default=None, primary_key=True)    # None until the database hands one out
    # SQLModel stores a `datetime` field as UTC and gives it back with its time zone (its UTCDateTime
    # type), so the JSON says "...Z" and a browser won't mistake it for local time.
    created_at: datetime = Field(default_factory=utc_now, index=True)
    city: str = Field(index=True)          # a rules file id, e.g. "boise"
    bin_type: str                          # "recycling", "organics" or "trash"
    route: str | None = Field(default=None, index=True)
    latitude: float | None = None
    longitude: float | None = None
    image_width: int                       # size of the upright photo the boxes refer to
    image_height: int
    model: str                             # which detector produced the boxes
    seconds: float                         # time spent in the detector
    status: str = "needs_review"           # "confirmed" once the inspector has checked every box
    confirmed_at: datetime | None = None
    contaminated: bool                     # at least one kept item doesn't belong in this bin
    hazard: bool                           # a battery, vape or other fire risk was seen

    # Always in id order: the numbers on the photo and in the inspector's list must agree.
    detections: list["Detection"] = Relationship(back_populates="inspection",
                                                 sa_relationship_kwargs={"order_by": "Detection.id"})
    # Optional["..."], not "PhotoCheck | None": SQLModel can't look up a class named inside a "|" string.
    photo_check: Optional["PhotoCheck"] = Relationship(sa_relationship_kwargs={"uselist": False})


class Detection(SQLModel, table=True):
    """One item in the bin: a box the model drew, or an item the inspector added by hand (no box)."""
    id: int | None = Field(default=None, primary_key=True)
    inspection_id: int = Field(foreign_key="inspection.id", index=True)
    item: str                              # one of app.classes.CLASSES
    confidence: float | None = None        # None for items the inspector adds by hand
    x1: float | None = None                # box corners, in pixels of the upright photo;
    y1: float | None = None                # None for an item the inspector added (it has no box)
    x2: float | None = None
    y2: float | None = None
    source: str = "ai"                     # "ai" or "inspector"
    kept: bool = True                      # False once the inspector removes a wrong box

    inspection: Inspection | None = Relationship(back_populates="detections")
    frozen: list["FrozenVerdict"] = Relationship()    # empty until the inspection is confirmed


class FrozenVerdict(SQLModel, table=True):
    """One item's verdict in one language, saved when the inspector confirms (decision D30).

    Until then, verdicts are worked out from the city's rules file on every read (D19), so a fixed rules
    file shows at once. A confirmed inspection is a notice someone was given: it must keep saying what it
    said, even if the rules file changes later. A new table, not new columns, because create_all() makes
    missing tables but never changes existing ones.
    """
    detection_id: int = Field(foreign_key="detection.id", primary_key=True)
    lang: str = Field(primary_key=True)    # every language the city's rules file has
    verdict: str                           # app.rules.Verdict as JSON, exactly as judged at confirmation


class ResidentLink(SQLModel, table=True):
    """The resident's own link to a confirmed notice: /r/<token> (step 3.5, decision D33).

    The token is 32 random bytes (secrets.token_urlsafe), so nobody can reach a neighbour's notice by
    changing a number in the link. Made at confirmation, when the notice stops changing. Its own table,
    like FrozenVerdict, because create_all() never adds a column to an existing table.
    """
    token: str = Field(primary_key=True)
    inspection_id: int = Field(foreign_key="inspection.id", unique=True)


class PhotoCheck(SQLModel, table=True):
    """How sharp and how bright the uploaded photo was (app/quality.py, step 4.4).

    The measurements are stored; whether they deserve a warning is decided when the inspection is read,
    from the thresholds in app/quality.py. Its own table, like FrozenVerdict, because create_all() never
    adds a column to an existing table, and inspections from before step 4.4 simply have no row.
    """
    inspection_id: int = Field(foreign_key="inspection.id", primary_key=True)
    sharpness: float                       # variance of the Laplacian on the 640-px grey copy
    brightness: float                      # average grey level, 0..255


def make_engine(db_path: Path) -> Engine:
    """Open (or create) the SQLite file and make sure the tables exist."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    # FastAPI runs plain `def` routes in worker threads. For a SQLite *file*, SQLAlchemy 2 already
    # allows that (check_same_thread=False is its default), so older guides' connect_args aren't needed.
    engine = create_engine(f"sqlite:///{db_path.as_posix()}")
    SQLModel.metadata.create_all(engine)
    return engine
