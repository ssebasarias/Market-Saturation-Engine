# E6 · Tamaño del catálogo de Dropi por captura–recaptura (actualiza H-280)

- Generado: 2026-09-28 05:53 (hora local) · commit `b20a64e` · solo lectura de `raw_data/`
- Comando: `py scripts/exp/capture_recapture.py --raw-dir raw_data --boundaries 20260925132000,20260925185100 --out docs/evidencia/refresco-cv2.8/captura-recaptura.md`
- 448 archivos `deep_s*`; 0 líneas ilegibles. Fronteras de ocasión (UTC): 20260925132000, 20260925185100 y cada vuelta del offset a 0.

## 1. Ocasiones

| ocasión | archivos | primera / última (hora local) | offsets | productos únicos | cuentas |
|---|---:|---|---|---:|---:|
| o0 | 6 | 09-25 08:01 → 09-25 08:17 | 0–1,440 | 1,257 | 692 |
| o1 | 88 | 09-25 08:27 → 09-25 13:49 | 0–104,700 | 75,467 | 5,530 |
| o2 | 149 | 09-25 13:52 → 09-25 23:05 | 104,760–281,580 | 113,296 | 6,390 |
| o3 | 205 | 09-25 23:09 → 09-28 05:50 | 0–244,500 | 141,512 | 6,865 |

Unión: **206,383** productos, 7,727 cuentas.

## 2. Chapman por pares de ocasiones

| ocasiones | n1 | n2 | m | N̂ productos [IC 95 %] | N̂ cuentas [IC 95 %] |
|---|---:|---:|---:|---:|---:|
| o0 × o1 | 1,257 | 75,467 | 400 | 236,754 [217,702–255,806] | 5,720 [5,646–5,794] |
| o0 × o2 | 1,257 | 113,296 | 578 | 246,161 [231,480–260,841] | 6,493 [6,435–6,551] |
| o0 × o3 | 1,257 | 141,512 | 741 | 239,923 [228,903–250,943] | 6,945 [6,892–6,998] |
| o1 × o2 | 75,467 | 113,296 | 35,156 | 243,202 [241,659–244,745] | 7,274 [7,239–7,309] |
| o1 × o3 | 75,467 | 141,512 | 43,525 | 245,363 [244,115–246,611] | 7,504 [7,473–7,535] |
| o2 × o3 | 113,296 | 141,512 | 65,681 | 244,099 [243,213–244,985] | 7,637 [7,612–7,662] |

## 3. Varias ocasiones

- Schnabel sobre 4 ocasiones: **244,064**.
- Frecuencias de captura f_k (k = nº de ocasiones en que se vio): f1 = 102,069, f2 = 83,576, f3 = 20,641, f4 = 97.
- Ocasiones grandes (≥ 10 % de la mayor): o1, o2, o3; f_k: f1 = 102,409, f2 = 83,504, f3 = 20,286.
- Chao M_h con corrección (t − 1)/t sobre las ocasiones grandes (t = 3): **248,063** (cota inferior si hay heterogeneidad). Supone el mismo esfuerzo en cada ocasión: con ocasiones de tamaños muy distintos (aquí 75,467 / 113,296 / 141,512) f1 queda inflado y la cifra no es fiable; con t = 2 el modelo ni siquiera es identificable. La prueba útil de heterogeneidad es que los Chapman por pares con la ocasión nueva coincidan con el de o1 × o2 (§2).

## 4. Dentro de cada log (muestreo con reemplazo)

| log | páginas | avistamientos | únicos | repetidos | N̂ ocupación | N̂ Schnabel (últimas 300 páginas) | último offset |
|---|---:|---:|---:|---:|---:|---:|---:|
| `scraper-deep-full-20260925-082332.log` | 1,745 | 90,367 | 75,467 | 14,900 | 243,001 | 242,556 | 104,640 |
| `scraper-deep-full-20260925-135301-resume.log` | 2,943 | 152,400 | 113,184 | 39,216 | 242,785 | 238,605 | 281,520 |
| `scraper-deep-pass2-20260925-230629.log` | 2 | 103 | 103 | 0 | inf | nan | 60 |
| `scraper-deep-pass2-20260925-235918-resume.log` | 827 | 42,972 | 39,310 | 3,662 | 237,592 | 231,475 | 49,680 |
| `scraper-deep-pass2-20260926-064006-resume.log` | 849 | 44,065 | 40,282 | 3,783 | 241,729 | 242,995 | 100,200 |
| `scraper-deep-pass2-20260927-221724-resume.log` | 2,353 | 122,136 | 96,163 | 25,973 | 244,821 | 246,176 | 240,840 |
| `scraper-deep-pass2-20260928-053849-resume.log` | 77 | 3,999 | 3,965 | 34 | 233,842 | 230,650 | 245,460 |

## 5. Cobertura

- Con N̂ = 243,202 (o1×o2): la unión cubre **84.9 %** del catálogo; cuentas: 7,727 de 7,274 (106.2 %).
- Proyección con muestreo con reemplazo: una pasada completa más (r ≈ N avistamientos) llevaría la cobertura a ≈ 94 %; dos, a ≈ 98 %.
- π de un build = listados del universo del build / N̂ (solo los vendibles cargados antes del corte).
