# Builds de laboratorio frente a `cv2.3`

- Generado: 2026-09-25 09:20 · BD `mse_dev` · 36 s
- Comando: `py scripts/calib_build_compare.py --reference cv2.3 --lab cv2.4-lab-v1,cv2.4-lab --out docs/evidencia/calibracion/builds-lab.md`
- Universo común: 25,904 productos (membresía PRODUCT de `cv2.3` ∩ catálogo activo de hoy, 40,119 listados). Proveedores = `supplier_id` de hoy; «≤ 2» cuenta cuentas, no identidades (H-212).
- Corridas en memoria: `run_build` sin escribir, juez solo de caché, sin familias, **sin etiquetas**. La de `bands-v2` usa `p_ps2-w1` fuera de fold (`scorer-cv-oof.csv`) para los pares etiquetados.

## 1. Particiones PRODUCT (universo común)

| build | etiquetas | clústeres | con ≥ 2 listados | 1 proveedor | 2 proveedores | ≥ 3 proveedores | ≥ 2 listados y ≤ 2 proveedores | pares co-agrupados | … comunes con cv2.3 | clústeres multi de cv2.3 idénticos |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `cv2.3` (publicado) | sin etiquetas (anterior a ellas) | 21,436 | 3,143 | 18,828 | 1,954 | 654 | 2,489 | 6,666 | 6,666 | 3143/3143 |
| réplica `bands-v1` + `ps1` (memoria) | sin etiquetas | 21,436 | 3,143 | 18,828 | 1,954 | 654 | 2,489 | 6,666 | 6,666 | 3143/3143 |
| `bands-v2` sin guarda de variantes (memoria, p fuera de fold) | sin etiquetas | 22,654 | 2,399 | 20,900 | 1,365 | 389 | 2,010 | 4,637 | 3,523 | 1529/3143 |
| `bands-v2` con `VISUAL_TITLE` (memoria, p fuera de fold) | sin etiquetas | 21,935 | 2,817 | 19,651 | 1,698 | 586 | 2,231 | 5,819 | 4,894 | 2222/3143 |
| `bands-v2` + `ps2 · psb-v2` (memoria, p fuera de fold) | sin etiquetas | 22,765 | 2,335 | 21,011 | 1,365 | 389 | 1,946 | 4,416 | 3,391 | 1478/3143 |
| `cv2.4-lab-v1` (persistido) | con etiquetas CLAUDE (circular en los pares etiquetados) | 21,417 | 3,174 | 18,781 | 1,987 | 649 | 2,525 | 6,660 | 6,603 | 3114/3143 |
| `cv2.4-lab` (persistido) | con etiquetas CLAUDE (circular en los pares etiquetados) | 22,726 | 2,371 | 20,931 | 1,408 | 387 | 1,984 | 4,483 | 3,416 | 1475/3143 |

## 2. Pares etiquetados: ¿quedan en el mismo clúster?

Falsos ACCEPT de `cv2.3` = pares DIFFERENT que su banda final aceptó (20); positivos GRAY = SAME/VARIANT que quedaron GRAY (54). «Co-agrupados» = los dos productos en el mismo clúster PRODUCT (una arista ACCEPT no garantiza la fusión: average-linkage). Pares fuera del universo común: 0.

| build | etiquetas | positivos co-agrupados | DIFFERENT co-agrupados | precisión de la co-agrupación | recobrado | falsos ACCEPT de cv2.3 aún juntos | positivos GRAY de cv2.3 ya juntos |
|---|---:|---:|---:|---:|---:|---:|---:|
| `cv2.3` (publicado) | sin etiquetas (anterior a ellas) | 40 | 25 | 40/65 = 61.5 % [49–72] | 40/95 = 42.1 % | 16/20 | 3/54 |
| réplica `bands-v1` + `ps1` (memoria) | sin etiquetas | 40 | 25 | 40/65 = 61.5 % [49–72] | 40/95 = 42.1 % | 16/20 | 3/54 |
| `bands-v2` sin guarda de variantes (memoria, p fuera de fold) | sin etiquetas | 22 | 5 | 22/27 = 81.5 % [63–92] | 22/95 = 23.2 % | 5/20 | 1/54 |
| `bands-v2` con `VISUAL_TITLE` (memoria, p fuera de fold) | sin etiquetas | 31 | 4 | 31/35 = 88.6 % [74–95] | 31/95 = 32.6 % | 4/20 | 1/54 |
| `bands-v2` + `ps2 · psb-v2` (memoria, p fuera de fold) | sin etiquetas | 22 | 1 | 22/23 = 95.7 % [79–99] | 22/95 = 23.2 % | 1/20 | 1/54 |
| `cv2.4-lab-v1` (persistido) | con etiquetas CLAUDE (circular en los pares etiquetados) | 83 | 0 | 83/83 = 100.0 % [96–100] | 83/95 = 87.4 % | 0/20 | 45/54 |
| `cv2.4-lab` (persistido) | con etiquetas CLAUDE (circular en los pares etiquetados) | 82 | 0 | 82/82 = 100.0 % [96–100] | 82/95 = 86.3 % | 0/20 | 44/54 |

## 3. Candidatos a ganador (builds persistidos, `score_winners_v2`)

| build | clústeres puntuados | candidatos | … con 1 proveedor | … con 2 | VERIFIED | PENDING | UNVERIFIED | productos del universo común en candidatos |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `cv2.3` | 21,436 | 16,961 | 16,524 | 437 | 5,777 | 8,483 | 2,701 | 18,132 |
| `cv2.4-lab-v1` | 32,004 | 27,479 | 27,026 | 453 | 5,933 | 8,282 | 13,264 | 18,116 |
| `cv2.4-lab` | 35,147 | 30,454 | 30,204 | 250 | 5,040 | 10,185 | 15,229 | 18,998 |

- `cv2.4-lab-v1` frente a `cv2.3`: productos en candidatos en ambos 18,110; solo en `cv2.3` 22; solo en `cv2.4-lab-v1` 6.
- `cv2.4-lab` frente a `cv2.3`: productos en candidatos en ambos 17,606; solo en `cv2.3` 526; solo en `cv2.4-lab` 1,392.

### 3.1 Top 100 por rank

- `cv2.4-lab-v1`: 108 productos en su top 100; 95 también en el top 100 de `cv2.3` (114).
- `cv2.4-lab`: 112 productos en su top 100; 100 también en el top 100 de `cv2.3` (114).
