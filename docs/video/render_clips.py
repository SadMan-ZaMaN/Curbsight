"""Render the animated clips in docs/video/clips/ to MP4 (1920x1080, 30 fps).

Each clip is an HTML page with CSS animations and a data-duration (seconds) on <html>.
For every frame the script pauses all animations at that time and takes a screenshot,
so the result is exact and smooth however slow the machine is.

    python docs/video/render_clips.py [clip-name ...] [--out FOLDER]
Needs: pip install playwright imageio-ffmpeg  (uses the installed Microsoft Edge).
"""
import argparse
import io
from pathlib import Path

import imageio_ffmpeg
from PIL import Image
from playwright.sync_api import sync_playwright

CLIPS = Path(__file__).parent / "clips"
FPS = 30


def render(page, html: Path, out: Path) -> None:
    page.goto(html.resolve().as_uri())
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(300)
    seconds = float(page.evaluate("document.documentElement.dataset.duration"))
    writer = imageio_ffmpeg.write_frames(str(out), (1920, 1080), fps=FPS, codec="libx264",
                                         pix_fmt_out="yuv420p", quality=9, macro_block_size=8)
    writer.send(None)
    for frame in range(round(seconds * FPS)):
        ms = frame * 1000 / FPS
        page.evaluate("ms => document.getAnimations().forEach(a => { a.pause(); a.currentTime = ms; })", ms)
        png = page.screenshot(type="png")
        writer.send(Image.open(io.BytesIO(png)).convert("RGB").tobytes())
    writer.close()
    print(f"{out.name}: {seconds:g} s, {round(seconds * FPS)} frames")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*", help="clip file names without .html (default: all)")
    ap.add_argument("--out", default=str(Path.home() / "Videos" / "curbsight-clips"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    pages = [p for p in sorted(CLIPS.glob("*.html")) if not args.names or p.stem in args.names]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        for html in pages:
            render(page, html, out / f"{html.stem}.mp4")
        browser.close()


if __name__ == "__main__":
    main()
