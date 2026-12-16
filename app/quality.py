"""Is this photo good enough to judge? Two numbers, measured on the photo before the model sees it.

    sharpness   how much the brightness changes from one pixel to the next (variance of the Laplacian).
                A blurred photo has soft edges, so the changes are small.
    brightness  the average grey level, 0 (black) to 255 (white).

Both are measured on a copy shrunk to CHECK_SIDE pixels on its long side, near what the model sees
(640), so a 12 MP photo and a 1 MP photo of the same scene get about the same numbers.
"""
import numpy as np
from PIL import Image

CHECK_SIDE = 640


def measure(img: Image.Image) -> tuple[float, float]:
    """(sharpness, brightness) of a photo. See the module docstring."""
    w, h = img.size
    shrink = min(1.0, CHECK_SIDE / max(w, h))            # only ever shrinks
    # resize() makes only the small copy. img.copy().thumbnail() gives the same pixels (checked on 25
    # photos), but first copies the full photo: 36 MB more for 12 MP, on a 512 MB server (M29).
    small = img.resize((round(w * shrink), round(h * shrink)), Image.Resampling.BICUBIC, reducing_gap=2.0)
    grey = np.asarray(small.convert("L"), dtype=np.float32)
    # The Laplacian at each inner pixel: its 4 neighbours minus 4 times itself. Zero on a flat or evenly
    # sloping area, large across a sharp edge. Same kernel as OpenCV's cv2.Laplacian (ksize=1).
    laplacian = (grey[:-2, 1:-1] + grey[2:, 1:-1] + grey[1:-1, :-2] + grey[1:-1, 2:]
                 - 4 * grey[1:-1, 1:-1])
    return round(float(laplacian.var()), 1), round(float(grey.mean()), 1)


# Thresholds, measured on 2026-12-16 (learn/scripts/photo_quality_check.py, 45 photos blurred and darkened
# step by step; false alarms counted on 4,087 ordinary photos):
#   sharpness 96 (a blur of radius 1 at 640 px): the model kept 36% of its finds. Below 100 warns on 0 of our
#     5 phone photos, 0.6% of TACO, 2.4% of Bower, 7.3% of Remondis' bin-camera frames. 300 would warn on 22-24%.
#   brightness 30 (photo x 0.25): 61% kept; 17: 39% kept, and 22 new finds that weren't there. Below 35 warns
#     on at most 0.4% of any set.
BLURRY_BELOW = 100.0
DARK_BELOW = 35.0


def warnings(sharpness: float, brightness: float) -> list[str]:
    """Which warning the inspector should see: "dark", "blurry", or none.

    A dark photo has little contrast, so its sharpness reads low too (darkened x 0.15: median 78). The
    Laplacian can't tell dark from blurred, so a dark photo gets only "dark": one cause, one warning.
    """
    if brightness < DARK_BELOW:
        return ["dark"]
    if sharpness < BLURRY_BELOW:
        return ["blurry"]
    return []
