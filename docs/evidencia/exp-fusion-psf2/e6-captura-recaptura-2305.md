# E6 · Tamaño del catálogo de Dropi por captura–recaptura (actualiza H-280)

- Generado: 2026-09-25 23:06 (hora local) · commit `d3547da` · solo lectura de `raw_data/`
- Comando: `py scripts/exp/capture_recapture.py --raw-dir ../market-saturation-engine/raw_data --boundaries 20260925132000,20260925185100 --out docs/evidencia/exp-fusion-psf2/e6-captura-recaptura-2305.md`
- 242 archivos `deep_s*`; 0 líneas ilegibles. Fronteras de ocasión (UTC): 20260925132000, 20260925185100 y cada vuelta del offset a 0.

## 1. Ocasiones

| ocasión | archivos | primera / última (hora local) | offsets | productos únicos | cuentas |
|---|---:|---|---|---:|---:|
| o0 | 6 | 09-25 08:01 → 09-25 08:17 | 0–1,440 | 1,257 | 692 |
| o1 | 88 | 09-25 08:27 → 09-25 13:49 | 0–104,700 | 75,467 | 5,530 |
| o2 | 148 | 09-25 13:52 → 09-25 23:05 | 104,760–281,400 | 113,231 | 6,390 |

Unión: **154,021** productos, 7,065 cuentas.

## 2. Chapman por pares de ocasiones

| ocasiones | n1 | n2 | m | N̂ productos [IC 95 %] | N̂ cuentas [IC 95 %] |
|---|---:|---:|---:|---:|---:|
| o0 × o1 | 1,257 | 75,467 | 400 | 236,754 [217,702–255,806] | 5,720 [5,646–5,794] |
| o0 × o2 | 1,257 | 113,231 | 578 | 246,019 [231,347–260,692] | 6,493 [6,435–6,551] |
| o1 × o2 | 75,467 | 113,231 | 35,137 | 243,194 [241,650–244,738] | 7,274 [7,239–7,309] |

## 3. Varias ocasiones

- Schnabel sobre 3 ocasiones: **243,143**.
- Frecuencias de captura f_k (k = nº de ocasiones en que se vio): f1 = 118,268, f2 = 35,572, f3 = 181.
- Ocasiones grandes (≥ 10 % de la mayor): o1, o2; f_k: f1 = 118,424, f2 = 35,137.
- Chao M_h con corrección (t − 1)/t sobre las ocasiones grandes (t = 2): **253,340** (cota inferior si hay heterogeneidad). Con t = 2 el modelo con heterogeneidad no es identificable y la cifra solo orienta; con la segunda pasada completa (t = 3) ya discrimina.

## 4. Dentro de cada log (muestreo con reemplazo)

| log | páginas | avistamientos | únicos | repetidos | N̂ ocupación | N̂ Schnabel (últimas 300 páginas) | último offset |
|---|---:|---:|---:|---:|---:|---:|---:|
| `scraper-deep-full-20260925-082332.log` | 1,745 | 90,367 | 75,467 | 14,900 | 243,001 | 242,556 | 104,640 |
| `scraper-deep-full-20260925-135301-resume.log` | 2,943 | 152,400 | 113,184 | 39,216 | 242,785 | 238,605 | 281,520 |

## 5. Cobertura

- Con N̂ = 243,194 (o1×o2): la unión cubre **63.3 %** del catálogo; cuentas: 7,065 de 7,274 (97.1 %).
- Proyección con muestreo con reemplazo: una pasada completa más (r ≈ N avistamientos) llevaría la cobertura a ≈ 87 %; dos, a ≈ 95 %.
- π de un build = listados del universo del build / N̂ (solo los vendibles cargados antes del corte).
