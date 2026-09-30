#!/usr/bin/env bash
# Loader daemon de MSE (ciclos de 5 min).
MSE=C:/Users/guerr/Documents/market-saturation-engine
cd "$MSE" || exit 1
RAW_DIR="$MSE/raw_data" PYTHONIOENCODING=utf-8 OPENBLAS_NUM_THREADS=1 py manage.py unified_product_winner --stage loader \
  >> "$MSE/raw_data/logs/loader-daemon-$(date +%Y%m%d).log" 2>&1
