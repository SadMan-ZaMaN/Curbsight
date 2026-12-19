"""Record the real app for scenes 4 and 5 of the demo video (silent MP4s, 1920x1080, 30 fps).

The app must be running, with an empty storage folder. Each scene is driven by Playwright, one screenshot per
moving frame, so the result is smooth on any machine. Nothing on the screens is edited: the detections, verdicts,
notice and dashboard are the app's own. Two things are ours: the phone frame with its caption, and the wait while
a photo is checked, which is held on screen for a set time.

    python docs/video/record_app.py inspect|resident|dashboard --photo PHOTO --bg BACKDROP --out FOLDER
"""
import argparse
import io
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter
from playwright.sync_api import sync_playwright

FPS, W, H = 30, 1920, 1080
PHONE = (520, 960)                     # the phone's screen in the video; the page is 390x720
PHONE_AT = (1210, 60)
DOT = """() => { const d = document.createElement('div'); d.id = 'rec-dot';
  d.style.cssText = 'position:fixed;left:-99px;top:-99px;width:SIZEpx;height:SIZEpx;margin:-HALFpx;border-radius:50%;'
    + 'background:rgba(20,20,20,.32);border:3px solid #fff;box-shadow:0 1px 8px rgba(0,0,0,.5);z-index:99999;pointer-events:none';
  document.documentElement.append(d); }"""


def ease(x: float) -> float:
    return x * x * (3 - 2 * x)


class Recorder:
    def __init__(self, page, out: Path, seconds: float, frame, size: int):
        self.page, self.seconds, self.frame, self.n = page, seconds, frame, 0
        self.dot_js = DOT.replace("SIZE", str(size)).replace("HALF", str(size / 2 + 3))
        self.at = (0, 0)
        self.caption, self.caption_start = None, 0
        self.ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                                    "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "15", "-pix_fmt", "yuv420p", str(out)],
                                   stdin=subprocess.PIPE)

    def shot(self) -> Image.Image:
        return Image.open(io.BytesIO(self.page.screenshot())).convert("RGB")

    def put(self, screen: Image.Image) -> None:
        self.ff.stdin.write(self.frame(screen, self.caption, self.n - self.caption_start).tobytes())
        self.n += 1

    def say(self, caption) -> None:
        self.caption, self.caption_start = caption, self.n

    def hold(self, seconds: float) -> None:
        self.until(self.n / FPS + seconds)

    def until(self, second: float) -> None:
        """Hold the screen as it is until this second of the clip."""
        screen = self.shot()
        if self.n / FPS > second + .02:
            print(f"  late: {self.n / FPS:.2f} s, wanted {second} s")
        while self.n < round(second * FPS):
            self.put(screen)

    def scroll(self, y: float, seconds: float) -> None:
        start = self.page.evaluate("scrollY")
        y = max(0, min(y, self.page.evaluate("document.documentElement.scrollHeight - innerHeight")))
        for i in range(1, round(seconds * FPS) + 1):
            self.page.evaluate("y => scrollTo({top: y, behavior: 'instant'})", start + (y - start) * ease(i / (seconds * FPS)))
            self.put(self.shot())

    def scroll_to(self, selector: str, seconds: float, above: int = 70) -> None:
        self.scroll(self.page.locator(selector).first.evaluate("e => e.getBoundingClientRect().top + scrollY") - above, seconds)

    def dot(self, x: float, y: float, scale: float = 1) -> None:
        if not self.page.evaluate("!!document.getElementById('rec-dot')"):
            self.page.evaluate(self.dot_js)
        self.page.evaluate("([x, y, s]) => { const d = document.getElementById('rec-dot').style; d.left = x + 'px'; d.top = y + 'px'; d.transform = `scale(${s})`; }", [x, y, scale])
        self.at = (x, y)

    def move(self, locator, seconds: float = .5, fx: float = .5) -> None:
        b, (x0, y0) = locator.bounding_box(), self.at
        x1, y1 = b["x"] + b["width"] * fx, b["y"] + b["height"] / 2
        for i in range(1, round(seconds * FPS) + 1):
            k = ease(i / (seconds * FPS))
            self.dot(x0 + (x1 - x0) * k, y0 + (y1 - y0) * k)
            self.put(self.shot())

    def press(self) -> None:
        for s in (.85, .7, .7, .85, 1):
            self.dot(*self.at, s)
            self.put(self.shot())

    def hide_dot(self, x: float, y: float) -> None:
        self.dot(-99, -99)
        self.at = (x, y)

    def close(self) -> None:
        self.until(self.seconds)
        self.ff.stdin.close()
        print("ffmpeg", self.ff.wait(), "frames", self.n, "seconds", self.n / FPS)


def phone_frame(bg: Path):
    """A frame: the backdrop, the phone with the app's screen, and the caption sliding up into place."""
    base, (w, h), (x, y) = Image.open(bg).convert("RGB"), PHONE, PHONE_AT
    shadow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shadow).rounded_rectangle((x - 14, y + 6, x + w + 14, y + h + 34), 56, fill=120)
    base.paste("#0c264e", (0, 0), shadow.filter(ImageFilter.GaussianBlur(26)))
    big = Image.new("L", (w * 3, h * 3), 0)
    ImageDraw.Draw(big).rounded_rectangle((0, 0, w * 3 - 1, h * 3 - 1), 40 * 3, fill=255)
    mask = big.resize((w, h), Image.LANCZOS)
    body = Image.new("L", ((w + 28) * 3, (h + 28) * 3), 0)
    ImageDraw.Draw(body).rounded_rectangle((0, 0, (w + 28) * 3 - 1, (h + 28) * 3 - 1), 54 * 3, fill=255)
    base.paste("#1b1d22", (x - 14, y - 14), body.resize((w + 28, h + 28), Image.LANCZOS))

    def frame(screen, caption, age):
        out = base.copy()
        out.paste(screen.resize(PHONE, Image.LANCZOS), PHONE_AT, mask)
        if caption is not None:
            k = min(1, (age + 1) / 9)
            alpha = caption.getchannel("A").point(lambda a: int(a * k))
            out.paste(caption, (0, round(46 * (1 - k) ** 2)), alpha)
        return out
    return frame


def full_frame(screen, caption, age):
    return screen if screen.size == (W, H) else screen.resize((W, H), Image.LANCZOS)


def captions(browser, base_url: str, texts: dict) -> dict:
    page = browser.new_page(viewport={"width": W, "height": H})
    page.goto(base_url + "/")                   # for the app's own font
    made = {}
    for key, (big, small) in texts.items():
        page.evaluate("""([big, small]) => { document.head.querySelectorAll('style,link').forEach(s => { if (!s.textContent.includes('@font-face')) s.remove(); });
          document.documentElement.style.background = 'transparent'; document.body.style.cssText = 'margin:0;background:transparent';
          document.body.innerHTML = `<div style="position:absolute;left:90px;top:96px;width:1040px;font-family:'Public Sans';color:#fffdf7;text-shadow:0 4px 18px rgba(12,38,78,.55)">
            <div style="font-size:92px;font-weight:800;line-height:1.04;letter-spacing:-.02em">${big}</div>
            <div style="font-size:44px;font-weight:600;line-height:1.25;margin-top:22px">${small}</div></div>
            <div style="position:absolute;left:90px;bottom:34px;font:600 22px 'Public Sans';color:#fffdf7;background:rgba(15,44,82,.85);padding:7px 14px">Sample photo: TACO dataset (Proença &amp; Simões), CC BY 4.0</div>`; }""", [big, small])
        page.evaluate("document.fonts.load('800 92px \"Public Sans\"')")
        page.wait_for_timeout(150)
        made[key] = Image.open(io.BytesIO(page.screenshot(omit_background=True))).convert("RGBA")
    page.close()
    return made


Y = '<span style="color:#ffd400">{}</span>'.format


def inspect(r: Recorder, url: str, photo: str, cap: dict) -> None:
    p = r.page
    r.hide_dot(300, 640)
    r.say(cap["photo"])
    r.until(1.6)
    r.move(p.locator("main label[for=photo]"))
    r.press()
    hold = []
    p.route("**/inspect", lambda route: hold.append(route))      # keep the app's own "checking" screen up for a set time
    p.set_input_files("#photo", photo)
    p.wait_for_timeout(500)
    r.hide_dot(300, 640)
    r.hold(1.3)
    hold[0].continue_()
    p.wait_for_selector("text=Confirm inspection")
    p.wait_for_load_state("networkidle")
    p.wait_for_timeout(300)
    r.until(6)                                                    # 0:52
    r.say(cap["rules"])
    r.until(9.2)
    r.scroll_to("text=What the resident will be told", 1.2)
    r.until(13.2)
    r.scroll_to("text=What the camera found", 1.2)
    r.until(17.6)                                                 # 1:04
    r.say(cap["missed"])
    r.hold(.9)
    r.move(p.locator("select[name=item]"))
    r.press()
    p.evaluate("document.querySelector('select[name=item]').value = 'glass'")
    r.hold(.8)
    p.dispatch_event("select[name=item]", "change")
    p.wait_for_selector("text=Added by you")
    p.wait_for_timeout(300)
    r.hide_dot(200, 600)
    r.hold(1)
    r.scroll_to("main h1", 1.1)
    r.until(26)
    r.move(p.locator("text=Confirm inspection"), .6)
    r.press()
    p.click("text=Confirm inspection")
    p.wait_for_selector("a:has-text('Notice')")
    p.wait_for_timeout(300)
    r.hold(.6)
    r.move(p.locator("a:has-text('Notice')").last, .4)
    r.press()
    p.goto(p.locator("a:has-text('Notice')").last.evaluate("a => a.href"))
    p.wait_for_load_state("networkidle")
    r.say(cap["notice"])
    r.hold(1.5)
    r.scroll_to("ol", 1.2, 20)
    r.hold(1.3)
    r.scroll_to(".qr", .9, 420)


def resident(r: Recorder, url: str, photo: str, cap: dict) -> None:
    p = r.page
    r.hide_dot(300, 600)
    r.say(cap["resident"])
    r.hold(1.6)
    link = p.locator("nav a[lang=es]")
    r.move(link, .6)
    r.press()
    p.goto(link.evaluate("a => a.href"))
    p.wait_for_load_state("networkidle")
    r.hide_dot(300, 600)
    r.say(cap["spanish"])
    r.hold(1.7)
    r.scroll_to("ol", 1.2, 30)


def dashboard(r: Recorder, url: str, photo: str, cap: dict) -> None:
    p = r.page
    p.wait_for_timeout(2500)                                      # map tiles
    r.hide_dot(900, 400)
    r.hold(2.8)
    r.scroll_to("#h-map", 1.2, 24)
    slider = p.locator("#week")
    weeks = int(slider.get_attribute("max"))
    p.evaluate("() => { const s = document.querySelector('#week'); s.value = 1; s.dispatchEvent(new Event('input')); }")
    r.move(slider, .4, .012)
    for i in range(round(2.4 * FPS)):
        week = round(1 + (weeks - 1) * (i + 1) / (2.4 * FPS))
        p.evaluate("w => { const s = document.querySelector('#week'); if (+s.value !== w) { s.value = w; s.dispatchEvent(new Event('input')); } }", week)
        b = slider.bounding_box()
        r.dot(b["x"] + 8 + (b["width"] - 16) * (week - 1) / (weeks - 1), b["y"] + b["height"] / 2)
        r.put(r.shot())
    r.until(8)                                                    # 1:48
    r.hide_dot(800, 450)
    r.scroll_to("#h-impact", 1, 24)
    r.until(18)                                                   # 1:58
    r.scroll_to("#h-records", 1.2, 250)
    r.move(p.locator("a[href='/dashboard/records.csv']"), .7)
    r.press()


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("scene", choices=["inspect", "resident", "dashboard"])
    a.add_argument("--url", default="http://127.0.0.1:8765")
    a.add_argument("--photo", default="")
    a.add_argument("--bg", default="")
    a.add_argument("--start", default="/")                        # resident: the notice's own address
    a.add_argument("--out", required=True)
    o = a.parse_args()
    name, seconds, run = {"inspect": ("S4-Inspect", 34, inspect), "resident": ("S4-Resident", 9, resident),
                          "dashboard": ("S5-Dashboard", 23, dashboard)}[o.scene]
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge")
        if o.scene == "dashboard":
            ctx, cap, frame, size = b.new_context(viewport={"width": 1024, "height": 576}, device_scale_factor=1.875), {}, full_frame, 22
        else:
            cap = captions(b, o.url, {
                "photo": ("Open the lid.<br>" + Y("Take one photo."), ""),
                "rules": ("The city's own rules<br>" + Y("decide what's wrong."), "And what to do instead."),
                "missed": ("The camera<br>" + Y("missed the jars."), "The inspector stays in charge, and adds them."),
                "notice": ("The notice<br>" + Y("is ready."), "The photo, each wrong item, the city's fix."),
                "resident": ("The resident<br>" + Y("scans the code."), ""),
                "spanish": ("And reads it<br>" + Y("in their language."), "")})
            ctx = b.new_context(viewport={"width": 390, "height": 720}, device_scale_factor=8 / 3, is_mobile=True, has_touch=True, timezone_id="America/Boise",
                                permissions=["geolocation"], geolocation={"latitude": 43.615, "longitude": -116.2023, "accuracy": 8})
            frame, size = phone_frame(Path(o.bg)), 34
        page = ctx.new_page()
        page.goto(o.url + ("/dashboard" if o.scene == "dashboard" else o.start))
        page.wait_for_load_state("networkidle")
        if o.scene == "inspect":
            page.check("#bin-recycling", force=True)
            page.select_option("#city", "boise")
            page.fill("#route", "R4")
            page.evaluate("document.activeElement.blur()")
        out = Path(o.out) / f"{name}.mp4"
        r = Recorder(page, out, seconds, frame, size)
        run(r, o.url, o.photo, cap)
        r.close()
        b.close()


if __name__ == "__main__":
    main()
