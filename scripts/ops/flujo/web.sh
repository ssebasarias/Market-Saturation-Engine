#!/usr/bin/env bash
# Web de desarrollo en :5187 contra la API :8013.
MSE=C:/Users/guerr/Documents/market-saturation-engine
cd "$MSE/frontend" || exit 1
VITE_API_TARGET=http://localhost:8013 npx vite --port 5187 --strictPort > "$MSE/raw_data/logs/vite-5187.log" 2>&1
