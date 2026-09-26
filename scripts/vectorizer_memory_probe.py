"""Prueba de memoria del vectorizador (H-218): N ciclos de descarga → vectorización → escritura sin GPU ni BD.

Repite el ciclo del daemon (``workers/vectorizer.py``) contra un servidor HTTPS local en **otro proceso** que
sirve JPEG sintéticos (y 404, miniaturas, bytes corruptos y respuestas lentas que agotan el timeout), con un
generador falso (``--generator fake``: redimensiona a 384 px y devuelve vectores aleatorios) o un SigLIP diminuto
en CPU con el procesador real (``--generator tiny``; necesita ``torch`` y ``transformers``, p. ej. el venv de
DropTools) y un escritor falso. Mide la memoria privada del proceso tras cada ciclo y, cada ``--census`` ciclos,
cuántos objetos ``PIL.Image``, transportes SSL y sesiones siguen vivos.

    # código de una rama o checkout (--repo), limpieza por ciclo activada o no
    C:/Users/guerr/Documents/DropTools/venv/Scripts/python.exe scripts/vectorizer_memory_probe.py \
        --repo C:/Users/guerr/Documents/market-saturation-engine --cycles 200 --json-out antes.json
    C:/Users/guerr/Documents/DropTools/venv/Scripts/python.exe scripts/vectorizer_memory_probe.py \
        --cycles 200 --json-out despues.json

No usa la GPU (``torch.cuda.empty_cache`` no hace nada si CUDA no se inicializó) ni la BD.
"""

from __future__ import annotations

import argparse
import asyncio
import gc
import io
import json
import os
import random
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]


# ----------------------------------------------------------------------------- servidor (otro proceso)
def _make_cert(d: Path) -> tuple[Path, Path]:
    import datetime as dt

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    import ipaddress

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "127.0.0.1")])
    now = dt.datetime.now(dt.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - dt.timedelta(days=1))
            .not_valid_after(now + dt.timedelta(days=2))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
                           critical=False)
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
            .sign(key, hashes.SHA256()))
    cp, kp = d / "cert.pem", d / "key.pem"
    cp.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    kp.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                     serialization.NoEncryption()))
    return cp, kp


def serve(port: int, cert: str | None, key: str | None, slow_s: float) -> None:
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    import numpy as np
    from PIL import Image

    rng = np.random.default_rng(1)
    pool = []
    for i in range(24):  # fotos 800–1600 px, ~0.2–0.8 MB en JPEG q85
        w, h = int(rng.integers(800, 1600)), int(rng.integers(800, 1600))
        x = np.linspace(0, 255, w, dtype=np.float32)[None, :, None]
        y = np.linspace(0, 255, h, dtype=np.float32)[:, None, None]
        arr = (x * (i % 3 == 0) + y * (i % 3 == 1) + rng.normal(0, 40, size=(h, w, 3))).clip(0, 255)
        buf = io.BytesIO()
        Image.fromarray(arr.astype(np.uint8)).save(buf, "JPEG", quality=85)
        pool.append(buf.getvalue())
    small = io.BytesIO()
    Image.new("RGB", (120, 120), (200, 10, 10)).save(small, "JPEG")
    small_b = small.getvalue()

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def do_GET(self):
            kind, _, rest = self.path.strip("/").partition("/")
            n = int("".join(c for c in rest if c.isdigit()) or 0)
            if kind == "ok":
                body, status = pool[n % len(pool)], 200
            elif kind == "small":
                body, status = small_b, 200
            elif kind == "bad":
                body, status = b"\xff\xd8 not really a jpeg" * 50, 200
            elif kind == "slow":
                time.sleep(slow_s)
                body, status = pool[n % len(pool)], 200
            else:
                body, status = b"not found", 404
            try:
                self.send_response(status)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (ConnectionError, ssl.SSLError, OSError):
                pass

    httpd = ThreadingHTTPServer(("127.0.0.1", port), H)
    httpd.daemon_threads = True
    if cert:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert, key)
        httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
    print("READY", flush=True)
    httpd.serve_forever()


# ----------------------------------------------------------------------------- cliente
class FakeGenerator:
    """Toca los píxeles como el procesador (384 x 384 float32) y devuelve vectores unitarios aleatorios."""

    def __init__(self):
        import numpy as np

        self.np = np
        self.rng = np.random.default_rng(0)
        self.images_processed = 0

    def encode_batch(self, images):
        np = self.np
        images = list(images)
        pix = np.stack([np.asarray(im.resize((384, 384)), dtype=np.float32) / 255.0 for im in images])
        v = self.rng.standard_normal((len(images), 1152)).astype(np.float32) + pix.mean() * 0
        self.images_processed += len(images)
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    def stats(self):
        return {"images_processed": self.images_processed}


def tiny_generator():
    import torch
    from transformers import AutoProcessor, SiglipConfig, SiglipModel

    from saturation_engine.workers.vectorizer_components.embedding_generator import EmbeddingGenerator
    from saturation_engine.workers.vectorizer_components.model_loader import MODEL_NAME, LoadedModel

    cfg = SiglipConfig(
        vision_config=dict(hidden_size=64, intermediate_size=128, num_hidden_layers=2, num_attention_heads=2,
                           image_size=384, patch_size=14),
        text_config=dict(hidden_size=64, intermediate_size=128, num_hidden_layers=1, num_attention_heads=2),
    )
    model = SiglipModel(cfg).eval()
    proc = AutoProcessor.from_pretrained(MODEL_NAME, local_files_only=True)
    loaded = LoadedModel(model=model, processor=proc, device=torch.device("cpu"), dtype=torch.float32,
                         model_name="tiny", model_version="tiny-fp32-v1")
    gen = EmbeddingGenerator(loaded)
    real = gen.encode_batch

    def encode_batch(images):  # the tiny model is 64-d: pad to 1152 so the centroid code sees real shapes
        import numpy as np

        v = real(images)
        return np.pad(v, ((0, 0), (0, 1152 - v.shape[1])))

    gen.encode_batch = encode_batch
    return gen


class FakeWriter:
    def __init__(self):
        self.image_rows = 0
        self.centroids = 0

    def upsert_image_embeddings(self, rows):
        rows = list(rows)
        self.image_rows += len(rows)
        return len(rows)

    def upsert_product_centroid(self, product_id, centroid, n):
        self.centroids += 1
        return True

    def stats(self):
        return {"image_rows": self.image_rows, "centroids": self.centroids}

    def close(self):
        pass


def products_for_cycle(cycle: int, base: str, n: int, rng: random.Random) -> list[dict]:
    out = []
    for j in range(n):
        pid = cycle * 1000 + j
        imgs = []
        for pos in range(rng.randint(1, 4)):
            r = rng.random()
            kind = ("ok" if r < 0.85 else "missing" if r < 0.90 else "small" if r < 0.94
                    else "bad" if r < 0.97 else "slow")
            imgs.append({"id": pid * 10 + pos, "product_id": pid, "url": f"{base}/{kind}/{rng.randint(0, 999)}.jpg",
                         "position": pos})
        out.append({"product_id": pid, "images": imgs})
    return out


def private_mb() -> float:
    import psutil

    mi = psutil.Process().memory_info()
    return round(getattr(mi, "private", mi.rss) / 1024**2, 1)


def rss_mb() -> float:
    import psutil

    return round(psutil.Process().memory_info().rss / 1024**2, 1)


def census() -> dict:
    """Objetos vivos de los tipos sospechosos (recorre gc.get_objects: caro, solo cada --census ciclos)."""
    names = {"PIL.Image.Image": 0, "SSLProtocol": 0, "_SSLProtocolTransport": 0, "ClientSession": 0,
             "ClientResponse": 0, "DownloadResult": 0, "Task": 0, "BaseEventLoop": 0}
    from PIL import Image

    for o in gc.get_objects():
        t = type(o)
        if isinstance(o, Image.Image):
            names["PIL.Image.Image"] += 1
        n = t.__name__
        if n in names:
            names[n] += 1
        elif isinstance(o, asyncio.AbstractEventLoop):
            names["BaseEventLoop"] += 1
    return names


def slope(xs, ys) -> float | None:
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    return None if den == 0 else sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--cert")
    ap.add_argument("--key")
    ap.add_argument("--slow-s", type=float, default=2.5)
    ap.add_argument("--repo", default=str(HERE), help="checkout cuyo saturation_engine se mide")
    ap.add_argument("--cycles", type=int, default=100)
    ap.add_argument("--products", type=int, default=50)
    ap.add_argument("--generator", choices=("fake", "tiny"), default="fake")
    ap.add_argument("--no-tls", action="store_true")
    ap.add_argument("--no-cleanup", action="store_true", help="sin gc.collect/empty_cache por ciclo (código viejo)")
    ap.add_argument("--census", type=int, default=25)
    ap.add_argument("--timeout-s", type=float, default=1.0)
    ap.add_argument("--import-torch", action="store_true",
                    help="importa torch antes de medir (como el daemon; el código viejo lo importa siempre)")
    ap.add_argument("--stub-transformers", action="store_true",
                    help="módulo transformers falso: permite importar el código viejo en el Python global, "
                         "donde transformers arrastra pyarrow y cae")
    ap.add_argument("--ballast", type=int, default=0,
                    help="N objetos longevos (emula el grafo de objetos de torch/transformers/SigLIP, que hace "
                         "raras las colecciones completas del GC)")
    ap.add_argument("--json-out")
    args = ap.parse_args()
    if args.serve:
        serve(args.port, args.cert, args.key, args.slow_s)
        return 0

    os.environ["VECTORIZER_DOWNLOAD_TIMEOUT_S"] = str(args.timeout_s)
    if args.stub_transformers:
        import types

        fake = types.ModuleType("transformers")
        fake.AutoProcessor = fake.SiglipModel = fake.AutoImageProcessor = type("Stub", (), {})
        sys.modules["transformers"] = fake
    if args.import_torch:  # y transformers si no es el falso: el mismo grafo de objetos que el daemon
        import torch  # noqa: F401
        import transformers  # noqa: F401
    # listas (siempre seguidas por el GC; las tuplas de atómicos se dejan de seguir y no cuentan)
    ballast = [[i] for i in range(args.ballast)]  # noqa: F841  long-lived objects
    sys.path.insert(0, str(Path(args.repo).resolve()))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django

    django.setup()
    import aiohttp

    tmp = Path(tempfile.mkdtemp(prefix="vecprobe-"))
    cert = key = None
    if not args.no_tls:
        cert, key = _make_cert(tmp)
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    cmd = [sys.executable, str(Path(__file__).resolve()), "--serve", "--port", str(port), "--slow-s", str(args.slow_s)]
    if cert:
        cmd += ["--cert", str(cert), "--key", str(key)]
    server = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True)
    assert server.stdout.readline().strip() == "READY"
    base = f"{'http' if args.no_tls else 'https'}://127.0.0.1:{port}"
    if cert:  # the downloader builds its own TCPConnector: make it trust the local certificate
        ctx = ssl.create_default_context(cafile=str(cert))
        real_connector = aiohttp.TCPConnector

        class TrustingConnector(real_connector):
            def __init__(self, *a, **k):
                k.setdefault("ssl", ctx)
                super().__init__(*a, **k)

        aiohttp.TCPConnector = TrustingConnector

    from saturation_engine.workers import vectorizer as vec

    new_api = hasattr(vec, "release_cycle_memory")
    gen = FakeGenerator() if args.generator == "fake" else tiny_generator()
    writer = FakeWriter()
    rng = random.Random(7)
    rows = []
    runner = vec.CycleRunner() if new_api and hasattr(vec, "CycleRunner") else None
    t0 = time.perf_counter()
    base_priv = private_mb()
    try:
        for c in range(1, args.cycles + 1):
            products = products_for_cycle(c, base, args.products, rng)
            tc = time.perf_counter()
            if runner is not None:
                res = runner.run(products, gen, writer)
            else:
                res = asyncio.run(vec._run_one_cycle(products, gen, writer))
            info = {}
            if not args.no_cleanup and new_api:
                info = vec.release_cycle_memory()
            row = {"cycle": c, "seconds": round(time.perf_counter() - tc, 2), "private_mb": private_mb(),
                   "rss_mb": rss_mb(), "products": res["products_processed"],
                   "images": res["total_images_vectorized"], "gc_collected": info.get("gc_collected"),
                   "gc_seconds": info.get("seconds")}
            if args.census and c % args.census == 0:
                row["alive"] = census()
            rows.append(row)
            if c % 10 == 0 or c == 1:
                print(json.dumps(row, ensure_ascii=False), flush=True)
    finally:
        if runner is not None:
            runner.close()
        server.terminate()
    before = private_mb()
    freed = gc.collect()
    after = private_mb()
    half = rows[len(rows) // 2:]
    sl = slope([r["cycle"] for r in half], [r["private_mb"] for r in half])
    out = {
        "repo": str(Path(args.repo).resolve()), "python": sys.version.split()[0], "aiohttp": aiohttp.__version__,
        "generator": args.generator, "tls": not args.no_tls, "cycles": args.cycles, "products_per_cycle": args.products,
        "import_torch": args.import_torch, "ballast": args.ballast, "gc_threshold": gc.get_threshold(),
        "cleanup_per_cycle": bool(new_api and not args.no_cleanup), "new_api": new_api, "cycle_runner": runner is not None,
        "seconds": round(time.perf_counter() - t0, 1), "private_mb_start": base_priv,
        "private_mb_first_cycle": rows[0]["private_mb"], "private_mb_last": rows[-1]["private_mb"],
        "private_mb_max": max(r["private_mb"] for r in rows),
        "slope_mb_per_cycle_second_half": None if sl is None else round(sl, 3),
        "final_gc_collected": freed, "private_mb_before_final_gc": before, "private_mb_after_final_gc": after,
        "images_vectorized": sum(r["images"] for r in rows), "rows": rows,
    }
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1, ensure_ascii=False))
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
