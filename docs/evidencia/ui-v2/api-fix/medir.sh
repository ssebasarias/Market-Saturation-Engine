#!/usr/bin/env bash
# Mide los 10 endpoints de docs/evidencia/ui-v2/api-real/00-tiempos.txt (3 corridas seguidas) y guarda
# las primeras 60 líneas de cada JSON formateado. Uso: bash docs/evidencia/ui-v2/api-fix/medir.sh
# Requiere runserver en 127.0.0.1:8011 con DEMO_OPEN_API=1.
set -u
OUT="$(dirname "$0")"
HOST=http://127.0.0.1:8011
ROUTES=(
  "01-overview|/api/v2/overview/"
  "02-winners-verified-rank|/api/v2/winners/?status=VERIFIED&ordering=rank&page_size=24"
  "03-winners-tier-low|/api/v2/winners/?tier=LOW"
  "04-families|/api/v2/families/"
  "05-cluster-rank1-123882|/api/v2/clusters/123882/"
  "06-cluster-high-128095|/api/v2/clusters/128095/"
  "07-cluster-astronauta-126849|/api/v2/clusters/126849/"
  "08-review-winners|/api/v2/review/pairs/?strategy=winners&limit=5"
  "09-review-stats|/api/v2/review/stats/"
  "10-winners-q-astronauta|/api/v2/winners/?q=proyector%20astronauta"
)
{
  echo "# curl -s -o <archivo> -w '%{http_code} %{time_total} %{size_download}' $HOST<ruta>"
  echo "# 3 ejecuciones seguidas por endpoint · $(date '+%Y-%m-%d %H:%M') (hora local) · runserver 0.0.0.0:8011 --noreload · rama fix/ui-v2-defects"
  echo "# archivo | HTTP s bytes (1.ª) | (2.ª) | (3.ª)"
  for entry in "${ROUTES[@]}"; do
    name="${entry%%|*}"; route="${entry#*|}"
    line="$name"
    for i in 1 2 3; do
      r=$(curl -s -o "$OUT/$name.raw" -w '%{http_code} %{time_total} %{size_download}' "$HOST$route")
      line="$line | $r"
    done
    echo "$line"
    py - "$OUT/$name.raw" "$OUT/$name.json" <<'PY'
import json, sys
raw, out = sys.argv[1], sys.argv[2]
data = open(raw, "rb").read()
lines = json.dumps(json.loads(data), ensure_ascii=False, indent=2).splitlines()
head = lines[:60]
if len(lines) > 60:
    head.append(f"… [recortado: {len(lines)} líneas, {len(data)} bytes]")
open(out, "w", encoding="utf-8", newline="\n").write("\n".join(head) + "\n")
PY
    rm -f "$OUT/$name.raw"
  done
  echo
  echo "# Rutas"
  for entry in "${ROUTES[@]}"; do echo "# ${entry%%|*} ${entry#*|}"; done
  echo
  echo "# Colas de revisión (una ejecución cada una)"
  for q in "winners&limit=20" "winners&limit=1" "winners&limit=20&include_judged=1" "gray&limit=20" "random&limit=20"; do
    curl -s -o /dev/null -w "/api/v2/review/pairs/?strategy=$q -> %{http_code} %{time_total} %{size_download}\n" "$HOST/api/v2/review/pairs/?strategy=$q"
  done
} > "$OUT/00-tiempos.txt"
cat "$OUT/00-tiempos.txt"
