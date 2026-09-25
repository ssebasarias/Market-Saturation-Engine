# Evidencia — Ganadores v2 (build `cv2.1-nj`)

- Generado: 2026-09-25 01:55 (hora local) por `py scripts/winners_report.py --build cv2.1-nj --out docs/evidencia/2026-09-25-winners-v2-nj.md`. Agente: `agente-ganadores`, rama `feat/winners-v2`.
- Modelo y fórmulas: [`docs/winners-v2.md`](../winners-v2.md); decisiones D-070…D-079 y hallazgos H-070…H-079 en `docs/bitacora/`.
- **Procedencia de las cifras:** las secciones 0–9 (y 10, si existe) son la salida literal de este script (SQL sobre `mse_dev` + el modelo de `saturation_engine/services/winners_v2`). Nada está escrito a mano; la sección final («Lectura») sí, desde `docs/evidencia/winners-v2-notas-nj.md`.

## 0. Corrida

| concepto | valor |
|---|---|
| clústeres PRODUCT | 21,470 |
| con ≥ 1 proveedor vendible | 21,470 |
| con 1–2 proveedores (regla ingenua) | 20,824 |
| elegibles (1–2 prov., no REJECTED, listados suficientes) | 20,786 |
| candidatos v2 (α = 0.1, π = 1.0) | 13,742 |
| FDR bayesiana esperada del conjunto | 0.0364 |
| estados | PENDING 13,218, UNVERIFIED 3,617, VERIFIED 4,635 |
| fuente de pares | pair_decisions (cv2.1-nj) |
| λ (intrusos por clúster) | 0.0213 |
| `winners_v2` persistidos para el build | 21,470 filas, 13,742 candidatos (coincide) |
| tiempo carga / puntuación | 26.6 s / 8.6 s |
| parámetros `q` | q fijada a la de la corrida persistida de `score_winners_v2` |

## 1. Prior empírico-Bayes de S (número real de proveedores)

Forma: `S = 1 + Y`, `Y ~ BinNeg(r, μ)` (mezcla Gamma–Poisson, research 04 §2.2). Ajuste por **máxima verosimilitud marginal** sobre los conteos observados, deconvolucionando el error de clustering y el muestreo (`fit_prior`, método `mle`). Conteos usados: **build (estrato con embedding visual)** (clústeres PRODUCT del build; con estrato visual, solo los que tienen embedding visual, donde ρ es alto y la deconvolución está bien identificada). El prior ajustado se aplica a todos los clústeres.

| parámetro | valor |
|---|---|
| r | 0.2763 |
| μ | 0.2175 |
| E[S] | 1.2175 |
| Var[S] | 0.3887 |
| P(S = 1) | 0.8518 |
| P(S = 2) | 0.1037 |
| P(S ≥ 3) | 0.0446 |
| n (conteos) | 16,286 |
| ρ̄ usado en la deconvolución | 0.880 |
| λ usado | 0.0213 |
| π | 1.000 |
| log-verosimilitud | -9,024.01 |
| convergió | True |

Ajuste: frecuencia observada de `k` frente a la esperada por el modelo (prior → muestreo → error de clustering):

| k observado | clústeres | esperados por el modelo |
|---|---|---|
| 1 | 13,782 | 13,785.1 |
| 2 | 1,863 | 1,852.2 |
| 3 | 439 | 443.4 |
| 4 | 130 | 135.5 |
| 5 | 44 | 45.2 |
| ≥ 6 | 28 | 24.6 |

Cobertura muestral de Good–Turing / Chao–Jost sobre estos conteos: **Ĉ = 0.3022**; Chao1 = 67,261 productos (observados 16,286). Con `f1` dominante, Ĉ baja no significa que falten proveedores de *estos* productos: mide la probabilidad de que un listado nuevo sea de un producto ya visto. La cobertura externa del catálogo de Dropi (π) sigue desconocida (D-008).

## 2. Distribución de proveedores distintos por clúster PRODUCT

Recuento con `saturation_metrics.distinct_active_suppliers` (proveedores distintos con listados activos `PRODUCT`), no el valor almacenado.

| tier | proveedores | clústeres |
|---|---|---|
| NONE | 0 | 0 (0.0 %) |
| UNIQUE | 1 | 18,889 (88.0 %) |
| LOW | 2 | 1,935 (9.0 %) |
| MEDIUM | 3–5 | 618 (2.9 %) |
| HIGH | 6–10 | 28 (0.1 %) |
| SATURATED | > 10 | 0 (0.0 %) |

Media 1.165; máximo 9; clústeres con 1 proveedor 18,889, con 2 1,935.

Discrepancias entre `clusters_v2.n_suppliers` y el recuento: **0**.

## 3. Evidencia alrededor de los clústeres con ≤ 2 proveedores

Fuente de pares: **pair_decisions** (build `cv2.1-nj`).
Probabilidad `q` de que una unidad pendiente sea un duplicado real (media posterior Beta con los pares juzgados; fuente: pair_judgments sobre pares de cv2.1-nj):

| unidad pendiente | prior | juzgados SAME / DIFFERENT | q |
|---|---|---|---|
| gris sin juzgar, fused < 0.75 | Beta(2.0, 18.0) | 1 / 28 | 0.0612 |
| gris sin juzgar, fused ≥ 0.75 | Beta(2.0, 18.0) | 28 / 199 | 0.1215 |
| aceptado por reglas pero sin fusionar | Beta(5.0, 5.0) | 23 / 22 | 0.5091 |
| juzgado SAME pero sin fusionar | precisión del juez | — | 0.9000 |

| concepto | valor |
|---|---|
| clústeres con 1–2 proveedores («ganadores ingenuos») | 20,824 |
| pares grises entre proveedores que los tocan | 228,103 |
| … juzgados | 0 (0.0 %) |
| … pendientes (sin juez o juez inseguro) | 228,103 (100.0 %) |
| unidades pendientes: gris sin juzgar | 163,664 |
| unidades pendientes: aceptado sin fusionar | 3,951 |
| unidades pendientes: juzgado SAME sin fusionar | 0 |
| unidades que son otro clúster con ≥ 2 proveedores nuevos (fragmento) | 55,774 |
| con embedding visual (ρ = 0.88; si no, ρ = 0.18) | 15,645 (75.1 %) |
| con stock > 0 | 20,821 (100.0 %) |
| con margen calculable | 19,811 (95.1 %) |
| margen mediano | 0.364 |

Unidades pendientes por clúster (cada una: otro clúster o proveedor sin resolver que podría ser el mismo producto):

| unidades | clústeres |
|---|---|
| 0 | 8,215 (39.4 %) |
| 1 | 2,271 (10.9 %) |
| 2–5 | 3,542 (17.0 %) |
| 6–20 | 3,940 (18.9 %) |
| > 20 | 2,856 (13.7 %) |

Pares juzgados usados para estimar `q` (tasa de SAME/VARIANT por banda previa al juez y score fusionado 0.6·visual + 0.4·título):

| banda previa | fused | juzgados | SAME/VARIANT | tasa |
|---|---|---|---|---|
| ACCEPT | 0.6–0.7 | 1 | 0 | 0.000 |
| ACCEPT | 0.75–0.8 | 3 | 1 | 0.333 |
| ACCEPT | 0.8–0.85 | 6 | 0 | 0.000 |
| ACCEPT | 0.85–0.9 | 11 | 4 | 0.364 |
| ACCEPT | ≥ 0.9 | 24 | 18 | 0.750 |
| GRAY | < 0.6 | 4 | 0 | 0.000 |
| GRAY | 0.6–0.7 | 12 | 0 | 0.000 |
| GRAY | 0.7–0.75 | 13 | 1 | 0.077 |
| GRAY | 0.75–0.8 | 29 | 5 | 0.172 |
| GRAY | 0.8–0.85 | 38 | 1 | 0.026 |
| GRAY | 0.85–0.9 | 46 | 3 | 0.065 |
| GRAY | ≥ 0.9 | 111 | 18 | 0.162 |
| REJECT | 0.6–0.7 | 1 | 0 | 0.000 |
| REJECT | 0.7–0.75 | 1 | 0 | 0.000 |

## 4. Distribución de P(S ≤ 2)

`p_low` = probabilidad posterior con los parámetros nominales; `p_low_lb` = cota conservadora (ρ y q en su percentil 10/90 desfavorable de una Beta con 30 pseudo-observaciones, λ = 0).

| k | intervalo | clústeres (p_low) | clústeres (p_low_lb) |
|---|---|---|---|
| 1 | [0, 0.1) | 584 | 2,002 |
| 1 | [0.1, 0.5) | 2,356 | 2,603 |
| 1 | [0.5, 0.8) | 2,344 | 2,790 |
| 1 | [0.8, 0.9) | 1,725 | 1,356 |
| 1 | [0.9, 0.95) | 1,471 | 495 |
| 1 | [0.95, 0.99) | 4,679 | 5,120 |
| 1 | [0.99, 1] | 5,730 | 4,523 |
| 2 | [0, 0.1) | 886 | 1,251 |
| 2 | [0.1, 0.5) | 600 | 418 |
| 2 | [0.5, 0.8) | 278 | 177 |
| 2 | [0.8, 0.9) | 82 | 89 |
| 2 | [0.9, 0.95) | 89 | 0 |
| 2 | [0.95, 0.99) | 0 | 0 |
| 2 | [0.99, 1] | 0 | 0 |

Clústeres con ≥ 3 proveedores: 646; su `p_low` máximo es 0.1367 (solo puede venir de intrusos, λ).

## 5. Candidatos por nivel de FDR bayesiana

Elegibles: 1–2 proveedores, ≥ `min_listings` listados vendibles, precio plausible, estado ≠ REJECTED. Se ordenan por `p_low` y se toma el mayor prefijo cuyo promedio de `1 − p_low` (FDR bayesiana esperada) sea ≤ α (research 04 §2.3). Por defecto, además, cada candidato debe tener `1 − p_low ≤ 2·α` (tope local, Efron 2010: fdr local ≤ 0.2 con α = 0.10); la fila «sin tope» es la regla literal del encargo.

| α | tope local | candidatos | FDR esperada del conjunto | p_low mínimo | con 1 proveedor | con 2 proveedores | estado |
|---|---|---|---|---|---|---|---|
| 0.05 | 2·α | 11,937 | 0.0201 | 0.9005 | 11,848 | 89 | PENDING 3,762, UNVERIFIED 3,573, VERIFIED 4,602 |
| 0.05 | sin tope (FDR pura) | 14,724 | 0.0500 | 0.7204 | 14,461 | 263 | PENDING 6,530, UNVERIFIED 3,592, VERIFIED 4,602 |
| 0.1 | 2·α | 13,742 | 0.0364 | 0.8004 | 13,571 | 171 | PENDING 5,566, UNVERIFIED 3,574, VERIFIED 4,602 |
| 0.1 | sin tope (FDR pura) | 16,978 | 0.1000 | 0.4163 | 16,442 | 536 | PENDING 8,757, UNVERIFIED 3,606, VERIFIED 4,615 |
| 0.2 | 2·α | 15,694 | 0.0677 | 0.6001 | 15,328 | 366 | PENDING 7,497, UNVERIFIED 3,595, VERIFIED 4,602 |
| 0.2 | sin tope (FDR pura) | 19,883 | 0.2000 | 0.0436 | 18,605 | 1,278 | PENDING 11,658, UNVERIFIED 3,608, VERIFIED 4,617 |

## 6. Top-50 ganadores v2 (α = 0.1)

Orden = `winner_score`: la cota conservadora `p_low_lb` cae en una cubeta de la serie 1-2-5 de riesgo (0.5, 0.8, 0.9, 0.95, 0.98, 0.99, 0.995, 0.998, 0.999); dentro de la cubeta desempatan el margen (peso 0.8, recortado en 0.70) y el stock (0.2).

| rank | cluster | título canónico | prov. | p_low | p_low_lb | S₉₀ | margen | estado | precio (COP) | score |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 27014 | pastillas goji + ginger | 1 | 0.9995 | 0.9986 | 1 | 0.735 | VERIFIED | 18,500 – 18,500 | 0.9990 |
| 2 | 27065 | michi horus ar cafe claro con rayas | 1 | 0.9995 | 0.9986 | 1 | 0.777 | VERIFIED | 10,022 – 10,022 | 0.9990 |
| 3 | 27138 | pestañina 4d heavy full 100% original | 1 | 0.9995 | 0.9986 | 1 | 0.703 | VERIFIED | 11,900 – 11,900 | 0.9990 |
| 4 | 27161 | mascarilla carbonatada aclaradora | 1 | 0.9995 | 0.9986 | 1 | 0.782 | VERIFIED | 8,735 – 8,735 | 0.9990 |
| 5 | 27206 | bolibarber | 1 | 0.9995 | 0.9986 | 1 | 0.807 | VERIFIED | 11,000 – 11,000 | 0.9990 |
| 6 | 27215 | serum anti edad | 1 | 0.9995 | 0.9986 | 1 | 0.700 | VERIFIED | 18,000 – 18,000 | 0.9990 |
| 7 | 27443 | manito rascadora de espalda de colores | 1 | 0.9995 | 0.9986 | 1 | 0.864 | VERIFIED | 5,460 – 5,460 | 0.9990 |
| 8 | 27502 | figura coleccionable muñeco venom medida | 1 | 0.9995 | 0.9986 | 1 | 0.752 | VERIFIED | 13,650 – 13,650 | 0.9990 |
| 9 | 27508 | sombrilla para niños de diseños con pito | 1 | 0.9995 | 0.9986 | 1 | 0.700 | VERIFIED | 15,000 – 15,000 | 0.9990 |
| 10 | 27661 | clip invisible para el cabello x 2 | 1 | 0.9995 | 0.9986 | 1 | 0.733 | VERIFIED | 10,658 – 10,658 | 0.9990 |
| 11 | 27729 | mokuru juego de mesa azul spinner | 1 | 0.9995 | 0.9986 | 1 | 0.708 | VERIFIED | 9,500 – 9,500 | 0.9990 |
| 12 | 27925 | tratamiento lisos perfectos | 1 | 0.9995 | 0.9986 | 1 | 0.744 | VERIFIED | 17,900 – 17,900 | 0.9990 |
| 13 | 27926 | sh cubre canas s angeles obsequio | 1 | 0.9995 | 0.9986 | 1 | 0.773 | VERIFIED | 15,900 – 15,900 | 0.9990 |
| 14 | 28017 | l ouis feromonas hombre | 1 | 0.9995 | 0.9986 | 1 | 0.773 | VERIFIED | 15,900 – 15,900 | 0.9990 |
| 15 | 28050 | orinal embudo silicona morado | 1 | 0.9995 | 0.9986 | 1 | 0.714 | VERIFIED | 10,000 – 10,000 | 0.9990 |
| 16 | 28125 | kit proteccion tipo panal | 1 | 0.9995 | 0.9986 | 1 | 0.875 | VERIFIED | 15,600 – 15,600 | 0.9990 |
| 17 | 28165 | anillo círculos colores | 1 | 0.9995 | 0.9986 | 1 | 0.729 | VERIFIED | 21,400 – 21,400 | 0.9990 |
| 18 | 28289 | cable v8 magnetico | 1 | 0.9995 | 0.9986 | 1 | 0.833 | VERIFIED | 2,500 – 2,500 | 0.9990 |
| 19 | 28345 | soporte adhesivo pared multiusos 1 ud | 1 | 0.9995 | 0.9986 | 1 | 0.749 | VERIFIED | 5,000 – 5,000 | 0.9990 |
| 20 | 28542 | nails repailing | 1 | 0.9995 | 0.9986 | 1 | 0.829 | VERIFIED | 12,000 – 12,000 | 0.9990 |
| 21 | 28581 | jabón de glicerina natural carbón activo | 1 | 0.9995 | 0.9986 | 1 | 0.822 | VERIFIED | 8,000 – 8,000 | 0.9990 |
| 22 | 28590 | tratamiento para cejas y pestañas | 1 | 0.9995 | 0.9986 | 1 | 0.733 | VERIFIED | 4,000 – 4,000 | 0.9990 |
| 23 | 28608 | rd | 1 | 0.9995 | 0.9986 | 1 | 0.727 | VERIFIED | 15,000 – 15,000 | 0.9990 |
| 24 | 29473 | mascara momo | 1 | 0.9995 | 0.9986 | 1 | 0.745 | VERIFIED | 13,500 – 13,500 | 0.9990 |
| 25 | 29614 | no 5510g olev bulldog francés black days | 1 | 0.9995 | 0.9986 | 1 | 0.836 | VERIFIED | 32,000 – 32,000 | 0.9990 |
| 26 | 29711 | spray bucal para mascotas | 1 | 0.9995 | 0.9986 | 1 | 0.714 | VERIFIED | 20,000 – 20,000 | 0.9990 |
| 27 | 29824 | cardiotens plus | 1 | 0.9995 | 0.9986 | 1 | 0.750 | VERIFIED | 5,000 – 5,000 | 0.9990 |
| 28 | 29859 | potencializador alphamen x 30 tab | 1 | 0.9995 | 0.9986 | 1 | 0.741 | VERIFIED | 22,000 – 22,000 | 0.9990 |
| 29 | 30062 | broches navideños | 1 | 0.9995 | 0.9986 | 1 | 0.786 | VERIFIED | 15,000 – 15,000 | 0.9990 |
| 30 | 30240 | ángel macramé hecho a mano para navidad | 1 | 0.9995 | 0.9986 | 1 | 0.900 | VERIFIED | 100,000 – 100,000 | 0.9990 |
| 31 | 30244 | cosmeticos | 1 | 0.9995 | 0.9986 | 1 | 0.800 | VERIFIED | 1,000 – 1,000 | 0.9990 |
| 32 | 30312 | adorno para carro mano dedo enmovimiento | 1 | 0.9995 | 0.9986 | 1 | 0.725 | VERIFIED | 18,990 – 18,990 | 0.9990 |
| 33 | 30367 | sierra de mano portatil | 1 | 0.9995 | 0.9986 | 1 | 0.884 | VERIFIED | 7,500 – 7,500 | 0.9990 |
| 34 | 30369 | spray eliminación de lipomas | 1 | 0.9995 | 0.9986 | 1 | 0.857 | VERIFIED | 10,000 – 10,000 | 0.9990 |
| 35 | 30460 | rexaca el fin del guayabo | 1 | 0.9995 | 0.9986 | 1 | 0.840 | VERIFIED | 11,000 – 11,000 | 0.9990 |
| 36 | 30562 | zarcillos topo | 1 | 0.9995 | 0.9986 | 1 | 0.711 | VERIFIED | 13,000 – 13,000 | 0.9990 |
| 37 | 30584 | honey bee pomada | 1 | 0.9995 | 0.9986 | 1 | 0.775 | VERIFIED | 9,000 – 9,000 | 0.9990 |
| 38 | 30613 | gafas madrid ed limitada | 1 | 0.9995 | 0.9986 | 1 | 0.812 | VERIFIED | 15,000 – 15,000 | 0.9990 |
| 39 | 30615 | agarradera para bolsas | 1 | 0.9995 | 0.9986 | 1 | 0.750 | VERIFIED | 5,000 – 5,000 | 0.9990 |
| 40 | 30666 | descontaminador de cristales atomax | 1 | 0.9995 | 0.9986 | 1 | 0.733 | VERIFIED | 16,000 – 16,000 | 0.9990 |
| 41 | 30668 | cera hidrofóbica | 1 | 0.9995 | 0.9986 | 1 | 0.833 | VERIFIED | 10,000 – 10,000 | 0.9990 |
| 42 | 30683 | juguete mini cuchillo navaja 3d viral | 1 | 0.9995 | 0.9986 | 1 | 0.749 | VERIFIED | 7,500 – 7,500 | 0.9990 |
| 43 | 30742 | tono a tono plata | 1 | 0.9995 | 0.9986 | 1 | 0.709 | VERIFIED | 25,000 – 25,000 | 0.9990 |
| 44 | 30748 | bioaqua tonico facial hinojo de marino | 1 | 0.9995 | 0.9986 | 1 | 0.727 | VERIFIED | 10,900 – 10,900 | 0.9990 |
| 45 | 30795 | feromonas woman | 1 | 0.9995 | 0.9986 | 1 | 0.725 | VERIFIED | 22,000 – 22,000 | 0.9990 |
| 46 | 30946 | producto nuevo kit de reloj master | 1 | 0.9995 | 0.9986 | 1 | 0.781 | VERIFIED | 17,500 – 17,500 | 0.9990 |
| 47 | 31016 | cera quita rayones d | 1 | 0.9995 | 0.9986 | 1 | 0.718 | VERIFIED | 22,500 – 22,500 | 0.9990 |
| 48 | 31146 | sombrero de ala grande lazo ondulado | 1 | 0.9995 | 0.9986 | 1 | 0.760 | VERIFIED | 6,000 – 6,000 | 0.9990 |
| 49 | 31156 | sombrero de ala grande lazo estampado 2 | 1 | 0.9995 | 0.9986 | 1 | 0.760 | VERIFIED | 6,000 – 6,000 | 0.9990 |
| 50 | 31283 | crema reductora | 1 | 0.9995 | 0.9986 | 1 | 0.781 | VERIFIED | 12,000 – 12,000 | 0.9990 |

## 7. Regla ingenua (≤ 2 proveedores, sin incertidumbre) frente a v2

Ganadores ingenuos: **20,824** clústeres con 1–2 proveedores. Candidatos v2 (α = 0.1): **13,742**. Descartados: **7,082** (34.0 %).

Motivo del descarte (atribución contrafactual al mismo corte de `p_low`: ¿pasaría sin los pares pendientes? ¿pasaría con ρ visual?):

| motivo | descartados | con 1 proveedor | con 2 proveedores |
|---|---|---|---|
| pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento) | 6,718 | 5,150 | 1,568 |
| pares grises sin juzgar | 194 | 107 | 87 |
| baja cobertura de recuperación (sin embedding visual, ρ = 0.18) | 72 | 0 | 72 |
| pares aceptados sin fusionar | 60 | 23 | 37 |
| precio de venta no plausible (< 1,000 COP) | 38 | 38 | 0 |

### 10 ejemplos de ganadores ingenuos descartados

Los más «seguros» sin los pares pendientes (mayor `p_low` si se ignoraran). Se muestran hasta 3 unidades pendientes por clúster: miembro ↔ listado de otro proveedor.

**Clúster 34098 — cuencos plegables para mascotas 350 ml** · 1 proveedor(es) · p_low 0.4609 (sin pendientes: 0.9995) · PENDING · 17 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #1207710 cuencos plegables para mascotas 350 ML | Acuna | #79820 Bebedero Agua Portatil Mascotas PET0015 | Cómpralo En Casa | 13,680 | 0.857 | 0.663 | GRAY | gray_pending | 4 | 0.121 |
| #1207710 cuencos plegables para mascotas 350 ML | Acuna | #763682 Tapas Silicona Ollas Recipientes 6U H163 | HCO HERRAMIENTAS Y HOGAR | 9,000 | 0.786 | 0.295 | GRAY | gray_pending | 3 | 0.061 |
| #1207710 cuencos plegables para mascotas 350 ML | Acuna | #86346 Termo Bebedero Agua Portátil Aqua Dog | 5935 | 14,300 | 0.849 | 0.490 | GRAY | gray_pending | 1 | 0.061 |

**Clúster 40463 — shilajit original con invima** · 1 proveedor(es) · p_low 0.4078 (sin pendientes: 0.9995) · PENDING · 15 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #1876926 Shilajit Original con Invima | Rossy cosmetics | #1214314 Shilajit Original Con Invima Promo X2und | Sex Love Potion | 65,000 | 0.880 | 0.829 | GRAY | gray_pending | 1 | 0.121 |
| #1876926 Shilajit Original con Invima | Rossy cosmetics | #1664280 Combo Shilajit x2 | Resveratrol Colombia | 50,000 | 0.880 | 0.779 | GRAY | gray_pending | 2 | 0.121 |
| #1876926 Shilajit Original con Invima | Rossy cosmetics | #1316141 Shilajit Softgels X 30 | Distribuidora Suple UP | 30,000 | 0.856 | 0.635 | GRAY | gray_pending | 2 | 0.121 |

**Clúster 35269 — rejilla sifon lavaplatos en silicona** · 1 proveedor(es) · p_low 0.7406 (sin pendientes: 0.9995) · PENDING · 8 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #1462064 Rejilla Sifon Lavaplatos En Silicona | INOTEK | #30942 Grifo 360 Con Filtro Purificador De Agua | BCOMPANY | 6,500 | 0.785 | 0.433 | GRAY | gray_pending | 2 | 0.061 |
| #1462064 Rejilla Sifon Lavaplatos En Silicona | INOTEK | #209912 Filtro Atrapa Pelusa Para Lavadora | 8705 | 9,100 | 0.799 | 0.425 | GRAY | gray_pending | 2 | 0.061 |
| #1462064 Rejilla Sifon Lavaplatos En Silicona | INOTEK | #783326 Recogedor De Desechos Para Lava Loza | CELUCLOCK | 8,000 | 0.797 | 0.548 | GRAY | gray_pending | 1 | 0.061 |

**Clúster 30138 — soporte de pared korintio para bicicleta** · 1 proveedor(es) · p_low 0.4700 (sin pendientes: 0.9995) · PENDING · 2 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #547007 Soporte de Pared Korintio para Bicicleta | korintio | #1737733 Soporte De Pared Para Bicicleta | KIDSHOP | 12,500 | 0.788 | 0.967 | ACCEPT | accept_unmerged | 2 | 0.509 |
| #547007 Soporte de Pared Korintio para Bicicleta | korintio | #1851363 Soporte Pared Bicicleta | Denuevoo | 18,000 | 0.788 | 0.845 | GRAY | gray_pending | 2 | 0.121 |

**Clúster 34389 — closet360 gancho de madera perchero** · 1 proveedor(es) · p_low 0.6687 (sin pendientes: 0.9995) · PENDING · 17 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #1290196 Closet360® GANCHO DE MADERA PERCHERO | IMPOWINNER | #79389 Gancho Ahorrador Espacio X5 Z106 | Cómpralo En Casa | 14,499 | 0.847 | 0.402 | GRAY | gray_pending | 3 | 0.061 |
| #1290196 Closet360® GANCHO DE MADERA PERCHERO | IMPOWINNER | #593257 Organizadores De Ropa Interior Para Arma | The Housetronics | 24,000 | 0.803 | 0.418 | GRAY | gray_pending | 1 | 0.061 |
| #1290196 Closet360® GANCHO DE MADERA PERCHERO | IMPOWINNER | #1846603 Organizador de ropa interior | Suppli | 20,000 | 0.794 | 0.481 | GRAY | gray_pending | 5 | 0.061 |

**Clúster 38830 — rodillera de gateo para bebé** · 1 proveedor(es) · p_low 0.5298 (sin pendientes: 0.9995) · VERIFIED · 1 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #1815566 RODILLERA DE GATEO PARA BEBÉ | Baby Panda Store Cúcuta | #303261 Rodilleras De Bebé Con Anti deslizante | Directo a casa | 6,500 | 0.787 | 0.919 | ACCEPT | accept_unmerged | 2 | 0.509 |

**Clúster 39730 — crystalmop mini trapero plegable** · 1 proveedor(es) · p_low 0.6368 (sin pendientes: 0.9995) · PENDING · 13 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #1851245 CrystalMop® MINI TRAPERO PLEGABLE | IMPOWINNER | #446090 MINI  MOP LIMPIADOR PEQUEÑO | tlovend | 16,000 | 0.880 | 0.494 | GRAY | gray_pending | 1 | 0.061 |
| #1851245 CrystalMop® MINI TRAPERO PLEGABLE | IMPOWINNER | #2092066 CEPILLO ELÉCTRICO MAGIC 5 EN 1 | 5935 | 20,000 | 0.791 | 0.417 | GRAY | gray_pending | 3 | 0.061 |
| #1851245 CrystalMop® MINI TRAPERO PLEGABLE | IMPOWINNER | #787301 Magic Brush Cepillo Limpieza Eléctrico 5 | 34004 | 16,500 | 0.791 | 0.372 | GRAY | gray_pending | 4 | 0.061 |

**Clúster 33777 — clip nasal x 4 + 30 repuestos** · 1 proveedor(es) · p_low 0.7188 (sin pendientes: 0.9995) · PENDING · 6 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #1134661 CLIP NASAL X 4 + 30 REPUESTOS | bere | #1903895 Kit De 4 Pinzas Nasales Imán Magnéticas | Alanashop | 22,900 | 0.830 | 0.634 | GRAY | gray_pending | 2 | 0.121 |
| #1134661 CLIP NASAL X 4 + 30 REPUESTOS | bere | #2137736 30 Dilatador Nasal antirronquido iman | impor house | 11,000 | 0.798 | 0.715 | GRAY | gray_pending | 2 | 0.121 |
| #1134661 CLIP NASAL X 4 + 30 REPUESTOS | bere | #1892423 KIT DE DILATADORES NASALES DEPORTIVOS | TV MARKET ONLINE | 13,000 | 0.811 | 0.635 | GRAY | gray_pending | 1 | 0.061 |

**Clúster 31536 — recogedor de desechos para lava loza** · 1 proveedor(es) · p_low 0.7695 (sin pendientes: 0.9995) · PENDING · 10 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #783326 Recogedor De Desechos Para Lava Loza | CELUCLOCK | #86118 TABLA ESCURRIDORA REF:416434 | MI NORTE | 28,000 | 0.814 | 0.354 | GRAY | gray_pending | 1 | 0.061 |
| #783326 Recogedor De Desechos Para Lava Loza | CELUCLOCK | #1097720 Caneca Basurero Plegable | APOLO SAS | 20,000 | 0.802 | 0.298 | GRAY | gray_pending | 5 | 0.061 |
| #783326 Recogedor De Desechos Para Lava Loza | CELUCLOCK | #591261 ESCURRIDOR RETRACTIL EXPANDIBLE | Oh Homie | 29,000 | 0.805 | 0.145 | GRAY | gray_pending | 1 | 0.061 |

**Clúster 33606 — mini batidor portatil** · 1 proveedor(es) · p_low 0.1959 (sin pendientes: 0.9995) · PENDING · 25 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #1089824 Mini Batidor portatil | Triple Clean | #73990 Mini Batidora | Fiore Vital | 20,000 | 0.901 | 0.852 | GRAY | gray_pending | 2 | 0.121 |
| #1089824 Mini Batidor portatil | Triple Clean | #120371 BATIDOR 2 EN 1 | 22627 | 31,900 | 0.921 | 0.415 | GRAY | gray_pending | 2 | 0.061 |
| #1089824 Mini Batidor portatil | Triple Clean | #1917971 MINI LICUADORA PORTATIL | tlovend | 20,000 | 0.773 | 0.970 | GRAY | gray_pending | 7 | 0.121 |

## 8. Sensibilidad del número de candidatos (α = 0.10)

Cada fila cambia un parámetro y deja el resto en su valor por defecto. «Prior fijo» = el prior ajustado en la corrida base (aísla el efecto del parámetro); «re-ajustado» = empírico-Bayes consistente con el nuevo π.

| variante | prior | candidatos | p_low medio (≤ 2 prov.) | p_low ≥ 0.9 | p_low mínimo elegido |
|---|---|---|---|---|---|
| base | fijo | 13,742 | 0.7662 | 11,969 | 0.8004 |
| modelo «rho» del encargo (sin unidades pendientes) | fijo | 20,764 | 0.9785 | 18,982 | 0.8089 |
| ρ bajo (0.80 visual / 0.45 texto) | fijo | 13,700 | 0.7662 | 11,865 | 0.8012 |
| ρ alto (0.98 / 0.75) | fijo | 13,928 | 0.7780 | 12,105 | 0.8001 |
| q_gray × 0.5 | fijo | 15,613 | 0.8324 | 13,794 | 0.8000 |
| q_gray × 2 | fijo | 11,756 | 0.6838 | 10,802 | 0.8046 |
| q aceptado sin fusionar 0.3 | fijo | 13,747 | 0.7738 | 11,977 | 0.8004 |
| q aceptado sin fusionar 0.8 | fijo | 13,736 | 0.7573 | 11,968 | 0.8004 |
| q gris único (sin tiers de fused, re-estimada) | fijo | 13,015 | 0.7308 | 11,103 | 0.8005 |
| FDR pura (sin tope local) | fijo | 16,978 | 0.7662 | 11,969 | 0.4163 |
| intrusos: tasa 0 (λ = 0) | fijo | 13,600 | 0.7581 | 11,763 | 0.8005 |
| intrusos: tasa 0.25 | fijo | 14,056 | 0.7768 | 12,333 | 0.8001 |
| λ = 0.05 constante (encargo) | fijo | 14,028 | 0.7758 | 12,232 | 0.8002 |
| π = 0.9 | fijo | 13,543 | 0.7582 | 11,711 | 0.8001 |
| π = 0.5 | fijo | 12,700 | 0.7187 | 10,543 | 0.8005 |
| π = 0.25 | fijo | 12,099 | 0.6912 | 8,819 | 0.8002 |
| π = 0.5, prior re-ajustado | re-ajustado | 11,493 | 0.6787 | 5,237 | 0.8073 |
| π = 0.25, prior re-ajustado | re-ajustado | 0 | 0.5644 | 0 | — |

(224 s para 18 corridas.)

## 9. Cola de verificación para el juez (valor de la información)

Pares grises distintos, sin juzgar, que habría que juzgar para verificar los candidatos PENDING (en orden de `rank`) o para recuperar ganadores ingenuos descartados por pares sin resolver (en orden de `p_low` sin pendientes). Solo cuentan los pares que podrían añadir un proveedor.

| candidatos PENDING | pares grises a juzgar |
|---|---|
| primeros 50 | 48 |
| primeros 100 | 92 |
| primeros 500 | 459 |
| primeros 1,000 | 991 |
| primeros 5,000 | 11,918 |
| todos (5,566) | 14,197 |

| descartados recuperables | pares grises a juzgar |
|---|---|
| primeros 50 | 1,241 |
| primeros 100 | 2,677 |
| primeros 500 | 12,872 |
| primeros 1,000 | 25,728 |
| primeros 5,000 | 100,647 |
| todos (6,945) | 134,061 |

Cola en orden de prioridad (primeros 20,000 pares; cubre primero todos los candidatos PENDING): `docs/evidencia/winners-v2/cola-juez-cv2.1-nj.csv`.

## Lectura (escrita a mano por el agente-ganadores)

1. **La regla ingenua no sirve como lista de ganadores.** En `cv2.1-nj`, el 97 % de los clústeres PRODUCT tiene 1–2 proveedores. La v1 los habría marcado a todos (auditoría §5). v2 retira a un tercio (H-070). Casi todos los descartes, 6,972 de 7,082, tienen **parecidos de otros proveedores sin resolver**. La mayoría de esos parecidos pertenece a clústeres que aportarían ≥ 2 proveedores de golpe: fragmentos de productos saturados, el caso H-018. El modelo lo ve porque cada unidad pendiente suma **todos** los proveedores de su clúster.
2. **Build sin juez.** Ningún par gris está juzgado. Por eso 13,218 clústeres están PENDING y los VERIFIED (4,635) son solo los que no tienen ningún parecido dudoso de otro proveedor. Aquí VERIFIED no significa que un juez lo confirmara. Entre los candidatos, 5,566 son PENDING: su `p_low` ya descuenta la probabilidad de que los parecidos sean duplicados (`q` ≈ 0.06–0.12), pero el juez puede cambiarla mucho. Deberían ser la primera cola del juez (prioridad «a» del clusterizador).
3. **Sin imagen, «único» no significa único.** Los 3,574 candidatos UNVERIFIED no tienen embedding visual. Sin imagen, el pipeline solo ve el 18 % de los duplicados reales (H-072). Su `p_low` ≈ 0.97 se apoya en el prior: el 85 % de los productos del catálogo tiene un solo proveedor. Hay que tratarlos como hipótesis hasta verificarlos con la sonda de búsqueda en Dropi (D-009).
4. **El top-50 son productos sin ningún parecido dudoso** (VERIFIED, `p_low` 0.9995, `S₉₀` = 1), ordenados por margen hasta 0.70. Es la lista más defendible **dentro de la foto scrapeada**. No dice nada de la demanda (H-075) ni del resto de Dropi (π desconocido).
5. **Qué mueve la lista** (§8): `q` (lo que el juez resuelva) y π (la cobertura externa). `ρ` y `λ` apenas la mueven. El atajo del encargo (`ρ` según la fracción de grises, sin unidades explícitas) conservaría 20,764 de 20,824 ganadores ingenuos: sin la evidencia concreta de cada clúster, el modelo no distingue.
6. **Cola del juez** (§9): verificar los 1,000 primeros candidatos PENDING cuesta 991 juicios (≈ 1.5 h al ritmo medido del juez del clusterizador, ≈ 0.18 pares/s), y los 5,566 cuestan 14,197. La cola priorizada está en `docs/evidencia/winners-v2/cola-juez-cv2.1-nj.csv` (H-079).
7. **Siguiente paso:** repetir `score_winners_v2` sobre el build con juez (`cv2.1`) y comparar. El número de PENDING debería bajar y los REJECTED deberían aparecer. La comparación está en `docs/evidencia/2026-09-25-winners-v2.md`.
