#!/usr/bin/env bash
# Builds de laboratorio del agente-calibracion (D-213): se escriben con nombre propio, sin juez en vivo
# (--judge-cache-only) y sin publicar. cv2.3 no se toca.
#   cv2.4-lab-v1 : bands-v1 + ps1 (psb-v1) + etiquetas CLAUDE   (control: lo que cambian solo las etiquetas y el catálogo)
#   cv2.4-lab    : bands-v2 + ps2 (psb-v2) + etiquetas CLAUDE   (la propuesta)
# Uso: bash scripts/calib_lab_builds.sh   (desde la raíz del checkout; logs en docs/evidencia/calibracion/)
set -euo pipefail
export PYTHONIOENCODING=utf-8
EV=docs/evidencia/calibracion
mkdir -p "$EV"

py manage.py build_clusters_v2 --build cv2.4-lab-v1 --judge-cache-only --rebuild \
    --bands bands-v1 --scorer-version ps1 \
    --summary-json "$EV/summary-cv2.4-lab-v1.json" > "$EV/run-cv2.4-lab-v1.txt" 2>&1
py manage.py score_winners_v2 --build cv2.4-lab-v1 --pair-scores-version ps1 --rebuild \
    --json-out "$EV/winners-cv2.4-lab-v1.json" > "$EV/run-winners-cv2.4-lab-v1.txt" 2>&1

py manage.py build_clusters_v2 --build cv2.4-lab --judge-cache-only --rebuild \
    --bands bands-v2 --scorer-version ps2 \
    --summary-json "$EV/summary-cv2.4-lab.json" > "$EV/run-cv2.4-lab.txt" 2>&1
py manage.py score_winners_v2 --build cv2.4-lab --pair-scores-version ps2 --rebuild \
    --json-out "$EV/winners-cv2.4-lab.json" > "$EV/run-winners-cv2.4-lab.txt" 2>&1
echo "ok"
