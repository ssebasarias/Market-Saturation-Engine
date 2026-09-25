# Evidencia — Ganadores v2 (build `cv2.1-nj`)

- Generado: 2026-09-25 03:11 (hora local) por `py scripts/winners_report.py --build cv2.1-nj --out docs/evidencia/2026-09-25-winners-v2-nj.md`. Agente: `agente-ganadores`, rama `feat/winners-v2`.
- Modelo y fórmulas: [`docs/winners-v2.md`](../winners-v2.md); decisiones D-070…D-079 y hallazgos H-070…H-079 en `docs/bitacora/`.
- **Procedencia de las cifras:** las secciones 0–9 (y 10, si existe) son la salida literal de este script (SQL sobre `mse_dev` + el modelo de `saturation_engine/services/winners_v2`). Nada está escrito a mano; la sección final («Lectura») sí, desde `docs/evidencia/winners-v2-notas-nj.md`.

## 0. Corrida

| concepto | valor |
|---|---|
| clústeres PRODUCT | 21,470 |
| con ≥ 1 proveedor vendible | 21,470 |
| con 1–2 proveedores (regla ingenua) | 20,824 |
| elegibles (1–2 prov., no REJECTED, listados suficientes) | 20,786 |
| candidatos v2 (α = 0.1, π = 1.0) | 13,290 |
| FDR bayesiana esperada del conjunto | 0.0415 |
| estados | PENDING 14,629, UNVERIFIED 2,496, VERIFIED 4,345 |
| fuente de pares | pair_decisions (cv2.1-nj) |
| λ (intrusos por clúster) | 0.0213 |
| `winners_v2` persistidos para el build | 21,470 filas, 13,290 candidatos (coincide) |
| tiempo carga / puntuación | 29.4 s / 8.7 s |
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
| gris sin juzgar, sin foto | Beta(2.0, 18.0) | 14 / 162 | 0.1531 |
| gris sin juzgar, con foto, fused < 0.75 | Beta(2.0, 18.0) | 0 / 33 | 0.0377 |
| gris sin juzgar, con foto, fused ≥ 0.75 | Beta(2.0, 18.0) | 5 / 75 | 0.1200 |
| aceptado por reglas pero sin fusionar | Beta(5.0, 5.0) | 23 / 22 | 0.5091 |
| juzgado SAME pero sin fusionar | precisión del juez | — | 0.9000 |

En los tramos grises, el número de SAME se divide por la sensibilidad del juez (0.5) antes de actualizar la Beta (el juez de texto dice «mismo» al 60–70 % de los pares de título idéntico y al 20–40 % de la banda visual ≥ 0.95); no se resta su tasa de falso «mismo».

| concepto | valor |
|---|---|
| clústeres con 1–2 proveedores («ganadores ingenuos») | 20,824 |
| pares grises entre proveedores que los tocan | 244,724 |
| … juzgados | 0 (0.0 %) |
| … pendientes (sin juez o juez inseguro) | 244,724 (100.0 %) |
| unidades pendientes: gris sin juzgar | 175,078 |
| unidades pendientes: aceptado sin fusionar | 3,951 |
| unidades pendientes: juzgado SAME sin fusionar | 0 |
| unidades que son otro clúster con ≥ 2 proveedores nuevos (fragmento) | 59,430 |
| con embedding visual (ρ = 0.88; si no, ρ = 0.18) | 15,645 (75.1 %) |
| con stock > 0 | 20,821 (100.0 %) |
| con margen calculable | 19,811 (95.1 %) |
| margen mediano | 0.364 |

Unidades pendientes por clúster (cada una: otro clúster o proveedor sin resolver que podría ser el mismo producto):

| unidades | clústeres |
|---|---|
| 0 | 6,827 (32.8 %) |
| 1 | 2,442 (11.7 %) |
| 2–5 | 4,192 (20.1 %) |
| 6–20 | 4,392 (21.1 %) |
| > 20 | 2,971 (14.3 %) |

Pares juzgados usados para estimar `q` (tasa de SAME/VARIANT por banda previa al juez y score fusionado 0.6·visual + 0.4·título):

| banda previa | con foto | fused | juzgados | SAME/VARIANT | tasa |
|---|---|---|---|---|---|
| ACCEPT | no | ≥ 0.9 | 8 | 8 | 1.000 |
| ACCEPT | sí | 0.6–0.7 | 1 | 0 | 0.000 |
| ACCEPT | sí | 0.75–0.8 | 3 | 1 | 0.333 |
| ACCEPT | sí | 0.8–0.85 | 6 | 0 | 0.000 |
| ACCEPT | sí | 0.85–0.9 | 11 | 4 | 0.364 |
| ACCEPT | sí | ≥ 0.9 | 16 | 10 | 0.625 |
| GRAY | no | 0.85–0.9 | 54 | 4 | 0.074 |
| GRAY | no | ≥ 0.9 | 122 | 10 | 0.082 |
| GRAY | sí | < 0.6 | 4 | 0 | 0.000 |
| GRAY | sí | 0.6–0.7 | 15 | 0 | 0.000 |
| GRAY | sí | 0.7–0.75 | 14 | 0 | 0.000 |
| GRAY | sí | 0.75–0.8 | 31 | 3 | 0.097 |
| GRAY | sí | 0.8–0.85 | 37 | 1 | 0.027 |
| GRAY | sí | 0.85–0.9 | 11 | 1 | 0.091 |
| GRAY | sí | ≥ 0.9 | 1 | 0 | 0.000 |
| REJECT | sí | 0.6–0.7 | 1 | 0 | 0.000 |
| REJECT | sí | 0.7–0.75 | 1 | 0 | 0.000 |

## 4. Distribución de P(S ≤ 2)

`p_low` = probabilidad posterior con los parámetros nominales; `p_low_lb` = cota conservadora (ρ y q en su percentil 10/90 desfavorable de una Beta con 30 pseudo-observaciones, λ = 0).

| k | intervalo | clústeres (p_low) | clústeres (p_low_lb) |
|---|---|---|---|
| 1 | [0, 0.1) | 360 | 1,712 |
| 1 | [0.1, 0.5) | 2,434 | 3,298 |
| 1 | [0.5, 0.8) | 2,927 | 3,201 |
| 1 | [0.8, 0.9) | 2,139 | 1,454 |
| 1 | [0.9, 0.95) | 1,386 | 713 |
| 1 | [0.95, 0.99) | 3,866 | 4,247 |
| 1 | [0.99, 1] | 5,777 | 4,264 |
| 2 | [0, 0.1) | 861 | 1,255 |
| 2 | [0.1, 0.5) | 634 | 428 |
| 2 | [0.5, 0.8) | 285 | 166 |
| 2 | [0.8, 0.9) | 69 | 86 |
| 2 | [0.9, 0.95) | 86 | 0 |
| 2 | [0.95, 0.99) | 0 | 0 |
| 2 | [0.99, 1] | 0 | 0 |

Clústeres con ≥ 3 proveedores: 646; su `p_low` máximo es 0.0768 (solo puede venir de intrusos, λ).

## 5. Candidatos por nivel de FDR bayesiana

Elegibles: 1–2 proveedores, ≥ `min_listings` listados vendibles, precio plausible, estado ≠ REJECTED. Se ordenan por `p_low` y se toma el mayor prefijo cuyo promedio de `1 − p_low` (FDR bayesiana esperada) sea ≤ α (research 04 §2.3). Por defecto, además, cada candidato debe tener `1 − p_low ≤ 2·α` (tope local, Efron 2010: fdr local ≤ 0.2 con α = 0.10); la fila «sin tope» es la regla literal del encargo.

| α | tope local | candidatos | FDR esperada del conjunto | p_low mínimo | con 1 proveedor | con 2 proveedores | estado |
|---|---|---|---|---|---|---|---|
| 0.05 | 2·α | 11,084 | 0.0200 | 0.9004 | 10,998 | 86 | PENDING 4,286, UNVERIFIED 2,477, VERIFIED 4,321 |
| 0.05 | sin tope (FDR pura) | 13,947 | 0.0500 | 0.7530 | 13,745 | 202 | PENDING 7,149, UNVERIFIED 2,477, VERIFIED 4,321 |
| 0.1 | 2·α | 13,290 | 0.0415 | 0.8002 | 13,135 | 155 | PENDING 6,492, UNVERIFIED 2,477, VERIFIED 4,321 |
| 0.1 | sin tope (FDR pura) | 16,571 | 0.1000 | 0.4939 | 16,122 | 449 | PENDING 9,757, UNVERIFIED 2,487, VERIFIED 4,327 |
| 0.2 | 2·α | 15,645 | 0.0791 | 0.6003 | 15,309 | 336 | PENDING 8,837, UNVERIFIED 2,487, VERIFIED 4,321 |
| 0.2 | sin tope (FDR pura) | 19,808 | 0.2000 | 0.0681 | 18,621 | 1,187 | PENDING 12,990, UNVERIFIED 2,488, VERIFIED 4,330 |

## 6. Top-50 ganadores v2 (α = 0.1)

Orden = `winner_score`: la cota conservadora `p_low_lb` cae en una cubeta de la serie 1-2-5 de riesgo (0.5, 0.8, 0.9, 0.95, 0.98, 0.99, 0.995, 0.998, 0.999); dentro de la cubeta desempatan el margen (peso 0.8, recortado en 0.70) y el stock (0.2).

| rank | cluster | título canónico | prov. | p_low | p_low_lb | S₉₀ | margen | estado | precio (COP) | score |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 99662 | pastillas goji + ginger | 1 | 0.9995 | 0.9986 | 1 | 0.735 | VERIFIED | 18,500 – 18,500 | 0.9990 |
| 2 | 99713 | michi horus ar cafe claro con rayas | 1 | 0.9995 | 0.9986 | 1 | 0.777 | VERIFIED | 10,022 – 10,022 | 0.9990 |
| 3 | 99809 | mascarilla carbonatada aclaradora | 1 | 0.9995 | 0.9986 | 1 | 0.782 | VERIFIED | 8,735 – 8,735 | 0.9990 |
| 4 | 99854 | bolibarber | 1 | 0.9995 | 0.9986 | 1 | 0.807 | VERIFIED | 11,000 – 11,000 | 0.9990 |
| 5 | 99863 | serum anti edad | 1 | 0.9995 | 0.9986 | 1 | 0.700 | VERIFIED | 18,000 – 18,000 | 0.9990 |
| 6 | 100091 | manito rascadora de espalda de colores | 1 | 0.9995 | 0.9986 | 1 | 0.864 | VERIFIED | 5,460 – 5,460 | 0.9990 |
| 7 | 100150 | figura coleccionable muñeco venom medida | 1 | 0.9995 | 0.9986 | 1 | 0.752 | VERIFIED | 13,650 – 13,650 | 0.9990 |
| 8 | 100156 | sombrilla para niños de diseños con pito | 1 | 0.9995 | 0.9986 | 1 | 0.700 | VERIFIED | 15,000 – 15,000 | 0.9990 |
| 9 | 100309 | clip invisible para el cabello x 2 | 1 | 0.9995 | 0.9986 | 1 | 0.733 | VERIFIED | 10,658 – 10,658 | 0.9990 |
| 10 | 100377 | mokuru juego de mesa azul spinner | 1 | 0.9995 | 0.9986 | 1 | 0.708 | VERIFIED | 9,500 – 9,500 | 0.9990 |
| 11 | 100573 | tratamiento lisos perfectos | 1 | 0.9995 | 0.9986 | 1 | 0.744 | VERIFIED | 17,900 – 17,900 | 0.9990 |
| 12 | 100574 | sh cubre canas s angeles obsequio | 1 | 0.9995 | 0.9986 | 1 | 0.773 | VERIFIED | 15,900 – 15,900 | 0.9990 |
| 13 | 100665 | l ouis feromonas hombre | 1 | 0.9995 | 0.9986 | 1 | 0.773 | VERIFIED | 15,900 – 15,900 | 0.9990 |
| 14 | 100698 | orinal embudo silicona morado | 1 | 0.9995 | 0.9986 | 1 | 0.714 | VERIFIED | 10,000 – 10,000 | 0.9990 |
| 15 | 100773 | kit proteccion tipo panal | 1 | 0.9995 | 0.9986 | 1 | 0.875 | VERIFIED | 15,600 – 15,600 | 0.9990 |
| 16 | 100813 | anillo círculos colores | 1 | 0.9995 | 0.9986 | 1 | 0.729 | VERIFIED | 21,400 – 21,400 | 0.9990 |
| 17 | 100937 | cable v8 magnetico | 1 | 0.9995 | 0.9986 | 1 | 0.833 | VERIFIED | 2,500 – 2,500 | 0.9990 |
| 18 | 100993 | soporte adhesivo pared multiusos 1 ud | 1 | 0.9995 | 0.9986 | 1 | 0.749 | VERIFIED | 5,000 – 5,000 | 0.9990 |
| 19 | 101190 | nails repailing | 1 | 0.9995 | 0.9986 | 1 | 0.829 | VERIFIED | 12,000 – 12,000 | 0.9990 |
| 20 | 101229 | jabón de glicerina natural carbón activo | 1 | 0.9995 | 0.9986 | 1 | 0.822 | VERIFIED | 8,000 – 8,000 | 0.9990 |
| 21 | 101238 | tratamiento para cejas y pestañas | 1 | 0.9995 | 0.9986 | 1 | 0.733 | VERIFIED | 4,000 – 4,000 | 0.9990 |
| 22 | 101256 | rd | 1 | 0.9995 | 0.9986 | 1 | 0.727 | VERIFIED | 15,000 – 15,000 | 0.9990 |
| 23 | 102121 | mascara momo | 1 | 0.9995 | 0.9986 | 1 | 0.745 | VERIFIED | 13,500 – 13,500 | 0.9990 |
| 24 | 102262 | no 5510g olev bulldog francés black days | 1 | 0.9995 | 0.9986 | 1 | 0.836 | VERIFIED | 32,000 – 32,000 | 0.9990 |
| 25 | 102359 | spray bucal para mascotas | 1 | 0.9995 | 0.9986 | 1 | 0.714 | VERIFIED | 20,000 – 20,000 | 0.9990 |
| 26 | 102472 | cardiotens plus | 1 | 0.9995 | 0.9986 | 1 | 0.750 | VERIFIED | 5,000 – 5,000 | 0.9990 |
| 27 | 102507 | potencializador alphamen x 30 tab | 1 | 0.9995 | 0.9986 | 1 | 0.741 | VERIFIED | 22,000 – 22,000 | 0.9990 |
| 28 | 102710 | broches navideños | 1 | 0.9995 | 0.9986 | 1 | 0.786 | VERIFIED | 15,000 – 15,000 | 0.9990 |
| 29 | 102888 | ángel macramé hecho a mano para navidad | 1 | 0.9995 | 0.9986 | 1 | 0.900 | VERIFIED | 100,000 – 100,000 | 0.9990 |
| 30 | 102892 | cosmeticos | 1 | 0.9995 | 0.9986 | 1 | 0.800 | VERIFIED | 1,000 – 1,000 | 0.9990 |
| 31 | 102960 | adorno para carro mano dedo enmovimiento | 1 | 0.9995 | 0.9986 | 1 | 0.725 | VERIFIED | 18,990 – 18,990 | 0.9990 |
| 32 | 103017 | spray eliminación de lipomas | 1 | 0.9995 | 0.9986 | 1 | 0.857 | VERIFIED | 10,000 – 10,000 | 0.9990 |
| 33 | 103108 | rexaca el fin del guayabo | 1 | 0.9995 | 0.9986 | 1 | 0.840 | VERIFIED | 11,000 – 11,000 | 0.9990 |
| 34 | 103210 | zarcillos topo | 1 | 0.9995 | 0.9986 | 1 | 0.711 | VERIFIED | 13,000 – 13,000 | 0.9990 |
| 35 | 103232 | honey bee pomada | 1 | 0.9995 | 0.9986 | 1 | 0.775 | VERIFIED | 9,000 – 9,000 | 0.9990 |
| 36 | 103261 | gafas madrid ed limitada | 1 | 0.9995 | 0.9986 | 1 | 0.812 | VERIFIED | 15,000 – 15,000 | 0.9990 |
| 37 | 103263 | agarradera para bolsas | 1 | 0.9995 | 0.9986 | 1 | 0.750 | VERIFIED | 5,000 – 5,000 | 0.9990 |
| 38 | 103314 | descontaminador de cristales atomax | 1 | 0.9995 | 0.9986 | 1 | 0.733 | VERIFIED | 16,000 – 16,000 | 0.9990 |
| 39 | 103316 | cera hidrofóbica | 1 | 0.9995 | 0.9986 | 1 | 0.833 | VERIFIED | 10,000 – 10,000 | 0.9990 |
| 40 | 103331 | juguete mini cuchillo navaja 3d viral | 1 | 0.9995 | 0.9986 | 1 | 0.749 | VERIFIED | 7,500 – 7,500 | 0.9990 |
| 41 | 103390 | tono a tono plata | 1 | 0.9995 | 0.9986 | 1 | 0.709 | VERIFIED | 25,000 – 25,000 | 0.9990 |
| 42 | 103396 | bioaqua tonico facial hinojo de marino | 1 | 0.9995 | 0.9986 | 1 | 0.727 | VERIFIED | 10,900 – 10,900 | 0.9990 |
| 43 | 103443 | feromonas woman | 1 | 0.9995 | 0.9986 | 1 | 0.725 | VERIFIED | 22,000 – 22,000 | 0.9990 |
| 44 | 103594 | producto nuevo kit de reloj master | 1 | 0.9995 | 0.9986 | 1 | 0.781 | VERIFIED | 17,500 – 17,500 | 0.9990 |
| 45 | 103664 | cera quita rayones d | 1 | 0.9995 | 0.9986 | 1 | 0.718 | VERIFIED | 22,500 – 22,500 | 0.9990 |
| 46 | 103794 | sombrero de ala grande lazo ondulado | 1 | 0.9995 | 0.9986 | 1 | 0.760 | VERIFIED | 6,000 – 6,000 | 0.9990 |
| 47 | 103804 | sombrero de ala grande lazo estampado 2 | 1 | 0.9995 | 0.9986 | 1 | 0.760 | VERIFIED | 6,000 – 6,000 | 0.9990 |
| 48 | 103931 | crema reductora | 1 | 0.9995 | 0.9986 | 1 | 0.781 | VERIFIED | 12,000 – 12,000 | 0.9990 |
| 49 | 104085 | maxman gel para hombre | 1 | 0.9995 | 0.9986 | 1 | 0.733 | VERIFIED | 8,000 – 8,000 | 0.9990 |
| 50 | 104163 | reloj dije | 1 | 0.9995 | 0.9986 | 1 | 0.750 | VERIFIED | 3,000 – 3,000 | 0.9990 |

## 7. Regla ingenua (≤ 2 proveedores, sin incertidumbre) frente a v2

Ganadores ingenuos: **20,824** clústeres con 1–2 proveedores. Candidatos v2 (α = 0.1): **13,290**. Descartados: **7,534** (36.2 %).

Motivo del descarte (atribución contrafactual al mismo corte de `p_low`: ¿pasaría sin los pares pendientes? ¿pasaría con ρ visual?):

| motivo | descartados | con 1 proveedor | con 2 proveedores |
|---|---|---|---|
| pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento) | 7,141 | 5,551 | 1,590 |
| pares grises sin juzgar | 228 | 143 | 85 |
| baja cobertura de recuperación (sin embedding visual, ρ = 0.18) | 72 | 0 | 72 |
| pares aceptados sin fusionar | 55 | 22 | 33 |
| precio de venta no plausible (< 1,000 COP) | 38 | 38 | 0 |

### 10 ejemplos de ganadores ingenuos descartados

Los más «seguros» sin los pares pendientes (mayor `p_low` si se ignoraran). Se muestran hasta 3 unidades pendientes por clúster: miembro ↔ listado de otro proveedor.

**Clúster 106746 — cuencos plegables para mascotas 350 ml** · 1 proveedor(es) · p_low 0.5598 (sin pendientes: 0.9995) · PENDING · 17 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #1207710 cuencos plegables para mascotas 350 ML | Acuna | #791259 Correa Retráctil Para Mascotas De 5m | Teleproductos Bogotá | 16,900 | 0.807 | 0.711 | GRAY | gray_pending | 2 | 0.120 |
| #1207710 cuencos plegables para mascotas 350 ML | Acuna | #210427 PLATO COMEDERO METALICO GRANDE | 38353 | 7,000 | 0.846 | 0.140 | GRAY | gray_pending | 1 | 0.038 |
| #1207710 cuencos plegables para mascotas 350 ML | Acuna | #387316 Vaso De Silicona Plegable Viajero | D Alan`s gadgets | 11,000 | 0.889 | 0.117 | GRAY | gray_pending | 1 | 0.038 |

**Clúster 105194 — calzado zapato ortopédico versalles** · 1 proveedor(es) · p_low 0.7861 (sin pendientes: 0.9995) · PENDING · 5 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #918050 Calzado Zapato Ortopédico Versalles | Fabricalzado | #1011861 Calzado Pro | 251194 | 1 | — | 0.883 | GRAY | gray_pending | 2 | 0.153 |
| #918050 Calzado Zapato Ortopédico Versalles | Fabricalzado | #1772823 ZAPATO CORTO DE CUERO | calzado Bisonte | 110,000 | — | 0.874 | GRAY | gray_pending | 1 | 0.153 |
| #918050 Calzado Zapato Ortopédico Versalles | Fabricalzado | #1934493 TOMMY FIRMA | 20767 | 50,000 | 0.817 | 0.194 | GRAY | gray_pending | 1 | 0.038 |

**Clúster 113111 — shilajit original con invima** · 1 proveedor(es) · p_low 0.4293 (sin pendientes: 0.9995) · PENDING · 15 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #1876926 Shilajit Original con Invima | Rossy cosmetics | #1214314 Shilajit Original Con Invima Promo X2und | Sex Love Potion | 65,000 | 0.880 | 0.829 | GRAY | gray_pending | 1 | 0.120 |
| #1876926 Shilajit Original con Invima | Rossy cosmetics | #1664280 Combo Shilajit x2 | Resveratrol Colombia | 50,000 | 0.880 | 0.779 | GRAY | gray_pending | 2 | 0.120 |
| #1876926 Shilajit Original con Invima | Rossy cosmetics | #1316141 Shilajit Softgels X 30 | Distribuidora Suple UP | 30,000 | 0.856 | 0.635 | GRAY | gray_pending | 2 | 0.120 |

**Clúster 107917 — rejilla sifon lavaplatos en silicona** · 1 proveedor(es) · p_low 0.7963 (sin pendientes: 0.9995) · PENDING · 8 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #1462064 Rejilla Sifon Lavaplatos En Silicona | INOTEK | #209912 Filtro Atrapa Pelusa Para Lavadora | 8705 | 9,100 | 0.799 | 0.425 | GRAY | gray_pending | 2 | 0.038 |
| #1462064 Rejilla Sifon Lavaplatos En Silicona | INOTEK | #783326 Recogedor De Desechos Para Lava Loza | CELUCLOCK | 8,000 | 0.797 | 0.548 | GRAY | gray_pending | 1 | 0.038 |
| #1462064 Rejilla Sifon Lavaplatos En Silicona | INOTEK | #1170993 MALLA FILTRO PARA DRENAJE DESECHABLE | DAC | 10,000 | 0.803 | 0.421 | GRAY | gray_pending | 1 | 0.038 |

**Clúster 102786 — soporte de pared korintio para bicicleta** · 1 proveedor(es) · p_low 0.4707 (sin pendientes: 0.9995) · PENDING · 2 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #547007 Soporte de Pared Korintio para Bicicleta | korintio | #1737733 Soporte De Pared Para Bicicleta | KIDSHOP | 12,500 | 0.788 | 0.967 | ACCEPT | accept_unmerged | 2 | 0.509 |
| #547007 Soporte de Pared Korintio para Bicicleta | korintio | #1851363 Soporte Pared Bicicleta | Denuevoo | 18,000 | 0.788 | 0.845 | GRAY | gray_pending | 2 | 0.120 |

**Clúster 111478 — rodillera de gateo para bebé** · 1 proveedor(es) · p_low 0.5298 (sin pendientes: 0.9995) · VERIFIED · 1 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #1815566 RODILLERA DE GATEO PARA BEBÉ | Baby Panda Store Cúcuta | #303261 Rodilleras De Bebé Con Anti deslizante | Directo a casa | 6,500 | 0.787 | 0.919 | ACCEPT | accept_unmerged | 2 | 0.509 |

**Clúster 112378 — crystalmop mini trapero plegable** · 1 proveedor(es) · p_low 0.7327 (sin pendientes: 0.9995) · PENDING · 13 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #1851245 CrystalMop® MINI TRAPERO PLEGABLE | IMPOWINNER | #446090 MINI  MOP LIMPIADOR PEQUEÑO | tlovend | 16,000 | 0.880 | 0.494 | GRAY | gray_pending | 1 | 0.038 |
| #1851245 CrystalMop® MINI TRAPERO PLEGABLE | IMPOWINNER | #2092066 CEPILLO ELÉCTRICO MAGIC 5 EN 1 | 5935 | 20,000 | 0.791 | 0.417 | GRAY | gray_pending | 3 | 0.038 |
| #1851245 CrystalMop® MINI TRAPERO PLEGABLE | IMPOWINNER | #787301 Magic Brush Cepillo Limpieza Eléctrico 5 | 34004 | 16,500 | 0.791 | 0.372 | GRAY | gray_pending | 4 | 0.038 |

**Clúster 106425 — clip nasal x 4 + 30 repuestos** · 1 proveedor(es) · p_low 0.7452 (sin pendientes: 0.9995) · PENDING · 6 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #1134661 CLIP NASAL X 4 + 30 REPUESTOS | bere | #1903895 Kit De 4 Pinzas Nasales Imán Magnéticas | Alanashop | 22,900 | 0.830 | 0.634 | GRAY | gray_pending | 2 | 0.120 |
| #1134661 CLIP NASAL X 4 + 30 REPUESTOS | bere | #2137736 30 Dilatador Nasal antirronquido iman | impor house | 11,000 | 0.798 | 0.715 | GRAY | gray_pending | 2 | 0.120 |
| #1134661 CLIP NASAL X 4 + 30 REPUESTOS | bere | #1892423 KIT DE DILATADORES NASALES DEPORTIVOS | TV MARKET ONLINE | 13,000 | 0.811 | 0.635 | GRAY | gray_pending | 1 | 0.038 |

**Clúster 106254 — mini batidor portatil** · 1 proveedor(es) · p_low 0.2455 (sin pendientes: 0.9995) · PENDING · 25 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #1089824 Mini Batidor portatil | Triple Clean | #120371 BATIDOR 2 EN 1 | 22627 | 31,900 | 0.921 | 0.415 | GRAY | gray_pending | 2 | 0.038 |
| #1089824 Mini Batidor portatil | Triple Clean | #1917971 MINI LICUADORA PORTATIL | tlovend | 20,000 | 0.773 | 0.970 | GRAY | gray_pending | 7 | 0.120 |
| #1089824 Mini Batidor portatil | Triple Clean | #802284 Mini Licuadora Portatil Recargable | Grupo GAJ | 19,900 | 0.789 | 0.846 | GRAY | gray_pending | 5 | 0.120 |

**Clúster 106492 — cepillo masajeador** · 1 proveedor(es) · p_low 0.1845 (sin pendientes: 0.9995) · PENDING · 19 unidades pendientes · motivo: pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)

| miembro | proveedor | candidato | proveedor | precio | visual_cos | title_cos | banda | tipo | prov. nuevos | q |
|---|---|---|---|---|---|---|---|---|---|---|
| #1158053 Cepillo masajeador OHAYO-1633 | Ohayo beauty | #1972619 Cepillo Alisador | www.ventasbogota.com | 18,152 | — | 0.985 | ACCEPT | accept_unmerged | 6 | 0.509 |
| #1158053 Cepillo masajeador OHAYO-1633 | Ohayo beauty | #100769 Cepillo peine con sonajero | 8705 | 13,650 | — | 0.892 | GRAY | gray_pending | 1 | 0.153 |
| #1158053 Cepillo masajeador OHAYO-1633 | Ohayo beauty | #304850 Recojedor mas cepillo | Fantasías New York | 2,350 | — | 0.935 | GRAY | gray_pending | 1 | 0.153 |

## 8. Sensibilidad del número de candidatos (α = 0.10)

Cada fila cambia un parámetro y deja el resto en su valor por defecto. «Prior fijo» = el prior ajustado en la corrida base (aísla el efecto del parámetro); «re-ajustado» = empírico-Bayes consistente con el nuevo π.

| variante | prior | candidatos | p_low medio (≤ 2 prov.) | p_low ≥ 0.9 | p_low mínimo elegido |
|---|---|---|---|---|---|
| base | fijo | 13,290 | 0.7638 | 11,115 | 0.8002 |
| modelo «rho» del encargo (sin unidades pendientes) | fijo | 20,776 | 0.9779 | 18,959 | 0.8089 |
| ρ bajo (0.80 visual / 0.45 texto) | fijo | 13,257 | 0.7631 | 11,209 | 0.8000 |
| ρ alto (0.98 / 0.75) | fijo | 13,636 | 0.7761 | 11,539 | 0.8000 |
| q_gray × 0.5 | fijo | 15,502 | 0.8343 | 13,225 | 0.8000 |
| q_gray × 2 | fijo | 10,869 | 0.6678 | 9,443 | 0.8003 |
| q aceptado sin fusionar 0.3 | fijo | 13,294 | 0.7716 | 11,119 | 0.8002 |
| q aceptado sin fusionar 0.8 | fijo | 13,282 | 0.7545 | 11,111 | 0.8002 |
| q gris único (sin tiers de fused, re-estimada) | fijo | 12,339 | 0.7205 | 10,322 | 0.8000 |
| FDR pura (sin tope local) | fijo | 16,571 | 0.7638 | 11,115 | 0.4939 |
| intrusos: tasa 0 (λ = 0) | fijo | 12,911 | 0.7526 | 10,998 | 0.8000 |
| intrusos: tasa 0.25 | fijo | 13,720 | 0.7773 | 11,499 | 0.8002 |
| λ = 0.05 constante (encargo) | fijo | 13,655 | 0.7761 | 11,460 | 0.8002 |
| π = 0.9 | fijo | 13,075 | 0.7556 | 10,841 | 0.8000 |
| π = 0.5 | fijo | 11,970 | 0.7165 | 9,142 | 0.8000 |
| π = 0.25 | fijo | 11,341 | 0.6910 | 7,694 | 0.8027 |
| π = 0.5, prior re-ajustado | re-ajustado | 10,842 | 0.6741 | 5,318 | 0.8000 |
| π = 0.25, prior re-ajustado | re-ajustado | 0 | 0.5593 | 0 | — |

(235 s para 18 corridas.)

## 9. Cola de verificación para el juez (valor de la información)

Pares grises distintos, sin juzgar, que habría que juzgar para verificar los candidatos PENDING (en orden de `rank`) o para recuperar ganadores ingenuos descartados por pares sin resolver (en orden de `p_low` sin pendientes). Solo cuentan los pares que podrían añadir un proveedor.

| candidatos PENDING | pares grises a juzgar |
|---|---|
| primeros 50 | 47 |
| primeros 100 | 92 |
| primeros 500 | 462 |
| primeros 1,000 | 1,099 |
| primeros 5,000 | 12,597 |
| todos (6,492) | 19,842 |

| descartados recuperables | pares grises a juzgar |
|---|---|
| primeros 50 | 1,338 |
| primeros 100 | 2,999 |
| primeros 500 | 14,061 |
| primeros 1,000 | 27,287 |
| primeros 5,000 | 103,342 |
| todos (7,414) | 142,340 |

Cola en orden de prioridad (primeros 20,000 pares; cubre primero todos los candidatos PENDING): `docs/evidencia/winners-v2/cola-juez-cv2.1-nj.csv`.

## Lectura (escrita a mano por el agente-ganadores)

1. **La regla ingenua no sirve como lista de ganadores.** En `cv2.1-nj`, el 97 % de los clústeres PRODUCT (20,824) tiene 1–2 proveedores. La v1 los habría marcado a todos (auditoría §5). v2 retira **7,534 (36.2 %)**, y el 98.5 % de esos descartes (7,424) tiene **parecidos de otros proveedores sin resolver**. En 7,141 casos el parecido pertenece a un clúster que aportaría ≥ 2 proveedores de golpe: fragmentos de productos saturados, el caso H-018. El modelo lo ve porque cada unidad pendiente suma **todos** los proveedores de su clúster.
2. **Build sin juez.** Ningún par gris está juzgado dentro del build. 14,629 clústeres quedan PENDING, y los VERIFIED (4,345) son solo los que no tienen ningún parecido dudoso de otro proveedor. Aquí VERIFIED no significa que un juez lo confirmara. Entre los 13,290 candidatos, 6,492 son PENDING: su `p_low` ya descuenta la probabilidad de que los parecidos sean duplicados (`q` ≈ 0.04–0.15, estimada con los juicios de `pair_judgments` y corregida por la sensibilidad del juez), pero un juez puede cambiarla mucho.
3. **Sin imagen, «único» no significa único.** Los 2,477 candidatos UNVERIFIED no tienen embedding visual ni pares grises. Sin imagen, el pipeline solo ve el 18 % de los duplicados reales (H-072). Su `p_low` ≈ 0.97 se apoya en el prior: el 85 % de los productos del catálogo tiene un solo proveedor. Hay que tratarlos como hipótesis hasta la sonda de búsqueda en Dropi (D-009).
4. **El top-50 son productos sin ningún parecido dudoso** (VERIFIED, `p_low` 0.9995, `S₉₀` = 1), ordenados por margen hasta 0.70. Es la lista más defendible **dentro de la foto scrapeada**. No dice nada de la demanda (H-075) ni del resto de Dropi (π desconocido).
5. **Qué mueve la lista** (§8): `q` (lo que el juez resuelva) y π (la cobertura externa). `ρ` y `λ` apenas la mueven. El atajo del encargo (`ρ` según la fracción de grises, sin unidades explícitas) conservaría casi todos los ganadores ingenuos.
6. **Cola del juez** (§9): verificar los 1,000 primeros candidatos PENDING cuesta 1,099 juicios, y los 6,492 cuestan 19,842. La cola priorizada está en `docs/evidencia/winners-v2/cola-juez-cv2.1-nj.csv` (H-079).
7. **Build con juez:** la comparación está en `docs/evidencia/2026-09-25-winners-v2.md` (§10 y «Lectura»).
