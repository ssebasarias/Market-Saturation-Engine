#!/usr/bin/env bash
# Reanuda cv2.9 desde score_winners_v2 (HANDOFF 2026-09-30 §4): un paso tras otro, se detiene en el primer fallo.
# Lanzar desacoplado: powershell Start-Process "C:\Program Files\Git\bin\bash.exe" -ArgumentList scripts/ops/flujo/cadena-cv29.sh
# Tiempos en raw_data/logs/refresco-cv29-tiempos.log; un log por paso en raw_data/logs/refresco-cv29-<paso>-<HHMM>.log.
set -u
cd "$(dirname "$0")/../../.." || exit 99
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 RUN_STEP_TIMES=raw_data/logs/refresco-cv29-tiempos.log
EV=docs/evidencia/refresco-cv2.9
RS=.claude/skills/mse-refresco/scripts/run_step.sh
CUR=raw_data/logs/refresco-cv29-cadena.estado

paso() {
  local name="$1"; shift
  local log="raw_data/logs/refresco-cv29-${name}-$(date +%H%M).log"
  echo "$(date '+%F %T') EN_CURSO $name $log" > "$CUR"
  bash "$RS" "$name" "$log" "$@"
  local rc=$?
  if [ $rc -ne 0 ]; then echo "$(date '+%F %T') FALLO $name rc=$rc $log" > "$CUR"; exit $rc; fi
}

paso ganadores py manage.py score_winners_v2 --build cv2.9 --pair-scores-version ps2 --ranking ranking-v4f --explorer \
  --explorer-gate ranking-v4f --pi 0.9545 --q-logit-shift 1.87 --json-out $EV/winners-cv2.9.json
paso foto py manage.py mark_photo_content --json-out $EV/photo-content-cv2.9.json
paso tipo1 py manage.py score_type_competition --build cv2.9 --json-out $EV/tipo-cv2.9.json
paso tipo2 py manage.py score_type_competition --build cv2.9 --type-version tipo-v2
paso concepto py manage.py score_concept_competition --build cv2.9 --scope explorer --json-out $EV/concepto-cv2.9.json
paso marca py manage.py score_brand_competition --build cv2.9 --json-out $EV/marca-cv2.9.json
paso vigencia py manage.py mark_vigencia --build cv2.9 --json-out $EV/vigencia-cv2.9.json
paso vendibilidad py manage.py score_sellability --build cv2.9 --version vend-v1 --json-out $EV/vendibilidad-cv2.9.json
paso inf_explorador py scripts/explorer_report.py --build cv2.9 --min-margin 20000 --sample 10 \
  --out docs/evidencia/explorador-saturacion/informe-cv2.9.md
paso inf_ranking py scripts/ranking_report.py --build cv2.9 --top 50 --out docs/evidencia/ranking-v2/informe-cv2.9.md
paso inf_concepto py scripts/analysis/concept_head_report.py --build cv2.9 --out $EV/concepto-cabeza-cv2.9.md
echo "$(date '+%F %T') TERMINADO" > "$CUR"
