"""The web app: wires the inspector's screen (app/pages.py) and the JSON API (app/api.py) together.

Run it (from the project root):
    uvicorn app.main:create_app --factory --reload
then open http://127.0.0.1:8000 for the inspector's screen, or http://127.0.0.1:8000/docs for the API.

Where data goes: storage/curbsight.db (SQLite) and storage/photos/<id>.jpg, or the folder
named by the CURBSIGHT_STORAGE environment variable.

CURBSIGHT_PUBLIC_DEMO=1 (set in the Dockerfile) is for a public link: the server keeps no locations,
and the screen warns that anyone with the link can see the photos (decision D32).
"""
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.api import register_api
from app.dashboard import register_dashboard
from app.models import make_engine
from app.pages import register_pages
from app.pipeline import ROOT, Detector, get_cities
from app.rules import CityRules
from app.store import Context, InspectionError

APP_DIR = Path(__file__).resolve().parent
STORAGE = Path(os.environ.get("CURBSIGHT_STORAGE", ROOT / "storage"))
MAX_UPLOAD_BYTES = 20 * 1024 * 1024     # refuse uploads above 20 MB
PUBLIC_DEMO = os.environ.get("CURBSIGHT_PUBLIC_DEMO") == "1"


def create_app(storage: Path = STORAGE, detector: Detector | None = None,
               cities: dict[str, CityRules] | None = None,
               max_upload_bytes: int = MAX_UPLOAD_BYTES, public_demo: bool = PUBLIC_DEMO) -> FastAPI:
    """Build the app. Tests pass a temporary folder, a fake detector and their own rules."""
    app = FastAPI(title="CurbSight", version="0.2",
                  description="Bin photo -> contaminants -> verdicts under each city's own rules.")
    photos = storage / "photos"
    photos.mkdir(parents=True, exist_ok=True)
    ctx = Context(engine=make_engine(storage / "curbsight.db"), photos=photos,
                  cities=get_cities() if cities is None else cities,
                  detector=detector, max_upload_bytes=max_upload_bytes, public_demo=public_demo)
    templates = Jinja2Templates(directory=APP_DIR / "templates")

    register_api(app, ctx)
    show_refusal_on_page = register_pages(app, ctx, templates)
    register_dashboard(app, ctx, templates)
    app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")

    @app.exception_handler(InspectionError)
    def refused(request: Request, exc: InspectionError) -> Response:
        """A refused request: JSON for the API, a message on the inspector's screen for the pages."""
        if request.url.path.startswith("/api/"):
            return JSONResponse({"detail": exc.message}, status_code=exc.status)
        return show_refusal_on_page(request, exc)

    return app
