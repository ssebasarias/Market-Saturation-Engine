#!/usr/bin/env bash
# API de desarrollo en :8013 (para la web :5187 y las capturas).
MSE=C:/Users/guerr/Documents/market-saturation-engine
cd "$MSE" || exit 1
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONIOENCODING=utf-8 py manage.py runserver 0.0.0.0:8013 --noreload \
  > "$MSE/raw_data/logs/runserver-8013.log" 2>&1
