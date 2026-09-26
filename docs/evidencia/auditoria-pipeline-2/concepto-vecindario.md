# Auditoría 2 · los vecinos visuales como contexto de «qué es» el producto

- Generado por `py scripts/analysis/auditoria2_concepto.py` el 2026-09-25 22:07 (hora local, UTC-0500).
- BD `mse_dev` (solo lectura: sesión `READ ONLY`), build de clústeres `cv2.5` (foto con corte `2026-09-25T15:00:00-05:00`), identidad `sg-v1`.
- Tablas generadas por script; nada se copió a mano.

## 1. Cobertura y fragmentación del concepto en el universo de `cv2.5`

| medida | valor |
|---|---:|
| listados del universo | 106,964 |
| con ficha de concepto | 18,900 (17.7 %) |
| … con `concept_key` | 17,858 (16.7 %) |
| … de ellas del LLM / propagadas por título / por kNN de título | 15,845 / 1,019 / 2,036 |
| «sin identificar» | 1,042 |
| `concept_key` distintos en el universo | 9,171 |
| … con 1 listado / 2–4 / 5–19 / ≥ 20 | 6,578 / 2,042 / 498 / 53 |
| listados por `concept_key`: mediana / máximo | 1 / 220 |
| dominios distintos / `tipo_objeto` distintos | 25 / 5,191 |

## 2. Propagación por vecinos visuales, dejando uno fuera (referencia: la ficha LLM del propio producto)

Pares con ficha LLM en los dos lados y visual ≥ 0.80: 42,780; se descartan 534 con el mismo `title_core` (re-publicaciones). Productos evaluables: 9,651 de 15,845 fichas LLM del universo (cobertura = cubiertos / fichas LLM). «Tipo» = `tipo_objeto` en minúsculas, comparación exacta.

| visual mínimo | regla | vecinos | cubiertos | cobertura | dominio correcto | tipo correcto | `concept_key` correcto |
|---|---:|---:|---:|---:|---:|---:|---:|
| ≥ 0.80 | más cercano | cualquiera | 9,651 | 60.9 % | 80.0 % | 38.7 % | 18.5 % |
| ≥ 0.80 | más cercano | otros proveedores | 8,659 | 54.6 % | 78.3 % | 33.5 % | 13.8 % |
| ≥ 0.80 | 2 de 3 | cualquiera | 7,261 | 45.8 % | 84.8 % | 34.4 % | 12.7 % |
| ≥ 0.80 | 2 de 3 | otros proveedores | 6,584 | 41.6 % | 84.2 % | 29.8 % | 9.3 % |
| ≥ 0.85 | más cercano | cualquiera | 7,928 | 50.0 % | 80.7 % | 40.2 % | 20.0 % |
| ≥ 0.85 | más cercano | otros proveedores | 6,903 | 43.6 % | 79.4 % | 34.7 % | 15.3 % |
| ≥ 0.85 | 2 de 3 | cualquiera | 5,179 | 32.7 % | 84.8 % | 35.8 % | 14.4 % |
| ≥ 0.85 | 2 de 3 | otros proveedores | 4,645 | 29.3 % | 84.3 % | 31.1 % | 10.9 % |
| ≥ 0.90 | más cercano | cualquiera | 5,664 | 35.7 % | 81.4 % | 41.7 % | 21.9 % |
| ≥ 0.90 | más cercano | otros proveedores | 4,868 | 30.7 % | 80.0 % | 36.0 % | 17.1 % |
| ≥ 0.90 | 2 de 3 | cualquiera | 3,145 | 19.8 % | 85.2 % | 36.6 % | 16.6 % |
| ≥ 0.90 | 2 de 3 | otros proveedores | 2,822 | 17.8 % | 84.5 % | 32.0 % | 11.6 % |
| ≥ 0.93 | más cercano | cualquiera | 4,072 | 25.7 % | 81.6 % | 41.6 % | 23.0 % |
| ≥ 0.93 | más cercano | otros proveedores | 3,549 | 22.4 % | 80.3 % | 36.5 % | 18.1 % |
| ≥ 0.93 | 2 de 3 | cualquiera | 1,873 | 11.8 % | 86.5 % | 37.9 % | 18.3 % |
| ≥ 0.93 | 2 de 3 | otros proveedores | 1,647 | 10.4 % | 85.5 % | 32.8 % | 11.8 % |

Referencia (H-022, vecinos de **título** bge-m3 ≥ 0.92, 2/3 de acuerdo): dominio 89.7 %, concepto 54.5 %, cobertura 9.1 %.

_Tiempo de generación: 27 s._
