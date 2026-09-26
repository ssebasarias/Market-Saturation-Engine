# Auditoría 2 · grafo de ACCEPT de `cv2.5`: componentes, puentes y candidatos

- Generado por `py scripts/analysis/auditoria2_grafo.py` el 2026-09-25 22:44 (hora local, UTC-0500).
- BD `mse_dev` (solo lectura: sesión `READ ONLY`), build de clústeres `cv2.5` (foto con corte `2026-09-25T15:00:00-05:00`), identidad `sg-v1`.
- Tablas generadas por script; nada se copió a mano.

## 1. Componentes conexas del grafo de ACCEPT (lo que haría un cierre transitivo sin control)

166,353 aristas ACCEPT entre proveedores. Una componente con ≥ 3 identidades que contiene un candidato significa que el cierre transitivo lo sacaría de la lista.

| aristas | componentes | mayor | ≥ 50 listados | ≥ 200 | candidatos en componente con ≥ 3 identidades | entregables |
|---|---:|---:|---:|---:|---:|---:|
| todas las ACCEPT | 5,225 | 13,612 | 71 | 11 | 133 | 78 |
| solo alta precisión (sin `VISUAL_TITLE`, `VISUAL_JACCARD`, `TEXT_ONLY`) | 6,284 | 279 | 58 | 3 | 14 | 9 |

## 2. Puentes en las 20 componentes mayores (todas las aristas)

19,056 listados, 114,007 aristas, **2,699 puentes** (aristas cuya eliminación parte la componente).

| motivo | aristas | puentes | % de sus aristas que son puente |
|---|---:|---:|---:|
| VISUAL_TITLE | 71,125 | 1,569 | 2.2 % |
| VISUAL_HIGH | 27,949 | 368 | 1.3 % |
| TITLE_EXACT | 5,550 | 287 | 5.2 % |
| SCORER_ACCEPT | 4,457 | 180 | 4.0 % |
| PHASH | 4,251 | 221 | 5.2 % |
| VISUAL_JACCARD | 364 | 18 | 4.9 % |
| TEXT_ONLY | 286 | 51 | 17.8 % |
| HUMAN_SAME | 20 | 3 | 15.0 % |
| JUDGE_SAME | 5 | 2 | 40.0 % |

_Tiempo de generación: 21 s._
