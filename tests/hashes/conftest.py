"""pytest configuration for the image-hash test package.

The test database name is set once for the whole session by
``tests/conftest.py`` (one database per checkout, H-130). A session-scoped
override here only took effect when a test of this package happened to be the
first DB test collected, so the name depended on the selection of tests.
"""

from __future__ import annotations

import io

import numpy as np
import pytest
from PIL import Image, ImageDraw


def synthetic_image(seed: int, size: int = 400) -> Image.Image:
    """Deterministic 'product-like' picture: gradient background + shapes.

    Different seeds give visually unrelated images; the same seed always gives
    the same pixels.
    """
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:size, 0:size]
    angle = rng.uniform(0, np.pi)
    base = (np.cos(angle) * x + np.sin(angle) * y) / (size * 1.5)
    rgb = np.stack(
        [
            (base * rng.uniform(80, 255)) % 255,
            (base * rng.uniform(80, 255) + rng.uniform(0, 80)) % 255,
            (base * rng.uniform(80, 255) + rng.uniform(0, 80)) % 255,
        ],
        axis=-1,
    ).astype(np.uint8)
    img = Image.fromarray(rgb, "RGB")
    draw = ImageDraw.Draw(img)
    for _ in range(8):
        x0, y0 = rng.integers(0, max(1, size - size // 6), size=2)
        w, h = rng.integers(max(2, size // 10), max(3, size // 2), size=2)
        color = tuple(int(c) for c in rng.integers(0, 256, size=3))
        if rng.random() < 0.5:
            draw.ellipse([x0, y0, x0 + w, y0 + h], fill=color)
        else:
            draw.rectangle([x0, y0, x0 + w, y0 + h], fill=color)
    return img


def encode(img: Image.Image, fmt: str = "PNG", **kwargs) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=fmt, **kwargs)
    return buf.getvalue()


@pytest.fixture
def make_image():
    return synthetic_image


@pytest.fixture
def to_bytes():
    return encode
