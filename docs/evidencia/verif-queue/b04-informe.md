# Informe del lote `b04` (cola `verif`, build `cv2.5`, top-100)

- Generado: 2026-09-25 23:40 con `py scripts/analysis/verif_queue_report.py --batch-dir docs/evidencia/etiquetas-claude/batches/b04 --build cv2.5 --top 100 --out docs/evidencia/verif-queue/b04-informe.md` (solo lectura).
- Orden de los candidatos: `rank_v2`; identidad `sg-v1`; pares del lote: 362.
- Tiempo: pares `verif:top` posibles de los 109 miembros vendibles en 2.8 s (el kNN de títulos no se repite aquí).

**Estado y base de verificación de los candidatos en el build (antes del lote)**

| estado · base | candidatos |
|---|---:|
| VERIFIED · none | 66 |
| VERIFIED · scorer | 15 |
| PENDING · none | 12 |
| PENDING · scorer | 7 |

**Qué cubre el lote por candidato**

| estado · cobertura | candidatos |
|---|---:|
| VERIFIED · sin pares en el lote | 44 |
| VERIFIED · sin GRAY pendientes; pares REJECT/ACCEPT/texto en el lote | 37 |
| PENDING · todos sus GRAY pendientes en el lote | 18 |
| PENDING · sin GRAY pendientes; pares REJECT/ACCEPT/texto en el lote | 1 |

- Pares GRAY pendientes de otra identidad que tocan a los 100 candidatos: **44**, de ellos 44 en el lote.
- Pares `verif:top` posibles antes de los topes (sin etiqueta): 631; en el lote: 325.

**REJECT de `verif:top`: por qué entraron**

| criterio | pares |
|---|---:|
| título MiniLM ≥ 0.85 (visual < 0.85) | 269 |
| solo título bge ≥ 0.85 | 7 |
| visual ≥ 0.85 | 5 |

**`verif:text`: coseno visual**

| visual | pares |
|---|---:|
| < 0.780 | 31 |
| 0.780–0.850 | 4 |
| sin dato | 2 |

**`verif:top`: coseno visual**

| visual | pares |
|---|---:|
| < 0.780 | 253 |
| 0.780–0.850 | 46 |
| 0.850–0.900 | 9 |
| sin dato | 17 |

**`verif:text`: coseno de título bge**

| título bge | pares |
|---|---:|
| 0.80–0.85 | 31 |
| 0.85–0.90 | 5 |
| 0.90–0.95 | 1 |

**`verif:top`: coseno de título bge**

| título bge | pares |
|---|---:|
| < 0.80 | 293 |
| 0.80–0.85 | 10 |
| 0.85–0.90 | 18 |
| 0.90–0.95 | 3 |
| ≥ 0.95 | 1 |

**`verif:text`: cociente de precios (mín/máx)**

| cociente | pares |
|---|---:|
| < 0.25 | 10 |
| 0.25–0.50 | 10 |
| 0.50–0.80 | 8 |
| ≥ 0.80 | 9 |

**`verif:top`: cociente de precios (mín/máx)**

| cociente | pares |
|---|---:|
| < 0.25 | 68 |
| 0.25–0.50 | 78 |
| 0.50–0.80 | 96 |
| ≥ 0.80 | 83 |

## Por candidato

| rango | clúster | estado | base | GRAY pendientes | en el lote | `verif:top` posibles | `verif:top` | `verif:text` |
|---:|---:|---|---|---:|---:|---:|---:|---:|
| 1 | 362252 | VERIFIED | scorer | 0 | 0 | 2 | 2 | 0 |
| 2 | 366707 | VERIFIED | scorer | 0 | 0 | 20 | 11 | 1 |
| 3 | 368412 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 4 | 368770 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 5 | 369435 | VERIFIED | scorer | 0 | 0 | 5 | 5 | 0 |
| 6 | 370590 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 7 | 370766 | VERIFIED | scorer | 0 | 0 | 0 | 0 | 0 |
| 8 | 378203 | VERIFIED | none | 0 | 0 | 4 | 4 | 2 |
| 9 | 381959 | VERIFIED | none | 0 | 0 | 54 | 7 | 5 |
| 10 | 384341 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 11 | 391127 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 12 | 391816 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 13 | 400766 | VERIFIED | scorer | 0 | 0 | 11 | 11 | 1 |
| 14 | 403644 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 15 | 405664 | VERIFIED | none | 0 | 0 | 1 | 1 | 2 |
| 16 | 408152 | VERIFIED | none | 0 | 0 | 9 | 9 | 0 |
| 17 | 376215 | PENDING | none | 1 | 1 | 1 | 1 | 0 |
| 18 | 368400 | PENDING | none | 1 | 1 | 3 | 3 | 0 |
| 19 | 399802 | PENDING | none | 1 | 1 | 1 | 1 | 0 |
| 20 | 369439 | PENDING | none | 1 | 1 | 9 | 9 | 0 |
| 21 | 369454 | PENDING | none | 1 | 1 | 9 | 9 | 0 |
| 22 | 398927 | PENDING | scorer | 1 | 1 | 5 | 5 | 0 |
| 23 | 424825 | PENDING | scorer | 2 | 2 | 2 | 2 | 0 |
| 24 | 391331 | PENDING | none | 2 | 2 | 2 | 2 | 0 |
| 25 | 411749 | PENDING | none | 3 | 3 | 3 | 3 | 0 |
| 26 | 408138 | PENDING | none | 0 | 0 | 2 | 2 | 1 |
| 27 | 367845 | PENDING | none | 3 | 3 | 3 | 3 | 0 |
| 28 | 361255 | PENDING | scorer | 1 | 1 | 2 | 2 | 1 |
| 29 | 381950 | PENDING | none | 3 | 3 | 4 | 4 | 1 |
| 30 | 377245 | PENDING | scorer | 2 | 2 | 12 | 11 | 1 |
| 31 | 388276 | PENDING | none | 4 | 4 | 5 | 5 | 0 |
| 32 | 407618 | PENDING | scorer | 1 | 1 | 2 | 2 | 0 |
| 33 | 411598 | PENDING | none | 2 | 2 | 2 | 2 | 0 |
| 34 | 389255 | PENDING | scorer | 7 | 7 | 14 | 11 | 1 |
| 35 | 378766 | PENDING | scorer | 8 | 8 | 50 | 12 | 0 |
| 36 | 361148 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 37 | 361288 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 38 | 361425 | VERIFIED | none | 0 | 0 | 34 | 12 | 0 |
| 39 | 361432 | VERIFIED | none | 0 | 0 | 25 | 12 | 0 |
| 40 | 365307 | VERIFIED | scorer | 0 | 0 | 43 | 12 | 0 |
| 41 | 371146 | VERIFIED | none | 0 | 0 | 27 | 12 | 0 |
| 42 | 371741 | VERIFIED | scorer | 0 | 0 | 42 | 7 | 5 |
| 43 | 373243 | VERIFIED | none | 0 | 0 | 6 | 6 | 0 |
| 44 | 373884 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 45 | 375769 | VERIFIED | none | 0 | 0 | 5 | 5 | 0 |
| 46 | 375913 | VERIFIED | scorer | 0 | 0 | 44 | 11 | 1 |
| 47 | 376169 | VERIFIED | scorer | 0 | 0 | 0 | 0 | 0 |
| 48 | 376903 | VERIFIED | scorer | 0 | 0 | 2 | 2 | 0 |
| 49 | 376966 | VERIFIED | scorer | 0 | 0 | 0 | 0 | 0 |
| 50 | 377404 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 51 | 377478 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 52 | 378545 | VERIFIED | none | 0 | 0 | 2 | 2 | 0 |
| 53 | 378604 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 54 | 380027 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 55 | 380275 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 56 | 380475 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 57 | 380639 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 58 | 380699 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 59 | 381313 | VERIFIED | none | 0 | 0 | 1 | 1 | 0 |
| 60 | 382342 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 61 | 382876 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 62 | 384083 | VERIFIED | none | 0 | 0 | 0 | 0 | 1 |
| 63 | 384512 | VERIFIED | scorer | 0 | 0 | 16 | 12 | 0 |
| 64 | 385270 | VERIFIED | none | 0 | 0 | 4 | 4 | 1 |
| 65 | 386495 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 66 | 387372 | VERIFIED | none | 0 | 0 | 19 | 12 | 0 |
| 67 | 387592 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 68 | 388137 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 69 | 388331 | VERIFIED | scorer | 0 | 0 | 54 | 12 | 0 |
| 70 | 388367 | VERIFIED | scorer | 0 | 0 | 0 | 0 | 0 |
| 71 | 388938 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 72 | 389731 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 73 | 390284 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 74 | 390294 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 75 | 391131 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 76 | 391217 | VERIFIED | none | 0 | 0 | 9 | 9 | 0 |
| 77 | 391338 | VERIFIED | none | 0 | 0 | 13 | 12 | 0 |
| 78 | 392435 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 79 | 393484 | VERIFIED | none | 0 | 0 | 1 | 1 | 0 |
| 80 | 393579 | VERIFIED | none | 0 | 0 | 2 | 2 | 0 |
| 81 | 393908 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 82 | 394561 | VERIFIED | none | 0 | 0 | 0 | 0 | 2 |
| 83 | 395435 | VERIFIED | none | 0 | 0 | 7 | 7 | 0 |
| 84 | 395944 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 85 | 396372 | VERIFIED | none | 0 | 0 | 1 | 1 | 1 |
| 86 | 396491 | VERIFIED | none | 0 | 0 | 6 | 6 | 2 |
| 87 | 396499 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 88 | 396502 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 89 | 396563 | VERIFIED | none | 0 | 0 | 2 | 2 | 0 |
| 90 | 396737 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 91 | 396965 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 92 | 397149 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 93 | 397369 | VERIFIED | none | 0 | 0 | 2 | 2 | 0 |
| 94 | 398743 | VERIFIED | none | 0 | 0 | 12 | 10 | 2 |
| 95 | 398793 | VERIFIED | none | 0 | 0 | 3 | 3 | 3 |
| 96 | 399560 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 97 | 399645 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 98 | 399984 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
| 99 | 400114 | VERIFIED | scorer | 0 | 0 | 12 | 9 | 3 |
| 100 | 400586 | VERIFIED | none | 0 | 0 | 0 | 0 | 0 |
