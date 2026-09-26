#!/usr/bin/env bash
# Ejecuta un paso del refresco y registra inicio, fin, duración y código de salida (así se midieron los tiempos
# de docs/evidencia/refresco/tiempos.txt el 2026-09-25).
#
# Uso (Git Bash, desde cualquier carpeta):
#   bash .claude/skills/mse-refresco/scripts/run_step.sh <nombre> <log> <comando...>
#   bash .claude/skills/mse-refresco/scripts/run_step.sh pares raw_data/logs/refresco-pares-$(date +%H%M).log \
#        py manage.py build_candidate_pairs --rebuild --chunk 1024 --stats-json docs/evidencia/refresco/pairs-stats.json
#
# - Corre en MSE_ROOT (por defecto, la raíz del checkout que contiene este script). Los pasos del pipeline se
#   corren desde el checkout PRINCIPAL: models/ y raw_data/ no están en git y un worktree no los tiene.
# - Tiempos en RUN_STEP_TIMES (por defecto raw_data/logs/refresco-tiempos.log). <log> es relativo a MSE_ROOT.
# - Exporta PYTHONIOENCODING=utf-8 y PYTHONUTF8=1 (H-124: la salida redirigida en Windows usa cp1252).
set -u
name="$1"; shift
log="$1"; shift
here="$(cd "$(dirname "$0")" && pwd)"
root="${MSE_ROOT:-$(git -C "$here" rev-parse --show-toplevel)}"
cd "$root" || exit 99
[ -d models/pair_scorer ] || echo "AVISO: $root no tiene models/pair_scorer (¿es un worktree?): score_candidate_pairs y el clusterizador no encontrarán el scorer" >&2
T="${RUN_STEP_TIMES:-raw_data/logs/refresco-tiempos.log}"
mkdir -p "$(dirname "$T")" "$(dirname "$log")"
export PYTHONIOENCODING=utf-8 PYTHONUTF8=1
s=$(date +%s); sh=$(date '+%Y-%m-%d %H:%M:%S')
echo "START $name $sh :: $*" >> "$T"
echo "### START $sh :: $*" >> "$log"
"$@" >> "$log" 2>&1
rc=$?
e=$(date +%s); eh=$(date '+%Y-%m-%d %H:%M:%S')
echo "### END $eh rc=$rc dur=$((e-s))s" >> "$log"
echo "END   $name $eh rc=$rc dur=$((e-s))s" >> "$T"
exit $rc
