# Benchmark del juez de pares LLM/VLM — 2026-09-24

> Generado por `scripts/judge_benchmark.py report` a partir de `docs/evidencia/judge-benchmark/` (`pairs.csv`, `results.csv`, `listwise.csv`, `runs.json`). **Todas las cifras de este bloque salen del script; nada se etiquetó a mano.** Agente: `agente-juez`, rama `feat/pair-judge`.

## 1. Comandos, entorno y tiempo total

```
py scripts/judge_benchmark.py sample
py scripts/judge_benchmark.py run --configs text:gemma3:4b --no-report
py scripts/judge_benchmark.py run --configs text:qwen3:8b --no-report
py scripts/judge_benchmark.py run --configs vision:qwen2.5vl:7b --groups v080-085,v085-090,v090-095,v095-100 --per-group 10
py scripts/judge_benchmark.py run --configs text:qwen3:8b@pj-v2 --groups titulo_identico_cross,mismo_prov_titulo_distinto,v095-100 --no-report
py scripts/judge_benchmark.py report
```

- Ollama 0.34.4; GPU RTX 4060 Laptop 8 GB; prompt `pj-v1` (pares) y `pjl-v1` (lista); regla de coherencia activa; temperatura 0; `think=false`.
- Tiempo total medido (muestreo + todas las corridas): **108.7 min** (5 tramos en `runs.json`).

| Tramo | Inicio | Duración (min) | Pares/objetivos | Llamadas nuevas | Potencia GPU media (W) |
|---|---|---|---|---|---|
| muestreo | 2026-09-24T23:22:25 | 0.3 | 160 |  |  |
| run `text:gemma3:4b` | 2026-09-24T23:29:12 | 27.5 | 160 | 160 | 55.6 |
| run `text:qwen3:8b` | 2026-09-24T23:56:48 | 44.7 | 160 | 160 | 59.2 |
| run `vision:qwen2.5vl:7b` | 2026-09-25T00:42:30 | 11.2 | 40 | 39 | 57.6 |
| run `text:qwen3:8b@pj-v2` | 2026-09-25T01:07:11 | 24.9 | 65 | 65 | 62.1 |

## 2. Muestra de pares

- Semilla 42; 400 productos al azar entre 19407 con embedding visual; top-10 vecinos exactos (coseno SigLIP). Pares entre proveedores con coseno ≥ 0.80 disponibles: 1859 (por banda: v080-085: 648, v085-090: 565, v090-095: 464, v095-100: 182).
- Etiquetas libres disponibles: titulo_identico_cross: 495, mismo_prov_casi_identico: 3322, mismo_prov_titulo_distinto: 233 (rondas extra de 400 semillas para negativos duros: 0).

| Grupo | Pares | Coseno visual medio (mín–máx) | Coseno texto medio | Ratio de título medio | Ratio de precio > 3 | Se espera |
|---|---|---|---|---|---|---|
| v080-085 | 25 | 0.825 (0.804–0.849) | 0.503 | 0.44 | 2 | — |
| v085-090 | 25 | 0.876 (0.854–0.899) | 0.511 | 0.49 | 1 | — |
| v090-095 | 25 | 0.928 (0.907–0.950) | 0.480 | 0.51 | 3 | — |
| v095-100 | 25 | 0.962 (0.951–0.986) | 0.598 | 0.55 | 1 | — |
| titulo_identico_cross | 20 | 0.909 (0.591–1.000) | 0.724 | 1.00 | 0 | mismo producto |
| mismo_prov_casi_identico | 20 | 0.905 (0.768–1.000) | 0.843 | 0.91 | 0 | mismo producto |
| mismo_prov_titulo_distinto | 20 | 0.858 (0.804–0.969) | 0.720 | 0.33 | 1 | distinto |
| **total** | 160 | | | | | |

## 3. Rendimiento por configuración

Latencias solo de llamadas nuevas con JSON válido (no cacheadas). *Pared* = reloj de pared de la llamada HTTP (incluye cola y recargas si otro proceso usa Ollama); *cómputo* = `prompt_eval + eval` que reporta Ollama (sin carga ni cola). *Recargas* = llamadas con `load_duration` > 1 s. `img_fail` = no se pudo descargar una imagen (no se llama al modelo). Costo por 1.000 pares = cómputo medio × 1.000 (secuencial, una GPU); energía = potencia media de la GPU (nvidia-smi) × ese tiempo (solo la tarjeta).

| Config | Pares | JSON inválido | img_fail | error | Pared media (s) | Pared p90 | Cómputo medio (s) | Cómputo p50 | Cómputo p90 | Recargas | Tokens salida | Tokens entrada | Regla aplicada | GPU h / 1.000 pares | kWh / 1.000 pares |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `text:gemma3:4b` | 160 | 0 (0.0 %) | 0 | 0 | 10.31 | 13.12 | 9.13 | 9.08 | 11.29 | 0 | 351 | 1193 | 99 (61.9 %) | 2.54 | 0.141 |
| `text:qwen3:8b` | 160 | 0 (0.0 %) | 0 | 0 | 16.76 | 21.50 | 13.35 | 12.19 | 18.35 | 1 | 380 | 1330 | 4 (2.5 %) | 3.71 | 0.220 |
| `vision:qwen2.5vl:7b` | 40 | 0 (0.0 %) | 1 | 0 | 17.21 | 17.91 | 16.72 | 16.75 | 17.66 | 1 | 403 | 3539 | 9 (23.1 %) | 4.64 | 0.268 |
| `text:qwen3:8b@pj-v2` | 65 | 0 (0.0 %) | 0 | 0 | 22.96 | 53.07 | 12.57 | 12.51 | 13.82 | 0 | 400 | 1520 | 1 (1.5 %) | 3.49 | 0.217 |

## 4. Veredictos por banda y grupo

% «mismo producto» (SAME o VARIANT) sobre veredictos válidos; entre paréntesis, el mismo porcentaje sin la regla de coherencia (decisión cruda del modelo).

| Grupo | `text:gemma3:4b` | `text:qwen3:8b` | `vision:qwen2.5vl:7b` | `text:qwen3:8b@pj-v2` |
|---|---|---|---|---|
| v080-085 | 0.0 % (64.0 %) n=25 | 4.0 % (4.0 %) n=25 | 0.0 % (20.0 %) n=10 | n/d (n/d) n=0 |
| v085-090 | 0.0 % (64.0 %) n=25 | 0.0 % (0.0 %) n=25 | 0.0 % (30.0 %) n=10 | n/d (n/d) n=0 |
| v090-095 | 4.0 % (80.0 %) n=25 | 0.0 % (0.0 %) n=25 | 0.0 % (30.0 %) n=10 | n/d (n/d) n=0 |
| v095-100 | 24.0 % (88.0 %) n=25 | 20.0 % (20.0 %) n=25 | 11.1 % (22.2 %) n=9 | 40.0 % (40.0 %) n=25 |
| titulo_identico_cross | 65.0 % (95.0 %) n=20 | 60.0 % (70.0 %) n=20 | n/d (n/d) n=0 | 70.0 % (70.0 %) n=20 |
| mismo_prov_casi_identico | 5.0 % (75.0 %) n=20 | 15.0 % (20.0 %) n=20 | n/d (n/d) n=0 | n/d (n/d) n=0 |
| mismo_prov_titulo_distinto | 5.0 % (65.0 %) n=20 | 5.0 % (10.0 %) n=20 | n/d (n/d) n=0 | 10.0 % (10.0 %) n=20 |

**`text:gemma3:4b`** — conteo por relación final (SAME / VARIANT / DIFFERENT_MODEL / DIFFERENT / UNSURE; fallos aparte)

| Grupo | SAME | VARIANT | DIFFERENT_MODEL | DIFFERENT | UNSURE | fallos |
|---|---|---|---|---|---|---|
| v080-085 | 0 | 0 | 21 | 4 | 0 | 0 |
| v085-090 | 0 | 0 | 24 | 1 | 0 | 0 |
| v090-095 | 1 | 0 | 22 | 2 | 0 | 0 |
| v095-100 | 6 | 0 | 18 | 1 | 0 | 0 |
| titulo_identico_cross | 13 | 0 | 6 | 1 | 0 | 0 |
| mismo_prov_casi_identico | 1 | 0 | 19 | 0 | 0 | 0 |
| mismo_prov_titulo_distinto | 1 | 0 | 18 | 1 | 0 | 0 |

**`text:qwen3:8b`** — conteo por relación final (SAME / VARIANT / DIFFERENT_MODEL / DIFFERENT / UNSURE; fallos aparte)

| Grupo | SAME | VARIANT | DIFFERENT_MODEL | DIFFERENT | UNSURE | fallos |
|---|---|---|---|---|---|---|
| v080-085 | 1 | 0 | 16 | 8 | 0 | 0 |
| v085-090 | 0 | 0 | 22 | 3 | 0 | 0 |
| v090-095 | 0 | 0 | 23 | 2 | 0 | 0 |
| v095-100 | 3 | 2 | 16 | 4 | 0 | 0 |
| titulo_identico_cross | 12 | 0 | 8 | 0 | 0 | 0 |
| mismo_prov_casi_identico | 0 | 3 | 16 | 1 | 0 | 0 |
| mismo_prov_titulo_distinto | 1 | 0 | 17 | 2 | 0 | 0 |

**`vision:qwen2.5vl:7b`** — conteo por relación final (SAME / VARIANT / DIFFERENT_MODEL / DIFFERENT / UNSURE; fallos aparte)

| Grupo | SAME | VARIANT | DIFFERENT_MODEL | DIFFERENT | UNSURE | fallos |
|---|---|---|---|---|---|---|
| v080-085 | 0 | 0 | 3 | 7 | 0 | 0 |
| v085-090 | 0 | 0 | 8 | 2 | 0 | 0 |
| v090-095 | 0 | 0 | 5 | 5 | 0 | 0 |
| v095-100 | 1 | 0 | 6 | 2 | 0 | 1 |

**`text:qwen3:8b@pj-v2`** — conteo por relación final (SAME / VARIANT / DIFFERENT_MODEL / DIFFERENT / UNSURE; fallos aparte)

| Grupo | SAME | VARIANT | DIFFERENT_MODEL | DIFFERENT | UNSURE | fallos |
|---|---|---|---|---|---|---|
| v095-100 | 1 | 9 | 9 | 5 | 1 | 0 |
| titulo_identico_cross | 12 | 2 | 5 | 0 | 1 | 0 |
| mismo_prov_titulo_distinto | 1 | 1 | 14 | 4 | 0 | 0 |

## 5. Acuerdo entre configuraciones (kappa de Cohen)

Binario «mismo producto» sobre los pares con veredicto válido en ambas configuraciones. Celda: κ final / κ sin regla / % de acuerdo final / n.

| | `text:gemma3:4b` | `text:qwen3:8b` | `vision:qwen2.5vl:7b` | `text:qwen3:8b@pj-v2` |
|---|---|---|---|---|
| `text:gemma3:4b` | — | 0.53 / 0.12 / 88.8 % / 160 | -0.03 / -0.15 / 94.9 % / 39 | 0.53 / 0.18 / 78.5 % / 65 |
| `text:qwen3:8b` | 0.53 / 0.12 / 88.8 % / 160 | — | 0.00 / 0.00 / 97.4 % / 39 | 0.59 / 0.64 / 81.5 % / 65 |
| `vision:qwen2.5vl:7b` | -0.03 / -0.15 / 94.9 % / 39 | 0.00 / 0.00 / 97.4 % / 39 | — | -0.22 / -0.42 / 44.4 % / 9 |
| `text:qwen3:8b@pj-v2` | 0.53 / 0.18 / 78.5 % / 65 | 0.59 / 0.64 / 81.5 % / 65 | -0.22 / -0.42 / 44.4 % / 9 | — |

Acuerdo de TODAS las configuraciones (binario, pares con veredicto válido en todas):

| Grupo | Pares | Todas de acuerdo | Mayoría «mismo» |
|---|---|---|---|
| v080-085 | 10 | 10 (100.0 %) | 0 (0.0 %) |
| v085-090 | 10 | 10 (100.0 %) | 0 (0.0 %) |
| v090-095 | 10 | 10 (100.0 %) | 0 (0.0 %) |
| v095-100 | 9 | 7 (77.8 %) | 0 (0.0 %) |
| total | 39 | 37 (94.9 %) | 0 (0.0 %) |

## 6. Acuerdo con las etiquetas libres

% de veredictos válidos que coinciden con lo esperado (final / sin regla). `titulo_identico_cross` y `mismo_prov_casi_identico` esperan «mismo producto»; `mismo_prov_titulo_distinto` espera «distinto».

| Grupo (esperado) | `text:gemma3:4b` | `text:qwen3:8b` | `vision:qwen2.5vl:7b` | `text:qwen3:8b@pj-v2` |
|---|---|---|---|---|
| titulo_identico_cross (mismo) | 65.0 % / 95.0 % (UNSURE 0, n=20) | 60.0 % / 70.0 % (UNSURE 0, n=20) | n/d / n/d (UNSURE 0, n=0) | 70.0 % / 70.0 % (UNSURE 1, n=20) |
| mismo_prov_casi_identico (mismo) | 5.0 % / 75.0 % (UNSURE 0, n=20) | 15.0 % / 20.0 % (UNSURE 0, n=20) | n/d / n/d (UNSURE 0, n=0) | n/d / n/d (UNSURE 0, n=0) |
| mismo_prov_titulo_distinto (distinto) | 95.0 % / 35.0 % (UNSURE 0, n=20) | 95.0 % / 90.0 % (UNSURE 0, n=20) | n/d / n/d (UNSURE 0, n=0) | 90.0 % / 90.0 % (UNSURE 0, n=20) |

## 7. Regla de coherencia: cuándo cambió la decisión

| Config | Aplicada | Motivos más frecuentes |
|---|---|---|
| `text:gemma3:4b` | 99 | comparación: mismo_modelo, misma_capacidad (50); comparación: mismo_modelo (33); comparación: mismo_modelo, misma_capacidad, combo_vs_suelto (8) |
| `text:qwen3:8b` | 4 | comparación: combo_vs_suelto (2); comparación: mismo_modelo (2) |
| `vision:qwen2.5vl:7b` | 9 | comparación: mismo_modelo (7); comparación: mismo_modelo, misma_capacidad (2) |
| `text:qwen3:8b@pj-v2` | 1 | sin conflicto concreto → UNSURE (1) |

Distribución de la lista de comprobación (`comparacion`) por configuración, % de veredictos válidos (si / no / desconocido). Una columna casi siempre en «no» indica que el modelo no usa el campo con sentido y la regla que depende de él no es fiable para ese modelo.

| Config | mismo_tipo | misma_funcion | mismo_modelo | misma_capacidad | combo_vs_suelto | solo_variantes |
|---|---|---|---|---|---|---|
| `text:gemma3:4b` | 98.1 % / 1.9 % / 0.0 % | 95.6 % / 4.4 % / 0.0 % | 8.1 % / 85.0 % / 6.9 % | 20.6 % / 49.4 % / 30.0 % | 10.6 % / 89.4 % / 0.0 % | 16.9 % / 76.9 % / 6.2 % |
| `text:qwen3:8b` | 89.4 % / 8.1 % / 2.5 % | 87.5 % / 12.5 % / 0.0 % | 5.6 % / 43.1 % / 51.2 % | 11.2 % / 21.9 % / 66.9 % | 15.0 % / 85.0 % / 0.0 % | 4.4 % / 95.6 % / 0.0 % |
| `vision:qwen2.5vl:7b` | 59.0 % / 41.0 % / 0.0 % | 59.0 % / 41.0 % / 0.0 % | 2.6 % / 97.4 % / 0.0 % | 28.2 % / 71.8 % / 0.0 % | 0.0 % / 100.0 % / 0.0 % | 10.3 % / 89.7 % / 0.0 % |
| `text:qwen3:8b@pj-v2` | 92.3 % / 4.6 % / 3.1 % | 92.3 % / 7.7 % / 0.0 % | 12.3 % / 73.8 % / 13.8 % | 21.5 % / 23.1 % / 55.4 % | 58.5 % / 41.5 % / 0.0 % | 0.0 % / 0.0 % / 0.0 % |

«UNSURE encubierto»: veredictos cuyo razonamiento admite falta de información (regex: «no hay suficiente», «información insuficiente», «no se puede determinar/confirmar»…) pero cuya relación NO es UNSURE.

| Config | Veredictos válidos | Razonamiento «sin información» | …con DIFFERENT_MODEL/DIFFERENT | …con SAME/VARIANT | UNSURE emitidos |
|---|---|---|---|---|---|
| `text:gemma3:4b` | 160 | 5 | 5 | 0 | 0 |
| `text:qwen3:8b` | 160 | 45 | 40 | 5 | 0 |
| `vision:qwen2.5vl:7b` | 39 | 3 | 3 | 0 | 0 |
| `text:qwen3:8b@pj-v2` | 65 | 1 | 0 | 0 | 2 |

Políticas alternativas calculadas **offline** con la decisión cruda y la comparación guardadas (no hace falta re-ejecutar el modelo): *cruda* = sin regla; *completa* = regla `pj-v1` (tipo/función → DIFFERENT; modelo/capacidad/combo → DIFFERENT_MODEL); *ligera* = solo tipo o función en «no». Celda: % «mismo» en bandas 0.80–0.95 / en banda 0.95–1.0 / acuerdo con etiquetas libres (3 grupos juntos).

| Config | cruda | completa | ligera |
|---|---|---|---|
| `text:gemma3:4b` | 69.3 % / 88.0 % / 68.3 % | 1.3 % / 24.0 % / 55.0 % | 69.3 % / 88.0 % / 68.3 % |
| `text:qwen3:8b` | 1.3 % / 20.0 % / 60.0 % | 1.3 % / 20.0 % / 56.7 % | 1.3 % / 20.0 % / 60.0 % |
| `vision:qwen2.5vl:7b` | 26.7 % / 22.2 % / n/d | 0.0 % / 11.1 % / n/d | 26.7 % / 22.2 % / n/d |
| `text:qwen3:8b@pj-v2` | n/d / 40.0 % / 80.0 % | n/d / 40.0 % / 80.0 % | n/d / 40.0 % / 80.0 % |

## 8b. Comparación de versiones de prompt (mismo modelo, mismos pares)

Solo los pares juzgados por la versión nueva. Objetivos (orquestador, D-015): «mismo» ≥ 90 % en `titulo_identico_cross` y ≤ 10 % en `mismo_prov_titulo_distinto`. Celda: % «mismo» · % UNSURE · n.

**`text:qwen3:8b` (`pj-v1` por defecto = `pj-v1`) frente a `text:qwen3:8b@pj-v2`**

| Grupo | `text:qwen3:8b` | `text:qwen3:8b@pj-v2` |
|---|---|---|
| titulo_identico_cross | 60.0 % · 0.0 % · n=20 | 70.0 % · 5.0 % · n=20 |
| mismo_prov_titulo_distinto | 5.0 % · 0.0 % · n=20 | 10.0 % · 0.0 % · n=20 |
| v095-100 | 20.0 % · 0.0 % · n=25 | 40.0 % · 4.0 % · n=25 |
- `text:qwen3:8b`: cómputo medio 11.77 s/par (p90 12.91), pared 14.21 s; UNSURE total 0/65; **objetivos NO cumplidos** (título idéntico 60.0 % ≥ 90 %; negativos duros 5.0 % ≤ 10 %).
- `text:qwen3:8b@pj-v2`: cómputo medio 12.57 s/par (p90 13.82), pared 22.96 s; UNSURE total 2/65; **objetivos NO cumplidos** (título idéntico 70.0 % ≥ 90 %; negativos duros 10.0 % ≤ 10 %).

Conflictos no concretos en `text:qwen3:8b@pj-v2`: 4 de 37 veredictos DIFFERENT_* nombran un campo de la lista o un dato que solo aparece en una publicación (p. ej. «X vs no mencionado»). Una regla más estricta los pasaría a UNSURE; no cambia el % «mismo».

## 9. Desacuerdos para revisión humana (15)

Pares donde las configuraciones no coinciden en «mismo producto», repartidos entre grupos (ronda por grupo; dentro de cada grupo, primero los más divididos). Imágenes: URL del CDN de la foto principal.

Total de pares con desacuerdo: 2 de 39.

**1. `v095-100-017`** (v095-100, coseno visual 0.9653, texto 0.5579, ratio de precio 1.211)
- A `658799` (proveedor 162214, $95000): Hidrolavadora Inalámbrica 48v — https://d39ru7awumhhs2.cloudfront.net/colombia/products/658799/170818478118a89dfdc07-_variedades_tv_calle_14-slf4k93qhu-rsyqfi7x6p.png
- B `833711` (proveedor 111667, $115000): COMB COMPRESORAIRECARRO Y HIDROLAVADORA — https://d39ru7awumhhs2.cloudfront.net/colombia/products/833711/17150197631.jpg
- Veredictos: `text:gemma3:4b` → DIFFERENT_MODEL (0.80); `text:qwen3:8b` → DIFFERENT (1.00); `vision:qwen2.5vl:7b` → SAME (0.95)

**2. `v095-100-009`** (v095-100, coseno visual 0.9566, texto 0.6341, ratio de precio 1.3)
- A `1158347` (proveedor 308761, $10000): Rodillera Deportiva Doble Presion — https://d39ru7awumhhs2.cloudfront.net/colombia/products/1158347/17253814210U28PM2jjMZtZdIN0GoroQ==.jpg
- B `1366036` (proveedor 322280, $13000): Rodillera Ajustable Deportiva Elástica — https://d39ru7awumhhs2.cloudfront.net/colombia/products/1366036/1729286765RODILLERA VERDE 2.jpg
- Veredictos: `text:gemma3:4b` → SAME (0.90); `text:qwen3:8b` → DIFFERENT_MODEL (0.80); `vision:qwen2.5vl:7b` → DIFFERENT_MODEL (0.70)

<!-- FIN DEL REPORTE AUTOMÁTICO: lo que sigue se escribe a mano y se conserva al regenerar -->

## 10. Interpretación (escrita a mano; las cifras citadas salen de las tablas de arriba)

**Qué se midió y qué no.** No hay gold set humano, así que el benchmark mide coherencia, acuerdo, sesgos y costo, no exactitud. Las etiquetas libres son ruidosas:
- título idéntico entre proveedores ≠ siempre el mismo producto;
- «mismo proveedor + título casi idéntico» mezcla variantes (pantalón S/XL) con modelos distintos (Curren 8482/8490), así que es una etiqueta débil (H-095).

Por instrucción del orquestador (liberar la GPU), el modo visión se midió solo en **40 pares (10 por banda visual, 39 válidos)** y sin los grupos de etiquetas libres. gemma3:4b en visión y el modo lista **no se midieron**.

1. **Formato: resuelto.** 0 JSON inválidos en 359 juicios con modelo (§3). El esquema en `format` fija el orden «atributos → comparación → razonamiento → decisión» y los `maxLength` acotan la salida (351–403 tokens).
2. **Sesgo: todas las configuraciones de `pj-v1` se inclinan a «distinto».**
   - Nadie emitió `UNSURE` en 359 veredictos.
   - qwen3:8b dijo DIFFERENT_MODEL/DIFFERENT en 40 veredictos cuyo propio razonamiento admite falta de información (§7, «UNSURE encubierto»).
   - Causa: la regla 2 («título genérico… responde UNSURE o DIFFERENT_MODEL») y títulos de Dropi casi nunca traen número de modelo. Para detectar ganadores es el error caro (H-018): un «no» del juez fabrica un ganador por fragmentación.
3. **gemma3:4b no sirve como juez.**
   - Sin regla, es liberal: 64–88 % «mismo» en todas las bandas y 65 % en los negativos duros del mismo proveedor.
   - Su lista de comprobación colapsa (`mismo_modelo` «no» en el 85 %), así que la regla completa lo vuelve todo «distinto» (§4, §7).
4. **qwen3:8b es el juez de texto más coherente, pero conservador.**
   - Acierta el 95 % de los negativos duros (mismo proveedor, título distinto).
   - Reconoce como «mismo» el 60 % de los pares con título idéntico entre proveedores.
   - Da 0–4 % «mismo» en las bandas 0.80–0.95 y 20 % en la banda ≥ 0.95.
   - Casi no depende de la regla de coherencia: la cambió 4 veces en 160.
5. **qwen2.5vl:7b (visión) no aportó discriminación con `pj-v1`.**
   - 0 % «mismo» en 0.80–0.95 y 11 % en ≥ 0.95 (con regla; 20–30 % crudo). Su lista de comprobación también colapsa (`mismo_modelo` «no» en el 97 %, `mismo_tipo` «no» en el 41 %). κ ≈ 0 frente a los jueces de texto, porque casi todo es «distinto».
   - Además dijo SAME a «Hidrolavadora inalámbrica 48 V» frente a «Combo compresor + hidrolavadora», lo que viola la regla del combo.
   - Es la configuración más cara: 16.72 s de cómputo por par, con 3,539 tokens de entrada por las dos imágenes.
6. **Banda ≥ 0.95: el juez de texto no ve la evidencia que creó el candidato.**
   - Es la banda con más desacuerdo entre configuraciones (77.8 % de pares con las 3 de acuerdo, frente a 100 % en las bandas bajas; §5) y la que más «mismo» recibe en texto (20–24 %).
   - No todos sus pares son el mismo producto: «Bolso manos libres mini morral» vs «Bolso antirrobo» es un falso candidato de SigLIP. El juez sí aporta aquí, pero necesita saber que las fotos son casi idénticas (D-083).
7. **Regla de coherencia.**
   - La versión «ligera» (solo tipo/función) no cambió ningún veredicto crudo en ninguna configuración.
   - La «completa» depende de `mismo_modelo` y `misma_capacidad`, que los modelos de 4–8B no usan con sentido.
   - Propuesta: modo ligero en `pj-v2` (D-082).

## 11. Recomendación (propuesta para el orquestador)

**Modelo y modo por banda de coseno visual SigLIP entre proveedores distintos**, con `pj-v1` tal cual hasta validar `pj-v2`:

| Banda / caso | Qué hacer | Por qué (evidencia) |
|---|---|---|
| ≥ 0.95 | **No usar un «distinto» del juez para rechazar.** Aceptar primero por evidencia determinista (pHash casi idéntico, `title_core` idéntico). El resto va a qwen3:8b texto con `pj-v2` (coseno visual como dato). Un DIFFERENT_* sin conflicto concreto cuenta como UNSURE. | §4: 76–89 % «distinto» aun con fotos casi idénticas; §7: «UNSURE encubierto» |
| 0.90–0.95 y 0.85–0.90 | Zona gris real: **qwen3:8b texto** como juez. Para contar saturación (precisión) su «distinto» vale; para verificar ganadores (recall) solo cuenta como rechazo con un conflicto concreto (modelo, capacidad, combo, tipo). | §4–§6: 95 % en negativos duros; 0–4 % «mismo» en estas bandas |
| 0.80–0.85 | **Sin juez por defecto** (rechazo), salvo señales de texto fuertes (`title_core` idéntico, coseno de texto alto): entonces qwen3:8b texto. | §4: 96–100 % «distinto» en las 3 configuraciones |
| Candidatos a ganador (≤ 2 proveedores) | Consenso **qwen3:8b texto + qwen2.5vl:7b visión** con `pj-v2`; los desacuerdos van a la hoja de revisión humana. Evaluar `qwen3-vl:8b` como VLM alternativo. | §5: κ < 0.7 (research 02 §3 pide ≥ 0.7); D-085 |
| gemma3:4b | Solo extracción masiva o pre-filtro; **nunca decide un match**. | §4, §7 (H-091) |

**Costo por 1.000 pares** (cómputo según Ollama, secuencial, RTX 4060; energía solo de la tarjeta, potencia media medida con nvidia-smi):

| Configuración | GPU·h / 1.000 pares | kWh / 1.000 pares | Pares por noche de 8 h |
|---|---|---|---|
| gemma3:4b texto | 2.54 | 0.141 | ≈ 3,150 |
| **qwen3:8b texto (recomendado)** | **3.71** | **0.220** | ≈ 2,150 |
| qwen2.5vl:7b visión (n = 39) | 4.64 | 0.268 | ≈ 1,720 |
| Consenso qwen3 texto + qwen2.5vl visión | 8.35 | 0.488 | ≈ 960 |

(Pares por noche = 8 × 3,600 s / cómputo medio por par; con otros agentes en Ollama el tiempo de pared fue un 3–26 % mayor según la corrida, §3.)

**Versión de prompt propuesta:**
- mantener `pj-v1` / `pjl-v1` para lo ya cacheado (359 veredictos en `pair_judgments` de mse_dev);
- la siguiente versión es **`pj-v2`** (D-083): la duda va a UNSURE; DIFFERENT_* exige un conflicto concreto; el coseno visual y el pHash entran como «datos calculados»; regla de coherencia ligera; sin `solo_variantes`;
- validar `pj-v2` con la hoja de revisión humana (los 15 desacuerdos de §9 son la semilla) antes de usarlo para rechazar pares.

## 12. Limitaciones

- Sin etiquetas humanas: ninguna cifra es exactitud. El «% mismo» por banda y el acuerdo con etiquetas libres son indicios de sesgo, no de error.
- Visión con muestra chica (39 pares válidos, solo bandas visuales): no alcanza para comparar por grupo ni para un κ informativo (casi todo «distinto»).
- No se midieron gemma3:4b en visión ni el modo lista (`judge_listwise` está implementado y probado con el LLM simulado).
- Las latencias de pared incluyen contención con otros agentes (concept-v2 usó qwen3:8b en paralelo); por eso el costo se calcula con `compute_s`.
- Tiempo total medido: 83.8 min (§1), más ~4 min de un primer lanzamiento descartado al endurecer los límites de la gramática (sus veredictos se borraron de la caché).

## 13. Pruebas

```
$ py -m pytest -q
86 passed, 3 warnings in 1.48s
```

(Las 3 advertencias son `RemovedInDjango60Warning` de `saturation_engine/models/eval.py`, código previo a esta rama.)

## 14. Segunda tarea: prompt `pj-v2` frente a `pj-v1` (qwen3:8b texto, 65 pares)

Pedido del orquestador (D-015 §4): implementar `pj-v2` (D-083) y medirlo con qwen3:8b en texto sobre 65 pares:
- los 20 pares de título idéntico entre proveedores;
- los 20 negativos duros del mismo proveedor;
- los 25 de la banda ≥ 0.95.

`pj-v1` se leyó de la caché (mismos pares, misma corrida del §3). Comando:

```
OLLAMA_KEEP_ALIVE=1m py scripts/judge_benchmark.py run --configs "text:qwen3:8b@pj-v2" --groups titulo_identico_cross,mismo_prov_titulo_distinto,v095-100 --no-report
py scripts/judge_benchmark.py report
```

Resultado (tabla completa en §8b; «mismo» = SAME o VARIANT):

| Grupo (objetivo) | `pj-v1` | `pj-v2` |
|---|---|---|
| Título idéntico entre proveedores (≥ 90 % «mismo») | 60 % | **70 %** ✗ |
| Negativos duros del mismo proveedor (≤ 10 % «mismo») | 5 % | **10 %** ✓ (en el límite) |
| Banda ≥ 0.95 (sin objetivo) | 20 % | 40 % |
| UNSURE (65 pares) | 0 | 2 |
| Cómputo medio por par (p90) | 11.77 s (12.91) | 12.57 s (13.82) |

- **`pj-v2` no cumple ambos objetivos, así que `pj-v1` sigue siendo la versión por defecto** (`JUDGE_PROMPT_VERSION`,
  D-089).
- Mejora el recall donde importa: duplica el «mismo» en ≥ 0.95 y sube 10 puntos en título idéntico, con 6.8 % más de
  cómputo. Se queda lejos del 90 %.
- **Por qué falla:** qwen3:8b sigue declarando DIFFERENT_MODEL con «conflictos» que no son concretos. De los 6 pares de título
  idéntico que no salen «mismo»:
  - 4 citan datos presentes en una sola publicación o campos genéricos («Vibento vs. desconocido», «capacidad 420 ml vs
    desconocido», «medidas y peso», «capacidad, material, variante»);
  - 1 sale UNSURE (máquina mini donas, ratio de precio 1.8);
  - 1 («Shilajit… Promo X2und», coseno visual 0.59) cita «variante, es_combo».

  En toda la corrida, 4 de 37 DIFFERENT_* tienen un conflicto que el filtro del §8b marca como no concreto. Endurecer
  ese filtro pasaría esos casos a UNSURE (dejarían de ser rechazos), pero no a «mismo»: el objetivo de 90 % no se alcanza
  con post-proceso.
- **Tiempo de pared:** 22.96 s/par, casi el doble del cómputo, porque la GPU estaba compartida con concept-v2 y cluster-v2. La
  corrida duró 24.9 min.
- **Consecuencia práctica (coherente con D-015):** un DIFFERENT_* de cualquiera de las dos versiones solo rechaza con un
  conflicto concreto y confianza alta. `pj-v2` es preferible cuando se quiere recall (verificación de ganadores),
  siempre llamándolo de forma explícita con `prompt_version="pj-v2"`.
