"""pytest configuration for the image-hash test package.

DB tests in this package use their own test database name
(``test_mse_hashes``) so they never collide with other feature branches that
run ``pytest`` against the same PostgreSQL server concurrently (pytest-django
drops and recreates the test DB on every session).
"""

from __future__ import annotations

import io

import numpy as np
import pytest
from PIL import Image, ImageDraw


@pytest.fixture(scope="session")
def django_db_modify_db_settings():
    from django.conf import settings

    settings.DATABASES["default"].setdefault("TEST", {})["NAME"] = "test_mse_hashes"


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
