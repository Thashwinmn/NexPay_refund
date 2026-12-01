import io
import numpy as np
from PIL import Image, ImageChops

EDITOR_HINTS = ("photoshop", "gimp", "canva", "paint", "snapseed", "pixlr")

def ela_mean(image_bytes: bytes, quality: int = 90) -> float:
    """Resave as JPEG and measure the average difference. Higher = more recompression noise."""
    im = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality)
    buf.seek(0)
    diff = ImageChops.difference(im, Image.open(buf).convert("RGB"))
    return float(np.asarray(diff, dtype=float).mean())

def editor_software(image_bytes: bytes) -> str | None:
    """Return the Software tag if it names an image editor."""
    im = Image.open(io.BytesIO(image_bytes))
    software = str(im.getexif().get(305, "")) + " " + str(im.info.get("Software", ""))
    return software.strip() if any(h in software.lower() for h in EDITOR_HINTS) else None

def average_hash(image_bytes: bytes) -> str:
    """Tiny fingerprint of the picture. Store these to catch the same screenshot submitted twice."""
    g = Image.open(io.BytesIO(image_bytes)).convert("L").resize((8, 8))
    a = np.asarray(g, dtype=float)
    return "".join("1" if v > a.mean() else "0" for v in a.flatten())

def hamming(h1: str, h2: str) -> int:
    return sum(x != y for x, y in zip(h1, h2))

def risk_flags(image_bytes: bytes, is_jpeg: bool) -> list[str]:
    flags = []
    if editor_software(image_bytes):
        flags.append("Image was saved by an editing app")
    if is_jpeg and ela_mean(image_bytes) > 6.0:   # threshold: tune on your own test set
        flags.append("Possible edited area (compression check)")
    return flags