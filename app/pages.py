"""The inspector's screen: HTML rendered on the server (Jinja2) and updated in place by HTMX.

    GET  /                                          the screen, ready for a photo
    POST /inspect                                   photo + city + cart -> saved -> the result
    GET  /inspections/{id}                          the screen showing one inspection (reload, back button)
    POST /inspections/{id}/detections/{d}/toggle    remove a wrong box, or put it back
    POST /inspections/{id}/items                    add an item the model missed
    POST /inspections/{id}/confirm                  the inspector has checked everything: lock it
    GET  /inspections/{id}/notice?lang=es           the resident's notice, to print (confirmed inspections only)
    GET  /r/{token}?lang=es                         the same notice for the resident, from the QR code (D33)
    GET  /r/{token}/photo                           its photo, reached through the token, not the inspection's number

Every POST answers with the fragment _work.html, which HTMX swaps into <main id="work">.
The logic lives in app/store.py, shared with the JSON API.
"""
from collections.abc import Callable
from typing import Annotated
from urllib.parse import urlparse

from fastapi import Depends, FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
import segno
from sqlmodel import Session

from app import store
from app.classes import BIN_TYPES, CLASSES
from app.models import Inspection
from app.store import Context, InspectionError

BIN_LABELS = {"recycling": "Recycling", "organics": "Compost", "trash": "Trash"}   # short labels for the switch
LANG = "en"     # the inspector's screen is in English; residents' notices come in their own language (step 3.5)

# The notice's own sentences, in every language a city's rules file may use. Item names and fixes come
# from the frozen verdicts (D30). A test fails if a city has a language that isn't here.
# The Spanish and Chinese were written by Claude, not checked by a native speaker (see the rules files).
NOTICE_TEXT = {
    "en": {
        "language": "English", "html_lang": "en", "locale": "en-US",
        "take_one": "Please take this out of the cart", "take_many": "Please take these out of the cart",
        "thanks": "Thank you: everything in this cart belongs here",
        "checked": "An inspector checked this cart on {date}.", "notice_no": "Notice No. {n}",
        "hazard": "hazard", "photo_alt": "Photo of the cart's contents", "route": "Route",
        "by_person": "Checked by a person, with a camera's help.",
        "rules": "Rules: {city}, from {source}, as of {date}.",
        "back": "Back", "print": "Print notice", "scan": "Scan to see this notice on your phone",
        "months": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        "date": "{month} {day}, {year}",
    },
    "es": {
        "language": "Español", "html_lang": "es", "locale": "es-US",
        "take_one": "Por favor, saque este artículo del contenedor",
        "take_many": "Por favor, saque estos artículos del contenedor",
        "thanks": "Gracias: todo lo que hay en este contenedor va aquí",
        "checked": "Un inspector revisó este contenedor el {date}.", "notice_no": "Aviso n.º {n}",
        "hazard": "peligro", "photo_alt": "Foto del contenido del contenedor", "route": "Ruta",
        "by_person": "Revisado por una persona, con ayuda de una cámara.",
        "rules": "Reglas: {city}, de {source}, vigentes al {date}.",
        "back": "Volver", "print": "Imprimir aviso", "scan": "Escanee para ver este aviso en su teléfono",
        "months": ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic"],
        "date": "{day} {month} {year}",
    },
    "zh": {
        "language": "中文", "html_lang": "zh-Hant", "locale": "zh-TW",
        "take_one": "請將此物品從收集桶中取出", "take_many": "請將這些物品從收集桶中取出",
        "thanks": "謝謝：此收集桶內的物品全部分類正確",
        "checked": "檢查員於 {date} 檢查了此收集桶。", "notice_no": "通知編號 {n}",
        "hazard": "危險", "photo_alt": "收集桶內物品的照片", "route": "路線",
        "by_person": "由人工檢查，並以相機輔助。",
        "rules": "規則：{city}，來源 {source}，截至 {date}。",
        "back": "返回", "print": "列印通知", "scan": "掃描即可在手機上查看此通知",
        "months": [f"{m}月" for m in range(1, 13)],
        "date": "{year}年{month}{day}日",
    },
}


def notice_date(when, lang: str) -> str:
    """A date as the notice's language writes it: 'Dec 15, 2026', '15 dic 2026', '2026年12月15日'."""
    text = NOTICE_TEXT[lang]
    return text["date"].format(month=text["months"][when.month - 1], day=when.day, year=when.year)


def qr_svg(link: str) -> str:
    """The link as a QR code, inline SVG: error correction M (the usual level) and the 4-module white
    margin readers need (Denso Wave's printing guide). Sized by CSS, so it prints sharp at any size."""
    return segno.make(link, error="m").svg_inline(scale=4, border=4, omitsize=True, light="white")


CROP_MARGIN = 1.4      # a thumbnail shows the box plus 20 % on each side, so the item has some context


def pct(value: float, total: int) -> str:
    """One box edge as a percentage of the photo, for CSS: pct(253.7, 640) -> '39.64'."""
    return f"{100 * value / total:.2f}"


def crop(box: list[float], width: int, height: int) -> str:
    """CSS that turns the whole photo, as a background, into a square close-up of one box.

    Boxes are often tiny on a phone (a bottle can be 9 x 28 px), so each row of the list shows its item
    up close. No image is cut on the server: the background is scaled up and shifted. Percentages make it
    work on the stored copy too, which is smaller than the photo the boxes were measured on.
    """
    x1, y1, x2, y2 = box
    side = min(max(x2 - x1, y2 - y1) * CROP_MARGIN, width, height)    # the square we want to show, in pixels
    left = min(max((x1 + x2) / 2 - side / 2, 0), width - side)          # centred on the box, kept inside
    top = min(max((y1 + y2) / 2 - side / 2, 0), height - side)
    # background-position p % puts the image's p % point on the element's p % point, so
    # p = left / (photo width - square width). When the square is the full width, any p works: use 0.
    pos_x = 0 if width == side else 100 * left / (width - side)
    pos_y = 0 if height == side else 100 * top / (height - side)
    return (f"background-size:{100 * width / side:.2f}% {100 * height / side:.2f}%; "
            f"background-position:{pos_x:.2f}% {pos_y:.2f}%")


# Box numbers on the photo. Two boxes on one bottle hid each other's number (M18), and so did three (M19).
PHONE_WIDTH = 390          # px: how wide the photo is on a typical phone, where the screen is full width
TAG = 24                   # px: a number tag's height, and its width for numbers up to 9 (1.5rem in base.html)
STEP = 25.6                # px: one shift moves a tag this far sideways (1.6rem), the width of a 2-digit tag
SLACK = 0.5                # px: tags may touch. Without this, (x + 25.6) - x = 25.599999... counts as overlapping.


def overlaps(a: tuple[float, float], b: tuple[float, float]) -> bool:
    """Do two tags, given by their top-left corners, cover each other?"""
    return abs(a[0] - b[0]) < STEP - SLACK and abs(a[1] - b[1]) < TAG - SLACK


def tag_spots(detections: list, width: int, height: int) -> dict[int, tuple[str, int]]:
    """Where each box's number goes: {detection id: (side, shift)}.

    side is "above", "below" or "inside" (the box's top corner); shift moves the tag sideways by
    whole steps, right first, then left (0, 1, -1, 2, -2, ...). Tags are placed in list order, each in
    the first spot that is on the photo and clear of the tags already placed (a greedy choice). Sizes
    assume a phone-width photo: on a wider screen the tags are smaller next to the photo, so the gaps
    between them only grow.
    """
    scale = PHONE_WIDTH / width                      # photo pixels -> screen pixels on the phone
    photo_height = height * scale
    shifts = [0]
    for k in range(1, len(detections)):
        shifts += [k, -k]
    options = [(side, shift) for shift in shifts for side in ("above", "below")]
    options += [("inside", shift) for shift in shifts]       # last resort: it covers part of the item
    taken: list[tuple[float, float]] = []            # top-left corners of the tags placed so far
    spots = {}
    for d in detections:
        if d.box is None:                            # added by the inspector: no box, no tag
            continue
        x1, y1, x2, y2 = (v * scale for v in d.box)
        tops = {"above": y1 - TAG, "below": y2, "inside": y1}
        chosen = options[0]                          # if nothing is free, fall back to the usual spot
        for side, shift in options:
            x, y = x1 + shift * STEP, tops[side]
            on_photo = 0 <= x and x + TAG <= PHONE_WIDTH and 0 <= y and y + TAG <= photo_height
            clear = not any(overlaps((x, y), other) for other in taken)
            if on_photo and clear:
                chosen = (side, shift)
                break
        side, shift = chosen
        taken.append((x1 + shift * STEP, tops[side]))
        spots[d.id] = chosen
    return spots


def register_pages(app: FastAPI, ctx: Context,
                   templates: Jinja2Templates) -> Callable[[Request, InspectionError], HTMLResponse]:
    """Add the inspector's screens to `app`. Returns the function that shows a refused request on screen."""
    templates.env.globals["pct"] = pct
    templates.env.globals["crop"] = crop
    templates.env.globals["tag_spots"] = tag_spots

    def screen(insp: Inspection | None = None, error: str | None = None, resend: bool = False) -> dict:
        """Everything the templates need, for the empty screen, a result, or an error."""
        data = {
            "cities": [(city_id, rules.jurisdiction.name) for city_id, rules in ctx.cities.items()],
            "bin_types": [(b, BIN_LABELS[b]) for b in BIN_TYPES],
            "insp": insp, "out": None, "error": error, "public_demo": ctx.public_demo,
            "resend": resend,     # offer "Send again": the photo was fine, the server failed (503)
        }
        if insp is not None:
            rules = ctx.rules_for(insp.city)
            data["out"] = store.to_out(insp, rules, LANG)
            data["bin_name"] = rules.bins[insp.bin_type][LANG]
            data["city_name"] = rules.jurisdiction.name
            data["item_choices"] = [(c, rules.items[c].name[LANG]) for c in CLASSES]
        return data

    def work(request: Request, insp: Inspection, status_code: int = 200) -> HTMLResponse:
        """The result fragment that HTMX swaps into the page."""
        return templates.TemplateResponse(request, "_work.html", screen(insp), status_code=status_code)

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(request, "inspect.html", screen())

    @app.post("/inspect", response_class=HTMLResponse)
    def inspect(
        request: Request,
        photo: Annotated[UploadFile, File()],
        city: Annotated[str, Form()],
        bin_type: Annotated[str, Form()],
        route: Annotated[str | None, Form()] = None,
        latitude: Annotated[float | None, Form(ge=-90, le=90)] = None,
        longitude: Annotated[float | None, Form(ge=-180, le=180)] = None,
        session: Session = Depends(ctx.session),
    ) -> HTMLResponse:
        insp = store.create_inspection(ctx, session, photo.file, city, bin_type, route, latitude, longitude)
        response = work(request, insp, status_code=201)
        response.headers["HX-Push-Url"] = f"/inspections/{insp.id}"   # the address bar follows, so reload works
        return response

    @app.get("/inspections/{inspection_id}", response_class=HTMLResponse)
    def show(request: Request, inspection_id: int, session: Session = Depends(ctx.session)) -> HTMLResponse:
        insp = store.get_inspection(session, inspection_id)
        return templates.TemplateResponse(request, "inspect.html", screen(insp))

    @app.post("/inspections/{inspection_id}/detections/{detection_id}/toggle", response_class=HTMLResponse)
    def toggle(request: Request, inspection_id: int, detection_id: int,
               session: Session = Depends(ctx.session)) -> HTMLResponse:
        insp = store.get_inspection(session, inspection_id)
        store.toggle_detection(ctx, session, insp, detection_id)
        return work(request, insp)

    @app.post("/inspections/{inspection_id}/items", response_class=HTMLResponse)
    def add(request: Request, inspection_id: int, item: Annotated[str, Form()],
            session: Session = Depends(ctx.session)) -> HTMLResponse:
        insp = store.get_inspection(session, inspection_id)
        store.add_item(ctx, session, insp, item)
        return work(request, insp)

    @app.post("/inspections/{inspection_id}/confirm", response_class=HTMLResponse)
    def confirm(request: Request, inspection_id: int, session: Session = Depends(ctx.session)) -> HTMLResponse:
        insp = store.get_inspection(session, inspection_id)
        store.confirm(ctx, session, insp)
        return work(request, insp)

    @app.get("/inspections/{inspection_id}/notice", response_class=HTMLResponse)
    def notice(request: Request, inspection_id: int, session: Session = Depends(ctx.session)) -> HTMLResponse:
        """The resident's notice: the wrong items the inspector kept, numbered on the photo and explained.

        Only for confirmed inspections, whose verdicts are frozen (D30): a notice must say what was
        confirmed, and must not change afterwards.
        """
        insp = store.get_inspection(session, inspection_id)
        if insp.status != "confirmed":
            raise InspectionError(409, f"inspection {insp.id} isn't confirmed yet: check its items and confirm it first")
        return notice_page(request, session, insp, request.query_params.get("lang"), resident=False)

    @app.get("/r/{token}", response_class=HTMLResponse, name="resident_notice")
    def resident_notice(request: Request, token: str, session: Session = Depends(ctx.session)) -> HTMLResponse:
        """The resident's page, opened from the notice's QR code: the same notice, without the inspector's
        buttons, in the language the resident picks."""
        insp = store.inspection_by_token(session, token)
        return notice_page(request, session, insp, request.query_params.get("lang"), resident=True)

    @app.get("/r/{token}/photo")
    def resident_photo(token: str, session: Session = Depends(ctx.session)) -> FileResponse:
        insp = store.inspection_by_token(session, token)
        path = ctx.photos / f"{insp.id}.jpg"
        if not path.exists():
            raise InspectionError(404, "no photo for this notice")
        return FileResponse(path, media_type="image/jpeg")

    def notice_page(request: Request, session: Session, insp: Inspection, lang: str | None,
                    resident: bool) -> HTMLResponse:
        """The notice in `lang` (one of the city's languages; its first if not). For the inspector, with a
        QR code to the resident's page; for the resident (opened from that code), without inspector links."""
        rules = ctx.rules_for(insp.city)
        if lang not in rules.languages:
            lang = rules.languages[0]
        token = store.resident_token(session, insp)
        data = screen(insp)
        out = store.to_out(insp, rules, lang)
        data["out"], data["lang"], data["t"] = out, lang, NOTICE_TEXT[lang]
        data["bin_name"] = rules.bins[insp.bin_type][lang]
        data["languages"] = [(code, NOTICE_TEXT[code]["language"]) for code in rules.languages]
        data["resident"] = resident
        data["photo_url"] = f"/r/{token}/photo" if resident else out.photo_url
        data["here"] = f"/r/{token}" if resident else f"/inspections/{insp.id}/notice"
        link = str(request.url_for("resident_notice", token=token))
        if lang != rules.languages[0]:
            link += f"?lang={lang}"
        data["qr"] = None if resident else qr_svg(link)
        number = {p.item: n for n, p in enumerate(out.problems, start=1)}   # list row of each wrong item
        # On the photo: kept boxes of wrong items only. Removed boxes and items fine in this cart aren't
        # the resident's concern; each box carries its item's row number, so two jars are both "1".
        data["marked"] = [d for d in out.detections if d.kept and d.box and d.item in number]
        data["number"] = number
        data["source"] = urlparse(rules.jurisdiction.source_url).hostname
        data["checked_on"] = notice_date(out.confirmed_at, lang)
        data["rules_date"] = notice_date(rules.jurisdiction.retrieved, lang)
        response = templates.TemplateResponse(request, "notice.html", data)
        if resident:
            response.headers["Referrer-Policy"] = "no-referrer"     # the token never leaves in a Referer header
            response.headers["X-Robots-Tag"] = "noindex"            # and search engines don't list the page
        return response

    def refused(request: Request, exc: InspectionError) -> HTMLResponse:
        """Show the message where the result would have been (a fragment for HTMX, the whole screen otherwise)."""
        name = "_work.html" if request.headers.get("HX-Request") else "inspect.html"
        data = screen(error=exc.message, resend=exc.status >= 500)
        return templates.TemplateResponse(request, name, data, status_code=exc.status)

    return refused
