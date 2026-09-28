"""Comprobación directa de H-566/H-571: re-vectoriza en CPU la foto de hoy de una muestra y la compara con el embedding
guardado (agente-reembed).

Entrada: el CSV de ``reembed_scope.py --sample-out`` (``image_id``, ``stratum``, ``url``…). Para cada fila descarga la
foto de hoy (``image_urls.image_url_candidates``, como el vectorizador), la pasa por la torre de visión de SigLIP
(``google/siglip-so400m-patch14-384``, la misma salida que ``get_image_features(...).pooler_output`` del vectorizador,
normalizada L2) y calcula el coseno con ``image_embeddings.embedding_visual``. Una misma foto da ≈ 1 (fp16 en GPU frente
a bf16 en CPU); otra foto, bastante menos (H-566: 971 pares > 0.99 y 3,256 < 0.9).

Memoria y GPU: solo la torre de visión, en **bf16 y en CPU** (≈ 0.9 GB de pesos, leídos tensor a tensor). Con el
``py`` global (``torch`` solo CPU) el proceso queda en ≈ 1.4 GB comprometidos; con el ``.venv`` (``torch`` con CUDA)
pasa de 2 GB solo por las DLL de CUDA. Se detiene por encima de ``--max-private-mb`` (reanudable: no repite filas).
Sin Django: lee las credenciales del ``.env`` del checkout sin imprimirlas; sesión ``READ ONLY``.

    CUDA_VISIBLE_DEVICES=-1 OMP_NUM_THREADS=4 py scripts/analysis/reembed_sample_check.py \
        --sample docs/evidencia/reembed/muestra.csv --out docs/evidencia/reembed/muestra-coseno.csv
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

MODEL = "google/siglip-so400m-patch14-384"
MIN_PX = 200  # VECTORIZER_MIN_IMAGE_PX


def read_env(start: Path) -> dict:
    for d in [start, *start.parents]:
        if (d / ".env").is_file() and (d / "manage.py").is_file():
            env = {}
            for line in (d / ".env").read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip().strip('"').strip("'")
            return env
    raise SystemExit("sin .env")


def stored_embeddings(image_ids: list[int]) -> dict[int, tuple[np.ndarray, str, str]]:
    import psycopg2

    env = read_env(ROOT)
    get = lambda k, d=None: os.environ.get(k) or env.get(k) or d  # noqa: E731
    conn = psycopg2.connect(dbname=get("POSTGRES_DB"), user=get("POSTGRES_USER"), password=get("POSTGRES_PASSWORD"),
                            host=get("POSTGRES_HOST", "127.0.0.1"), port=get("POSTGRES_PORT"), client_encoding="UTF8")
    conn.set_session(readonly=True)
    try:
        with conn.cursor() as cur:
            cur.execute("""SELECT ie.image_id, ie.embedding_visual::text, pi.url, ie.processed_at::text
                           FROM image_embeddings ie JOIN product_images pi ON pi.id = ie.image_id
                           WHERE ie.image_id = ANY(%s)""", (image_ids,))
            out = {}
            for iid, vec, url, pat in cur.fetchall():
                out[int(iid)] = (np.asarray(json.loads(vec), dtype=np.float32), url, pat)
            return out
    finally:
        conn.close()


def private_mb() -> int | None:
    """Memoria privada (commit) del proceso en MB, sin psutil (Windows); ``None`` en otro sistema."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes

    class PMC(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
            (n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                                           "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                                           "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage",
                                           "PrivateUsage")]

    k32, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    k32.GetCurrentProcess.restype = wintypes.HANDLE  # seudo-manejador de 64 bits (con int de 32 falla en silencio)
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
    pmc = PMC()
    pmc.cb = ctypes.sizeof(PMC)
    psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb)
    return int(pmc.PrivateUsage / 2**20)


def load_vision_bf16():
    """Solo la torre de visión, en bf16: los tensores ``vision_model.*`` del safetensors se leen del mapeo del
    archivo y se convierten uno a uno (``from_pretrained`` pasaba de 2 GB privados con el checkpoint fp32 completo)."""
    import torch
    from huggingface_hub import hf_hub_download
    from transformers import SiglipConfig, SiglipImageProcessor, SiglipVisionModel

    cfg = SiglipConfig.from_pretrained(MODEL).vision_config
    with torch.device("meta"):
        model = SiglipVisionModel(cfg)
    path = hf_hub_download(MODEL, "model.safetensors")
    # Sin mmap: en Windows el mapeo del archivo entero (3.3 GB) carga la memoria comprometida y falla con
    # «archivo de paginación demasiado pequeño» (os error 1455) cuando la máquina va justa. Se lee la cabecera y
    # cada tensor de visión por separado.
    dtypes = {"F32": (np.float32, 4), "F16": (np.float16, 2)}
    sd = {}
    with open(path, "rb") as fh:
        n = int.from_bytes(fh.read(8), "little")
        header = json.loads(fh.read(n))
        base = 8 + n
        for k, meta in header.items():
            if not k.startswith("vision_model."):
                continue
            np_dtype, _ = dtypes[meta["dtype"]]
            a, b = meta["data_offsets"]
            fh.seek(base + a)
            arr = np.frombuffer(fh.read(b - a), dtype=np_dtype).reshape(meta["shape"])
            sd[k] = torch.from_numpy(arr.copy()).to(torch.bfloat16)
            del arr
    if not any(k.startswith("vision_model.") for k in model.state_dict()):  # transformers 5.x: sin el prefijo
        sd = {k[len("vision_model."):]: v for k, v in sd.items()}
    missing, unexpected = model.load_state_dict(sd, strict=False, assign=True)
    assert not unexpected and not [m for m in missing if "position_ids" not in m], (missing[:5], unexpected[:5])
    del sd
    for name, buf in list(model.named_buffers()):  # buffers no persistentes (position_ids) quedaron en meta
        if buf.device.type == "meta":
            mod = model.get_submodule(name.rsplit(".", 1)[0])
            n = buf.numel()
            mod.register_buffer(name.rsplit(".", 1)[1], torch.arange(n).reshape(buf.shape), persistent=False)
    model = model.to(torch.bfloat16).eval()
    return model, SiglipImageProcessor.from_pretrained(MODEL)


def download(url: str):
    import requests
    from PIL import Image

    from saturation_engine.services.image_urls import image_url_candidates

    reason = "empty_url"
    for u in image_url_candidates(url):
        try:
            r = requests.get(u, timeout=15, headers={"User-Agent": "Mozilla/5.0 (compatible; MSE-reembed-check/1.0)"})
        except Exception as exc:  # red
            return None, f"exception:{type(exc).__name__}"
        if r.status_code == 200:
            try:
                with Image.open(io.BytesIO(r.content)) as src:
                    img = src.convert("RGB")
            except Exception:
                return None, "parse_error"
            if img.width < MIN_PX or img.height < MIN_PX:
                return None, f"too_small_{img.width}x{img.height}"
            return img, None
        reason = f"http_{r.status_code}"
        if not 400 <= r.status_code < 500 or r.status_code == 429:
            break
    return None, reason


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sample", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--summary-out")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--max-private-mb", type=int, default=1450, help="se detiene por encima (tope de la sesión)")
    args = ap.parse_args(argv)

    with open(args.sample, encoding="utf-8") as fh:
        sample = list(csv.DictReader(fh))
    if args.limit:
        sample = sample[: args.limit]
    done = set()
    if Path(args.out).exists():  # reanudable
        with open(args.out, encoding="utf-8") as fh:
            done = {int(r["image_id"]) for r in csv.DictReader(fh)}
    t0 = time.perf_counter()
    if any(int(r["image_id"]) not in done for r in sample):
        import torch

        assert not torch.cuda.is_available() or os.environ.get("CUDA_VISIBLE_DEVICES") == "-1"
        torch.set_num_threads(args.threads)
        model, proc = load_vision_bf16()
        print(f"modelo en CPU bf16 en {time.perf_counter() - t0:.0f} s; memoria privada {private_mb()} MB", flush=True)
        stored = stored_embeddings([int(r["image_id"]) for r in sample])
    else:
        sample = []  # todo hecho: solo el resumen
    new_file = not Path(args.out).exists()
    with open(args.out, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new_file:
            w.writerow(["image_id", "product_id", "position", "stratum", "verdict", "cos", "status",
                        "url_today", "stored_processed_at"])
        for i, r in enumerate(sample, 1):
            iid = int(r["image_id"])
            if iid in done:
                continue
            if iid not in stored:
                w.writerow([iid, r["product_id"], r["position"], r["stratum"], r["verdict"], "", "no_embedding",
                            r["url"], ""])
                continue
            vec, url_today, pat = stored[iid]
            img, why = download(url_today)
            if img is None:
                w.writerow([iid, r["product_id"], r["position"], r["stratum"], r["verdict"], "", why, url_today, pat])
                fh.flush()
                continue
            with torch.inference_mode():
                pv = proc(images=[img], return_tensors="pt")["pixel_values"].to(torch.bfloat16)
                feats = model(pixel_values=pv).pooler_output.float()
            img.close()
            f = feats[0].numpy()
            f = f / max(float(np.linalg.norm(f)), 1e-12)
            cos = float(np.dot(f, vec / max(float(np.linalg.norm(vec)), 1e-12)))
            w.writerow([iid, r["product_id"], r["position"], r["stratum"], r["verdict"], f"{cos:.4f}", "ok",
                        url_today, pat])
            fh.flush()
            mb = private_mb()
            if i % 10 == 0:
                print(f"{i}/{len(sample)} ({time.perf_counter() - t0:.0f} s, {mb} MB privados)", flush=True)
            if mb and mb > args.max_private_mb:
                raise SystemExit(f"memoria privada {mb} MB > {args.max_private_mb} MB: me detengo (reanudable)")

    # resumen por estrato
    with open(args.out, encoding="utf-8") as fh:
        res = list(csv.DictReader(fh))
    by = defaultdict(list)
    fails = defaultdict(int)
    for r in res:
        if r["status"] == "ok":
            by[r["stratum"]].append(float(r["cos"]))
        else:
            fails[r["stratum"]] += 1
    summary = {}
    for st in sorted(set(by) | set(fails)):
        c = by.get(st, [])
        summary[st] = {"n_ok": len(c), "n_fail": fails.get(st, 0),
                       "median_cos": round(statistics.median(c), 4) if c else None,
                       "lt_0_90": sum(1 for x in c if x < 0.90), "lt_0_99": sum(1 for x in c if x < 0.99),
                       "ge_0_95": sum(1 for x in c if x >= 0.95),
                       "min_cos": round(min(c), 4) if c else None}
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    if args.summary_out:
        Path(args.summary_out).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
