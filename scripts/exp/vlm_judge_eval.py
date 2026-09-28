"""Experimento H-505..H-509 / D-485..D-489: juez visual local `qwen2.5vl:7b` (Ollama)
frente a las etiquetas CLAUDE de `docs/evidencia/`.

No toca la BD ni producción. Todo el estado vive en `docs/evidencia/juez-visual-vlm/`.

Subcomandos:
  build-dataset   arma el CSV de evaluacion (positivos + negativos duros/faciles + split 70/30 + subconjunto "audit")
  run             llama a Ollama para una configuracion (prompt x modo de imagen) sobre un split del dataset
  eval            calcula metricas (matriz de confusion, precision/recall Wilson, acierto "otra foto", seg/par)

Uso tipico:
  py scripts/exp/vlm_judge_eval.py build-dataset
  py scripts/exp/vlm_judge_eval.py run --config a_two --split pilot
  py scripts/exp/vlm_judge_eval.py eval --pred docs/evidencia/juez-visual-vlm/preds-a_two-pilot.json
"""
from __future__ import annotations

import argparse
import base64
import csv
import json
import os
import random
import sys
import time
import urllib.request
import urllib.error
from dataclasses import dataclass, field, asdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]  # worktree root
OUT_DIR = REPO / "docs" / "evidencia" / "juez-visual-vlm"
OUT_DIR.mkdir(parents=True, exist_ok=True)
DATASET_CSV = OUT_DIR / "dataset.csv"

SCRATCH_IMG = Path(
    r"C:\Users\guerr\AppData\Local\Temp\claude\c--Users-guerr-Documents-market-saturation-engine"
    r"\c5d27778-b551-4d7a-a1e7-9675d46f9ad2\scratchpad\work\img"
)
RECOBRADO_CSV = REPO / "docs" / "evidencia" / "auditoria-recobrado" / "pares-juzgados.csv"
BATCHES = {
    "b06": REPO / "docs" / "evidencia" / "etiquetas-claude" / "batches" / "b06",
    "b07": REPO / "docs" / "evidencia" / "etiquetas-claude" / "batches" / "b07",
    "b08": REPO / "docs" / "evidencia" / "etiquetas-claude" / "batches" / "b08",
}

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "qwen2.5vl:7b"
SEED = 20260928

VALID_LABELS = {"SAME", "VARIANT", "DIFFERENT", "UNSURE"}
POSITIVE = {"SAME", "VARIANT"}


# --------------------------------------------------------------------------
# 1. build-dataset
# --------------------------------------------------------------------------

def _recobrado_images(pid: str) -> list[str]:
    d = SCRATCH_IMG / str(pid)
    if not d.is_dir():
        return []
    imgs = sorted(d.glob("*.jpg"))
    return [str(p) for p in imgs]


def load_recobrado() -> list[dict]:
    rows = []
    with open(RECOBRADO_CSV, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["label"] not in VALID_LABELS:
                continue
            imgs_a = _recobrado_images(r["pid_a"])
            imgs_b = _recobrado_images(r["pid_b"])
            if not imgs_a or not imgs_b:
                continue
            rows.append({
                "pair_id": r["pair_id"], "pid_a": r["pid_a"], "pid_b": r["pid_b"],
                "label": r["label"], "source": "recobrado", "origin": r.get("origin", ""),
                "title_a": "", "title_b": "", "visual_cos": "",
                "img_a": "|".join(imgs_a), "img_b": "|".join(imgs_b),
            })
    return rows


def load_batch(name: str) -> list[dict]:
    bdir = BATCHES[name]
    pairs = json.load(open(bdir / "pairs.json", encoding="utf-8"))
    by_id = {p["pair_id"]: p for p in pairs}
    rows = []
    with open(bdir / "labels.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["label"] not in VALID_LABELS:
                continue
            p = by_id.get(r["pair_id"])
            if p is None:
                continue
            imgs_a = [x for x in p["a"].get("image_paths", []) if os.path.exists(x)]
            imgs_b = [x for x in p["b"].get("image_paths", []) if os.path.exists(x)]
            if not imgs_a or not imgs_b:
                continue
            rows.append({
                "pair_id": r["pair_id"], "pid_a": str(p["pid_a"]), "pid_b": str(p["pid_b"]),
                "label": r["label"], "source": name, "origin": p.get("origin", ""),
                "title_a": p["a"].get("title", ""), "title_b": p["b"].get("title", ""),
                "visual_cos": p.get("signals", {}).get("visual_cos", ""),
                "img_a": "|".join(imgs_a), "img_b": "|".join(imgs_b),
            })
    return rows


def build_dataset(n_target_main: int = 300) -> None:
    rng = random.Random(SEED)

    recobrado = load_recobrado()
    b06 = load_batch("b06")
    b07 = load_batch("b07")
    b08 = load_batch("b08")

    print(f"recobrado={len(recobrado)} b06={len(b06)} b07={len(b07)} b08={len(b08)}", file=sys.stderr)

    # --- main eval set (b06+b07+b08 only; recobrado is a held-out audit set, see below) ---
    pos = [r for r in (b06 + b07 + b08) if r["label"] in POSITIVE]
    neg_b07 = [r for r in b07 if r["label"] == "DIFFERENT"]  # all "hard" (VISUAL_HIGH rule)
    neg_b06 = [r for r in b06 if r["label"] == "DIFFERENT"]
    neg_b08 = [r for r in b08 if r["label"] == "DIFFERENT"]

    def sort_hard(rows):
        def key(r):
            try:
                return -float(r["visual_cos"])
            except (TypeError, ValueError):
                return 0.0
        return sorted(rows, key=key)

    neg_b06_hard = sort_hard(neg_b06)[:60]
    neg_b06_rest = [r for r in neg_b06 if r not in neg_b06_hard]
    rng.shuffle(neg_b06_rest)
    neg_b06_easy = neg_b06_rest[:20]

    neg_b08_sorted = sort_hard(neg_b08)
    neg_b08_hard = neg_b08_sorted[:20]
    neg_b08_rest = [r for r in neg_b08 if r not in neg_b08_hard]
    rng.shuffle(neg_b08_rest)
    neg_b08_easy = neg_b08_rest[:20]

    neg = neg_b07 + neg_b06_hard + neg_b06_easy + neg_b08_hard + neg_b08_easy
    for r in neg_b07 + neg_b06_hard + neg_b08_hard:
        r["hard_neg"] = "1"
    for r in neg_b06_easy + neg_b08_easy:
        r.setdefault("hard_neg", "0")
    for r in pos:
        r.setdefault("hard_neg", "")

    main_rows = pos + neg
    rng.shuffle(main_rows)
    print(f"main eval set: {len(main_rows)} (pos={len(pos)} neg={len(neg)}; "
          f"hard_neg={sum(1 for r in neg if r['hard_neg']=='1')})", file=sys.stderr)

    # stratified 70/30 split by (source,label)
    from collections import defaultdict
    groups = defaultdict(list)
    for r in main_rows:
        groups[(r["source"], r["label"])].append(r)
    train, test = [], []
    for k, rows in groups.items():
        rows = rows[:]
        rng.shuffle(rows)
        n_test = max(1, round(len(rows) * 0.3)) if len(rows) >= 3 else 0
        test.extend(rows[:n_test])
        train.extend(rows[n_test:])
    for r in train:
        r["split"] = "train"
    for r in test:
        r["split"] = "test"

    # small stratified pilot (image-mode comparison) drawn from train, tagged in addition
    pilot_pool = [r for r in train]
    rng.shuffle(pilot_pool)
    by_label = defaultdict(list)
    for r in pilot_pool:
        by_label[r["label"]].append(r)
    pilot_ids = set()
    for lab, want in [("SAME", 18), ("VARIANT", 12), ("DIFFERENT", 20)]:
        for r in by_label.get(lab, [])[:want]:
            pilot_ids.add(r["pair_id"])
    for r in train:
        r["pilot"] = "1" if r["pair_id"] in pilot_ids else "0"
    for r in test:
        r["pilot"] = "0"

    # --- audit subset: ALL non-UNSURE recobrado pairs, held out entirely from
    # prompt/mode selection. This IS the "otra foto del mismo articulo" scenario. ---
    for r in recobrado:
        r["split"] = "audit"
        r["pilot"] = "0"
        r["hard_neg"] = "1" if r["label"] == "DIFFERENT" else ""

    all_rows = main_rows + recobrado
    fields = ["pair_id", "pid_a", "pid_b", "label", "source", "origin", "title_a", "title_b",
              "visual_cos", "hard_neg", "split", "pilot", "img_a", "img_b"]
    with open(DATASET_CSV, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in all_rows:
            w.writerow({k: r.get(k, "") for k in fields})

    from collections import Counter
    print("split sizes:", Counter(r["split"] for r in all_rows), file=sys.stderr)
    print("pilot size:", sum(1 for r in all_rows if r["pilot"] == "1"), file=sys.stderr)
    print("label dist (main):", Counter(r["label"] for r in main_rows), file=sys.stderr)
    print("label dist (audit):", Counter(r["label"] for r in recobrado), file=sys.stderr)
    print(f"wrote {DATASET_CSV} ({len(all_rows)} rows)", file=sys.stderr)


# --------------------------------------------------------------------------
# 2. prompts + image modes
# --------------------------------------------------------------------------

FMT = {
    "type": "object",
    "properties": {
        "label": {"type": "string", "enum": ["SAME", "VARIANT", "DIFFERENT", "UNSURE"]},
        "confidence": {"type": "number"},
        "reason": {"type": "string"},
    },
    "required": ["label", "confidence", "reason"],
}

PROMPT_A = """Compara las dos fotos de un producto de un marketplace (imagen 1, imagen 2). ¿Es el mismo producto físico?
SAME = mismo producto (puede cambiar foto, fondo, precio, título).
VARIANT = mismo producto en otra variante comercial (color, talla, pack, cantidad de un consumible).
DIFFERENT = producto distinto: otro modelo, otra marca, combo vs. componente suelto, otro tamaño de un bien duradero.
UNSURE = no se puede decidir con la foto (genérica, borrosa, placeholder).
Responde SOLO JSON: {"label":"SAME|VARIANT|DIFFERENT|UNSURE","confidence":0-1,"reason":"breve en español"}"""

PROMPT_B = """Eres un anotador experto de un marketplace de dropshipping en Colombia. Decide si dos listados de
proveedores DISTINTOS venden el MISMO producto físico, mirando sus fotos.
Reglas:
1. Las fotos mandan: compara forma, proporciones, detalles (botones, costuras, textos impresos, accesorios).
2. Marca o modelo distinto = DIFFERENT, aunque la categoría sea igual.
3. Combo/kit/set vs. un solo artículo = DIFFERENT, salvo que ambos sean el mismo combo.
4. Otro color, talla, pack de unidades o cantidad de un consumible (ml, g) del mismo artículo = VARIANT.
5. Foto genérica, catálogo compartido o imposible de comparar = UNSURE (nunca DIFFERENT por eso).
6. Mismo render/foto con distinto precio o marca de agua = SAME.
Etiquetas válidas: SAME, VARIANT, DIFFERENT, UNSURE.
Responde SOLO JSON: {"label":"...","confidence":0-1,"reason":"<=15 palabras en español"}"""

PROMPT_C_TMPL = PROMPT_B + "\n\nTítulo A: __TITLE_A__\nTítulo B: __TITLE_B__"

CONFIGS = {
    "a_two": {"prompt": "A", "mode": "two"},
    "b_two": {"prompt": "B", "mode": "two"},
    "c_two": {"prompt": "C", "mode": "two"},
    "b_composite": {"prompt": "B", "mode": "composite"},
}


def build_prompt(prompt_id: str, row: dict) -> str:
    if prompt_id == "A":
        return PROMPT_A
    if prompt_id == "B":
        return PROMPT_B
    if prompt_id == "C":
        return (PROMPT_C_TMPL
                .replace("__TITLE_A__", row["title_a"] or "(sin título)")
                .replace("__TITLE_B__", row["title_b"] or "(sin título)"))
    raise ValueError(prompt_id)


def _b64(path: str) -> str:
    with open(path, "rb") as fh:
        return base64.b64encode(fh.read()).decode("ascii")


def make_composite(imgs_a: list[str], imgs_b: list[str], out_path: Path, side_px: int = 320, max_per_side: int = 3):
    from PIL import Image, ImageDraw

    def load_thumbs(paths):
        thumbs = []
        for p in paths[:max_per_side]:
            try:
                im = Image.open(p).convert("RGB")
            except Exception:
                continue
            im.thumbnail((side_px, side_px))
            canvas = Image.new("RGB", (side_px, side_px), (245, 245, 245))
            canvas.paste(im, ((side_px - im.width) // 2, (side_px - im.height) // 2))
            thumbs.append(canvas)
        return thumbs or [Image.new("RGB", (side_px, side_px), (200, 200, 200))]

    ta, tb = load_thumbs(imgs_a), load_thumbs(imgs_b)
    col_h = side_px * max(len(ta), len(tb))
    gutter = 10
    label_h = 28
    W = side_px * 2 + gutter
    H = col_h + label_h
    canvas = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(canvas)
    d.text((side_px // 2 - 10, 4), "A", fill=(0, 0, 0))
    d.text((side_px + gutter + side_px // 2 - 10, 4), "B", fill=(0, 0, 0))
    for i, im in enumerate(ta):
        canvas.paste(im, (0, label_h + i * side_px))
    for i, im in enumerate(tb):
        canvas.paste(im, (side_px + gutter, label_h + i * side_px))
    d.line([(side_px + gutter // 2, 0), (side_px + gutter // 2, H)], fill=(150, 150, 150), width=2)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, "JPEG", quality=85)


def call_ollama(prompt: str, image_b64_list: list[str], timeout: int = 90) -> dict:
    payload = {
        "model": MODEL, "prompt": prompt, "images": image_b64_list, "stream": False,
        "options": {"temperature": 0}, "format": FMT, "logprobs": True, "top_logprobs": 3,
    }
    req = urllib.request.Request(OLLAMA_URL, data=json.dumps(payload).encode("utf-8"),
                                  headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        out = json.loads(resp.read())
    out["_wall_s"] = time.time() - t0
    return out


def label_token_confidence(out: dict, chosen_label: str) -> float | None:
    """exp(logprob) of the token(s) that spell the chosen label value, found by scanning
    the logprobs stream for the first token whose text is a case-sensitive prefix of the
    label (JSON schema forces one of the 4 known strings)."""
    lp = out.get("logprobs")
    if not lp:
        return None
    for i, tok in enumerate(lp):
        t = tok.get("token", "")
        if t and chosen_label.startswith(t.strip('"')) and len(t.strip('"')) >= 1:
            # confirm this is right after a `"label":` style key by checking previous token contains 'label'
            window = "".join(x.get("token", "") for x in lp[max(0, i - 3):i])
            if "label" in window:
                import math
                return math.exp(tok.get("logprob", -999))
    return None


# --------------------------------------------------------------------------
# 3. run
# --------------------------------------------------------------------------

def run_config(config: str, split: str, out_path: Path | None = None, limit: int | None = None) -> Path:
    cfg = CONFIGS[config]
    rows = list(csv.DictReader(open(DATASET_CSV, encoding="utf-8")))
    if split == "pilot":
        sel = [r for r in rows if r["pilot"] == "1"]
    else:
        sel = [r for r in rows if r["split"] == split]
    if limit:
        sel = sel[:limit]

    out_path = out_path or OUT_DIR / f"preds-{config}-{split}.json"
    preds = []
    tmp_dir = OUT_DIR / "_tmp_composite"
    print(f"[{config}/{split}] {len(sel)} pares", file=sys.stderr)
    for i, r in enumerate(sel):
        imgs_a = r["img_a"].split("|")
        imgs_b = r["img_b"].split("|")
        prompt = build_prompt(cfg["prompt"], r)
        try:
            if cfg["mode"] == "two":
                b64s = [_b64(imgs_a[0]), _b64(imgs_b[0])]
                prompt_full = prompt.replace("imagen 1", "imagen 1 (producto A)").replace("imagen 2", "imagen 2 (producto B)") \
                    if "imagen 1" in prompt else prompt + "\nImagen 1 = producto A. Imagen 2 = producto B."
            else:
                comp_path = tmp_dir / f"{r['pair_id']}.jpg"
                make_composite(imgs_a, imgs_b, comp_path)
                b64s = [_b64(str(comp_path))]
                prompt_full = prompt + "\nLa imagen muestra el producto A a la izquierda y el producto B a la derecha."
            out = call_ollama(prompt_full, b64s)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            preds.append({"pair_id": r["pair_id"], "error": str(e)})
            print(f"  [{i+1}/{len(sel)}] {r['pair_id']} ERROR {e}", file=sys.stderr)
            continue
        raw = out.get("response", "")
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = {"label": "UNSURE", "confidence": 0.0, "reason": f"json_error: {raw[:200]}"}
        label = parsed.get("label") if parsed.get("label") in VALID_LABELS else "UNSURE"
        tok_conf = label_token_confidence(out, label)
        preds.append({
            "pair_id": r["pair_id"], "gt": r["label"], "source": r["source"], "split": r["split"],
            "hard_neg": r["hard_neg"], "pred_label": label,
            "pred_confidence": parsed.get("confidence"),
            "token_confidence": tok_conf,
            "reason": parsed.get("reason", ""),
            "wall_s": round(out.get("_wall_s", 0), 3),
            "eval_count": out.get("eval_count"),
        })
        if (i + 1) % 20 == 0 or i == len(sel) - 1:
            print(f"  [{i+1}/{len(sel)}] {r['pair_id']} gt={r['label']} pred={label} "
                  f"({preds[-1]['wall_s']}s)", file=sys.stderr)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(preds, fh, ensure_ascii=False, indent=2)
    print(f"wrote {out_path} ({len(preds)} preds)", file=sys.stderr)
    return out_path


# --------------------------------------------------------------------------
# 4. eval
# --------------------------------------------------------------------------

def wilson_ci(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (0.0, 0.0)
    phat = k / n
    denom = 1 + z * z / n
    center = (phat + z * z / (2 * n)) / denom
    margin = z * ((phat * (1 - phat) / n + z * z / (4 * n * n)) ** 0.5) / denom
    lo, hi = max(0.0, center - margin), min(1.0, center + margin)
    return (round(lo, 4), round(hi, 4))


def eval_predictions(pred_path: Path) -> dict:
    preds = json.load(open(pred_path, encoding="utf-8"))
    preds = [p for p in preds if "error" not in p]
    n = len(preds)
    from collections import Counter
    conf_mat = Counter((p["gt"], p["pred_label"]) for p in preds)

    def is_pos(lab):
        return lab in POSITIVE

    tp = sum(1 for p in preds if is_pos(p["gt"]) and is_pos(p["pred_label"]))
    fp = sum(1 for p in preds if not is_pos(p["gt"]) and p["gt"] != "UNSURE" and is_pos(p["pred_label"]))
    fn = sum(1 for p in preds if is_pos(p["gt"]) and not is_pos(p["pred_label"]))
    tn = sum(1 for p in preds if p["gt"] == "DIFFERENT" and p["pred_label"] == "DIFFERENT")
    n_pos = sum(1 for p in preds if is_pos(p["gt"]))
    n_neg = sum(1 for p in preds if p["gt"] == "DIFFERENT")
    n_unsure_gt = sum(1 for p in preds if p["gt"] == "UNSURE")

    correct = sum(1 for p in preds if
                   (is_pos(p["gt"]) and is_pos(p["pred_label"])) or
                   (p["gt"] == "DIFFERENT" and p["pred_label"] == "DIFFERENT"))
    binary_n = n_pos + n_neg
    acc = correct / binary_n if binary_n else 0.0
    acc_ci = wilson_ci(correct, binary_n)

    precision = tp / (tp + fp) if (tp + fp) else None
    prec_ci = wilson_ci(tp, tp + fp) if (tp + fp) else None
    recall = tp / n_pos if n_pos else None
    rec_ci = wilson_ci(tp, n_pos) if n_pos else None

    times = [p["wall_s"] for p in preds if p.get("wall_s")]
    avg_s = sum(times) / len(times) if times else 0.0

    # "otra foto del mismo articulo" subset = recobrado positives (SAME/VARIANT)
    audit_pos = [p for p in preds if p["source"] == "recobrado" and is_pos(p["gt"])]
    audit_pos_hit = sum(1 for p in audit_pos if is_pos(p["pred_label"]))
    audit_pos_ci = wilson_ci(audit_pos_hit, len(audit_pos)) if audit_pos else None

    audit_all = [p for p in preds if p["source"] == "recobrado"]
    audit_correct = sum(1 for p in audit_all if
                         (is_pos(p["gt"]) and is_pos(p["pred_label"])) or
                         (p["gt"] == "DIFFERENT" and p["pred_label"] == "DIFFERENT"))
    audit_acc_ci = wilson_ci(audit_correct, len(audit_all)) if audit_all else None

    hard_neg = [p for p in preds if p["hard_neg"] == "1"]
    hard_neg_correct = sum(1 for p in hard_neg if p["pred_label"] == "DIFFERENT")
    hard_neg_ci = wilson_ci(hard_neg_correct, len(hard_neg)) if hard_neg else None

    result = {
        "pred_file": str(pred_path), "n": n,
        "confusion_matrix": {f"{gt}->{pred}": c for (gt, pred), c in sorted(conf_mat.items())},
        "n_pos_gt": n_pos, "n_neg_gt": n_neg, "n_unsure_gt": n_unsure_gt,
        "binary_accuracy": round(acc, 4), "binary_accuracy_n": binary_n, "binary_accuracy_ci95": acc_ci,
        "precision": round(precision, 4) if precision is not None else None, "precision_ci95": prec_ci,
        "recall": round(recall, 4) if recall is not None else None, "recall_ci95": rec_ci,
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "avg_seconds_per_pair": round(avg_s, 3),
        "audit_otra_foto_recall": round(audit_pos_hit / len(audit_pos), 4) if audit_pos else None,
        "audit_otra_foto_n": len(audit_pos), "audit_otra_foto_ci95": audit_pos_ci,
        "audit_binary_accuracy": round(audit_correct / len(audit_all), 4) if audit_all else None,
        "audit_binary_accuracy_n": len(audit_all), "audit_binary_accuracy_ci95": audit_acc_ci,
        "hard_neg_specificity": round(hard_neg_correct / len(hard_neg), 4) if hard_neg else None,
        "hard_neg_n": len(hard_neg), "hard_neg_ci95": hard_neg_ci,
    }
    out_path = pred_path.with_name(pred_path.stem.replace("preds-", "metrics-") + ".json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"wrote {out_path}", file=sys.stderr)
    return result


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("build-dataset")
    p1.add_argument("--n-target", type=int, default=300)

    p2 = sub.add_parser("run")
    p2.add_argument("--config", required=True, choices=list(CONFIGS))
    p2.add_argument("--split", required=True)
    p2.add_argument("--out", type=Path, default=None)
    p2.add_argument("--limit", type=int, default=None)

    p3 = sub.add_parser("eval")
    p3.add_argument("--pred", type=Path, required=True)

    args = ap.parse_args()
    if args.cmd == "build-dataset":
        build_dataset(args.n_target)
    elif args.cmd == "run":
        run_config(args.config, args.split, args.out, args.limit)
    elif args.cmd == "eval":
        eval_predictions(args.pred)


if __name__ == "__main__":
    main()
