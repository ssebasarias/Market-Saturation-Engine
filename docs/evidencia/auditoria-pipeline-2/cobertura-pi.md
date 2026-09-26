# Auditoría 2 · P(S ≤ 2) frente a la cobertura π del scrape

- Generado por `py scripts/analysis/auditoria2_cobertura.py` el 2026-09-25 22:30 (hora local, UTC-0500).
- BD `mse_dev` (solo lectura: sesión `READ ONLY`), build de clústeres `cv2.5` (foto con corte `2026-09-25T15:00:00-05:00`), identidad `sg-v1`.
- Tablas generadas por script; nada se copió a mano.

## 1. Prior reajustado y P(S ≤ 2) por cobertura π

Estrato visual de `cv2.5`: 73,567 clústeres PRODUCT (k = identidades), el mismo conjunto con el que el build ajustó su prior. ρ = 0.88, λ = 0.029883 para el prior (los del build). P(S ≤ 2) de cada elegible (74,106) se recalcula con `stats.posterior_s` y las unidades pendientes guardadas en `breakdown.pending.units` (ρ y λ del propio clúster). `breakdown` guarda como mucho 10 unidades: 20,789 elegibles (3,744 candidatos) tienen más, y para ellos el recálculo es optimista (cota superior de P(S ≤ 2)): los candidatos de la tabla son una **cota superior**.

| π | r | μ | E[S] a priori | P(S ≤ 2 | K̃ = 1) | P(S ≤ 2 | K̃ = 2) | candidatos (FDR 0.10, tope 2α) | top-100 del tester que siguen |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1.00 | 0.160 | 0.304 | 1.30 | 0.999 | 0.930 | 53,057 | 100/100 |
| 0.80 | 0.150 | 0.352 | 1.35 | 0.991 | 0.766 | 50,859 | 100/100 |
| 0.60 | 0.136 | 0.419 | 1.42 | 0.967 | 0.596 | 48,849 | 100/100 |
| 0.45 | 0.122 | 0.493 | 1.49 | 0.933 | 0.468 | 46,093 | 100/100 |
| 0.30 | 0.102 | 0.604 | 1.60 | 0.878 | 0.343 | 0 | 0/100 |

Control π = 1: diferencia con el P(S ≤ 2) guardado en los elegibles con unidades completas: media 1.34e-05, máxima 2.09e-04; candidatos 53,057 frente a 51,298 escritos.

Con π < 1 el prior reajustado sube E[S] (un producto visto una vez tiene más proveedores fuera de la foto) y P(S ≤ 2 | k = 1) baja; la FDR recorta la lista entera, no solo la cola.

## 2. Otras medidas de cobertura

| medida | valor |
|---|---:|
| cobertura de muestra de Chao–Jost sobre los k (incidencias proveedor–producto) | 0.363 |
| Chao1: productos estimados (vistos + no vistos) en el estrato visual | 292,525 (vistos 73,567) |
| proveedores con `products_count` de Dropi (enriquecimiento DropTools) | 3,015 de 7,337 |
| listados activos que tenemos / `products_count`: p10 / p25 / p50 / p75 | 0.13 / 0.32 / 0.51 / 0.69 |
| proveedores con cobertura ≥ 1 / < 0.5 | 12.2 % / 44.1 % |

`products_count` es de un enriquecimiento anterior (mayo–junio) y puede contar productos privados o retirados; sirve de orden de magnitud, no de censo.

_Tiempo de generación: 600 s._
