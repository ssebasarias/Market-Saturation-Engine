# E6 · Tamaño del catálogo de Dropi por captura–recaptura (actualiza H-280)

- Generado: 2026-09-26 00:50 (hora local) · commit `b48e1f5` · solo lectura de `raw_data/`
- Comando: `py scripts/exp/capture_recapture.py --raw-dir ../market-saturation-engine/raw_data --boundaries 20260925132000,20260925185100 --out docs/evidencia/exp-fusion-psf2/e6-captura-recaptura.md`
- 257 archivos `deep_s*`; 0 líneas ilegibles. Fronteras de ocasión (UTC): 20260925132000, 20260925185100 y cada vuelta del offset a 0.

## 1. Ocasiones

| ocasión | archivos | primera / última (hora local) | offsets | productos únicos | cuentas |
|---|---:|---|---|---:|---:|
| o0 | 6 | 09-25 08:01 → 09-25 08:17 | 0–1,440 | 1,257 | 692 |
| o1 | 88 | 09-25 08:27 → 09-25 13:49 | 0–104,700 | 75,467 | 5,530 |
| o2 | 149 | 09-25 13:52 → 09-25 23:05 | 104,760–281,580 | 113,296 | 6,390 |
| o3 | 14 | 09-25 23:09 → 09-26 00:48 | 0–15,720 | 13,212 | 2,612 |

Unión: **158,920** productos, 7,132 cuentas.

## 2. Chapman por pares de ocasiones

| ocasiones | n1 | n2 | m | N̂ productos [IC 95 %] | N̂ cuentas [IC 95 %] |
|---|---:|---:|---:|---:|---:|
| o0 × o1 | 1,257 | 75,467 | 400 | 236,754 [217,702–255,806] | 5,720 [5,646–5,794] |
| o0 × o2 | 1,257 | 113,296 | 578 | 246,161 [231,480–260,841] | 6,493 [6,435–6,551] |
| o0 × o3 | 1,257 | 13,212 | 80 | 205,208 [162,377–248,039] | 3,116 [3,026–3,205] |
| o1 × o2 | 75,467 | 113,296 | 35,156 | 243,202 [241,659–244,745] | 7,274 [7,239–7,309] |
| o1 × o3 | 75,467 | 13,212 | 4,090 | 243,743 [237,709–249,778] | 6,028 [5,976–6,081] |
| o2 × o3 | 113,296 | 13,212 | 6,144 | 243,611 [239,279–247,943] | 6,708 [6,664–6,753] |

## 3. Varias ocasiones

- Schnabel sobre 4 ocasiones: **243,221**.
- Frecuencias de captura f_k (k = nº de ocasiones en que se vio): f1 = 116,735, f2 = 40,067, f3 = 2,109, f4 = 9.
- Ocasiones grandes (≥ 10 % de la mayor): o1, o2, o3; f_k: f1 = 116,907, f2 = 39,678, f3 = 1,904.
- Chao M_h con corrección (t − 1)/t sobre las ocasiones grandes (t = 3): **273,303** (cota inferior si hay heterogeneidad). Supone el mismo esfuerzo en cada ocasión: con ocasiones de tamaños muy distintos (aquí 75,467 / 113,296 / 13,212) f1 queda inflado y la cifra no es fiable; con t = 2 el modelo ni siquiera es identificable. La prueba útil de heterogeneidad es que los Chapman por pares con la ocasión nueva coincidan con el de o1 × o2 (§2).

## 4. Dentro de cada log (muestreo con reemplazo)

| log | páginas | avistamientos | únicos | repetidos | N̂ ocupación | N̂ Schnabel (últimas 300 páginas) | último offset |
|---|---:|---:|---:|---:|---:|---:|---:|
| `scraper-deep-full-20260925-082332.log` | 1,745 | 90,367 | 75,467 | 14,900 | 243,001 | 242,556 | 104,640 |
| `scraper-deep-full-20260925-135301-resume.log` | 2,943 | 152,400 | 113,184 | 39,216 | 242,785 | 238,605 | 281,520 |
| `scraper-deep-pass2-20260925-230629.log` | 2 | 103 | 103 | 0 | inf | nan | 60 |
| `scraper-deep-pass2-20260925-235918-resume.log` | 270 | 14,034 | 13,604 | 430 | 224,313 | 223,619 | 16,260 |

## 5. Cobertura

- Con N̂ = 243,202 (o1×o2): la unión cubre **65.3 %** del catálogo; cuentas: 7,132 de 7,274 (98.0 %).
- Proyección con muestreo con reemplazo: una pasada completa más (r ≈ N avistamientos) llevaría la cobertura a ≈ 87 %; dos, a ≈ 95 %.
- π de un build = listados del universo del build / N̂ (solo los vendibles cargados antes del corte).
