#!/usr/bin/env bash
# Pasada deep del scraper de Dropi (DropTools-wt-scraper, venv de DropTools). Reanuda desde raw_data/deep_state/state.json.
# Oculta correos en el log (sed). Lanzar desapegado: scripts/ops/flujo/iniciar.ps1
MSE=C:/Users/guerr/Documents/market-saturation-engine
cd "C:/Users/guerr/Documents/DropTools-wt-scraper/backend" || exit 1
export POSTGRES_HOST=localhost POSTGRES_PORT=5433 PGCLIENTENCODING=LATIN1 PYTHONIOENCODING=utf-8 PYTHONUTF8=1 \
  DROPI_NO_PROXY=1 BOT_BANDWIDTH_FILTER_ENABLED=false BOT_KILL_ANIMATIONS_ENABLED=false SCRAPER_HEADLESS=true \
  RAW_DIR="$MSE/raw_data" SCRAPER_MODE=deep SCRAPER_DEEP_MIN_WAIT=2 SCRAPER_DEEP_MAX_WAIT=4
C:/Users/guerr/Documents/DropTools/venv/Scripts/python.exe manage.py unified_product_winner --stage scraper 2>&1 \
  | sed -u -E 's/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/<email-oculto>/g' \
  > "$MSE/raw_data/logs/scraper-deep-$(date +%Y%m%d-%H%M%S).log"
