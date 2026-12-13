"""Database tables: what CurbSight remembers about each inspection.

The database stores facts: which item, where in the photo, how sure the model was, and
who added it. The resident-facing text ("Glass is not accepted in ...") is not stored:
it comes from the city's rules file when an inspection is read, in the language asked for.

SQLite keeps everything in one file. SQLModel makes each class both a database table and
a Pydantic model.
"""
from datetime import datetime, timezone
from pathlib import Path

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


def make_engine(db_path: Path) -> Engine:
    """Open (or create) the SQLite file and make sure the tables exist."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    # FastAPI runs plain `def` routes in worker threads. For a SQLite *file*, SQLAlchemy 2 already
    # allows that (check_same_thread=False is its default), so older guides' connect_args aren't needed.
    engine = create_engine(f"sqlite:///{db_path.as_posix()}")
    SQLModel.metadata.create_all(engine)
    return engine
