# E6 · Tamaño del catálogo de Dropi por captura–recaptura (actualiza H-280)

- Generado: 2026-10-15 11:54 (hora local) · commit `270800d` · solo lectura de `raw_data/`
- Comando: `py scripts/exp/capture_recapture.py --raw-dir raw_data --boundaries 20260925132000,20260925185100 --out docs/evidencia/refresco-cv2.10/captura-recaptura.md`
- 827 archivos `deep_s*`; 0 líneas ilegibles. Fronteras de ocasión (UTC): 20260925132000, 20260925185100 y cada vuelta del offset a 0.

## 1. Ocasiones

| ocasión | archivos | primera / última (hora local) | offsets | productos únicos | cuentas |
|---|---:|---|---|---:|---:|
| o0 | 6 | 09-25 08:01 → 09-25 08:17 | 0–1,440 | 1,257 | 692 |
| o1 | 88 | 09-25 08:27 → 09-25 13:49 | 0–104,700 | 75,467 | 5,530 |
| o2 | 149 | 09-25 13:52 → 09-25 23:05 | 104,760–281,580 | 113,296 | 6,390 |
| o3 | 237 | 09-25 23:09 → 09-28 07:49 | 0–282,240 | 154,353 | 7,038 |
| o4 | 237 | 09-28 07:53 → 09-30 15:21 | 0–282,180 | 154,651 | 7,065 |
| o5 | 110 | 10-05 12:55 → 10-15 11:15 | 0–131,340 | 91,222 | 5,976 |

Unión: **240,623** productos, 8,087 cuentas.

## 2. Chapman por pares de ocasiones

| ocasiones | n1 | n2 | m | N̂ productos [IC 95 %] | N̂ cuentas [IC 95 %] |
|---|---:|---:|---:|---:|---:|
| o0 × o1 | 1,257 | 75,467 | 400 | 236,754 [217,702–255,806] | 5,720 [5,646–5,794] |
| o0 × o2 | 1,257 | 113,296 | 578 | 246,161 [231,480–260,841] | 6,493 [6,435–6,551] |
| o0 × o3 | 1,257 | 154,353 | 799 | 242,721 [232,605–252,837] | 7,099 [7,053–7,146] |
| o0 × o4 | 1,257 | 154,651 | 807 | 240,781 [230,884–250,679] | 7,127 [7,080–7,174] |
| o0 × o5 | 1,257 | 91,222 | 438 | 261,408 [241,747–281,069] | 6,172 [6,094–6,250] |
| o1 × o2 | 75,467 | 113,296 | 35,156 | 243,202 [241,659–244,745] | 7,274 [7,239–7,309] |
| o1 × o3 | 75,467 | 154,353 | 47,558 | 244,932 [243,819–246,046] | 7,566 [7,538–7,594] |
| o1 × o4 | 75,467 | 154,651 | 47,555 | 245,421 [244,304–246,537] | 7,594 [7,565–7,622] |
| o1 × o5 | 75,467 | 91,222 | 27,143 | 253,625 [251,601–255,648] | 7,115 [7,076–7,153] |
| o2 × o3 | 113,296 | 154,353 | 71,589 | 244,277 [243,482–245,072] | 7,694 [7,671–7,718] |
| o2 × o4 | 113,296 | 154,651 | 71,261 | 245,875 [245,067–246,682] | 7,686 [7,663–7,709] |
| o2 × o5 | 113,296 | 91,222 | 40,620 | 254,431 [252,955–255,907] | 7,416 [7,383–7,449] |
| o3 × o4 | 154,353 | 154,651 | 97,289 | 245,360 [244,789–245,931] | 7,861 [7,841–7,881] |
| o3 × o5 | 154,353 | 91,222 | 55,546 | 253,489 [252,435–254,544] | 7,703 [7,675–7,732] |
| o4 × o5 | 154,651 | 91,222 | 55,623 | 253,627 [252,574–254,681] | 7,676 [7,649–7,703] |

## 3. Varias ocasiones

- Schnabel sobre 6 ocasiones: **247,174**.
- Frecuencias de captura f_k (k = nº de ocasiones en que se vio): f1 = 45,845, f2 = 82,557, f3 = 74,841, f4 = 32,162, f5 = 5,192, f6 = 26.
- Ocasiones grandes (≥ 10 % de la mayor): o1, o2, o3, o4, o5; f_k: f1 = 46,023, f2 = 82,780, f3 = 74,776, f4 = 31,962, f5 = 5,046.
- Chao M_h con corrección (t − 1)/t sobre las ocasiones grandes (t = 5): **250,822** (cota inferior si hay heterogeneidad). Supone el mismo esfuerzo en cada ocasión: con ocasiones de tamaños muy distintos (aquí 75,467 / 113,296 / 154,353 / 154,651 / 91,222) f1 queda inflado y la cifra no es fiable; con t = 2 el modelo ni siquiera es identificable. La prueba útil de heterogeneidad es que los Chapman por pares con la ocasión nueva coincidan con el de o1 × o2 (§2).

## 4. Dentro de cada log (muestreo con reemplazo)

| log | páginas | avistamientos | únicos | repetidos | N̂ ocupación | N̂ Schnabel (últimas 300 páginas) | último offset |
|---|---:|---:|---:|---:|---:|---:|---:|
| `scraper-deep-full-20260925-082332.log` | 1,745 | 90,367 | 75,467 | 14,900 | 243,001 | 242,556 | 104,640 |
| `scraper-deep-full-20260925-135301-resume.log` | 2,943 | 152,400 | 113,184 | 39,216 | 242,785 | 238,605 | 281,520 |
| `scraper-deep-pass2-20260925-230629.log` | 2 | 103 | 103 | 0 | inf | nan | 60 |
| `scraper-deep-pass2-20260925-235918-resume.log` | 827 | 42,972 | 39,310 | 3,662 | 237,592 | 231,475 | 49,680 |
| `scraper-deep-pass2-20260926-064006-resume.log` | 849 | 44,065 | 40,282 | 3,783 | 241,729 | 242,995 | 100,200 |
| `scraper-deep-pass2-20260927-221724-resume.log` | 2,353 | 122,136 | 96,163 | 25,973 | 244,821 | 246,176 | 240,840 |
| `scraper-deep-pass2-20260928-053849-resume.log` | 689 | 35,770 | 33,257 | 2,513 | 242,506 | 235,928 | 282,180 |
| `scraper-deep-pass3-20260928-074953.log` | 1,808 | 93,795 | 77,785 | 16,010 | 242,504 | 245,253 | 108,420 |
| `scraper-deep-pass3b-20260928-141907.log` | 1,585 | 82,177 | 69,786 | 12,391 | 244,356 | 245,535 | 203,520 |
| `scraper-deep-pass3c-20260928-193415.log` | 633 | 32,793 | 30,682 | 2,111 | 243,656 | 236,817 | 241,500 |
| `scraper-deep-pass3d-20260930-125555.log` | 148 | 7,648 | 7,521 | 127 | 227,727 | 226,047 | 249,600 |

## 5. Cobertura

- Con N̂ = 243,202 (o1×o2): la unión cubre **98.9 %** del catálogo; cuentas: 8,087 de 7,274 (111.2 %).
- Proyección con muestreo con reemplazo: una pasada completa más (r ≈ N avistamientos) llevaría la cobertura a ≈ 100 %; dos, a ≈ 100 %.
- π de un build = listados del universo del build / N̂ (solo los vendibles cargados antes del corte).
