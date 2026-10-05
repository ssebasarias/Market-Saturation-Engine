# Orden «éxito» `exito-v1`: dueño + confirmación del dropshipper + concepto

- `scripts/analysis/exito_v1.py`, 2026-10-05 16:05 (hora local); rasgos de `cv2.9`.
- 199 productos con voto sí/no del dueño y voto del dropshipper. Cruces (dueño, dropshipper): ND 13, NN 136, NS 2, SD 10, SN 30, SS 8.
- Etiqueta graduada g = 0.75·dueño + 0.25·dropshipper (sí 1, duda 0.5, no 0).

## 1. Validación cruzada (5 pliegues × 20 repeticiones; estratos dueño × sí del dropshipper)

| variante | AUC dueño (p5) | AUC dropshipper (p5) | AUC sí de ambos (p5) | C graduada (p5) |
|---|---|---|---|---|
| v0.1 | 0.759 (0.737) | 0.777 (0.762) | 0.810 (0.791) | 0.721 (0.706) |
| v1-g | 0.757 (0.735) | 0.769 (0.749) | 0.804 (0.785) | 0.721 (0.707) |
| v1-g+C90/80 | 0.751 (0.734) | 0.765 (0.749) | 0.796 (0.776) | 0.715 (0.703) |
| v1-g+C85/70 | 0.747 (0.729) | 0.762 (0.742) | 0.788 (0.771) | 0.712 (0.700) |
| v1-g+C80/60 | 0.741 (0.723) | 0.753 (0.736) | 0.776 (0.761) | 0.706 (0.695) |
| v1-g+C70/50 | 0.735 (0.718) | 0.747 (0.731) | 0.765 (0.747) | 0.699 (0.687) |
| v0.1+C70/50 | 0.738 (0.719) | 0.754 (0.742) | 0.772 (0.754) | 0.701 (0.688) |
| v1-g+Ccal | 0.749 (0.731) | 0.768 (0.753) | 0.814 (0.799) | 0.715 (0.702) |

## 2. Permutación

200 barajados de los pares (dueño, dropshipper); T = máximo entre variantes de la media (1 repeticiones). C graduada: T 0.728, nula p95 0.588, **p = 0.0050**. AUC del dueño: T 0.766, nula p95 0.601, **p = 0.0050**.

## 3. Cabeza simulada en `cv2.9` (orden de la API: mezcla √k y desempates)

Niveles de concepto entre los 20 / 48 primeros (`mid*` = uso distinto, cuenta como medio):

| variante | low | mid | mid* | high | saturated | sin determinar | lleno (high+sat) top 20 | top 48 |
|---|---|---|---|---|---|---|---|---|
| v0.1 | 10/24 | 3/4 | 0/3 | 2/3 | 1/2 | 4/12 | 3 | 5 |
| v1-g | 10/25 | 2/4 | 0/2 | 2/3 | 1/2 | 5/12 | 3 | 5 |
| v1-g+C90/80 | 10/28 | 2/4 | 0/2 | 1/1 | 0/0 | 7/13 | 1 | 1 |
| v1-g+C85/70 | 10/28 | 2/4 | 0/2 | 1/1 | 0/0 | 7/13 | 1 | 1 |
| v1-g+C80/60 | 10/28 | 2/4 | 0/2 | 1/1 | 0/0 | 7/13 | 1 | 1 |
| v1-g+C70/50 | 10/28 | 2/5 | 0/2 | 0/0 | 0/0 | 8/13 | 0 | 0 |
| v0.1+C70/50 | 10/27 | 3/5 | 0/3 | 0/0 | 0/0 | 7/13 | 0 | 0 |
| v1-g+Ccal | 20/46 | 0/0 | 0/0 | 0/0 | 0/2 | 0/0 | 0 | 2 |
| v0.1 (cv2.9 hoy) | 10/24 | 3/4 | 0/3 | 2/3 | 1/2 | 4/12 | 3 | 5 |

## 4. Factores

- `v0.1`: vendibilidad [0.67, 0.93, 1.46]; tipo {'hero': 1.79, 'catalog': 0.44, 'insumo': 0.42, 'none': 1.08}; concepto —
- `v1-g`: vendibilidad [0.66, 0.93, 1.47]; tipo {'hero': 1.73, 'catalog': 0.46, 'insumo': 0.41, 'none': 1.07}; concepto —
- `v1-g+C90/80`: vendibilidad [0.66, 0.93, 1.47]; tipo {'hero': 1.73, 'catalog': 0.46, 'insumo': 0.41, 'none': 1.07}; concepto {'low': 1.0, 'mid': 1.0, 'high': 0.9, 'saturated': 0.8, 'unknown': 1.0}
- `v1-g+C85/70`: vendibilidad [0.66, 0.93, 1.47]; tipo {'hero': 1.73, 'catalog': 0.46, 'insumo': 0.41, 'none': 1.07}; concepto {'low': 1.0, 'mid': 1.0, 'high': 0.85, 'saturated': 0.7, 'unknown': 1.0}
- `v1-g+C80/60`: vendibilidad [0.66, 0.93, 1.47]; tipo {'hero': 1.73, 'catalog': 0.46, 'insumo': 0.41, 'none': 1.07}; concepto {'low': 1.0, 'mid': 1.0, 'high': 0.8, 'saturated': 0.6, 'unknown': 1.0}
- `v1-g+C70/50`: vendibilidad [0.66, 0.93, 1.47]; tipo {'hero': 1.73, 'catalog': 0.46, 'insumo': 0.41, 'none': 1.07}; concepto {'low': 1.0, 'mid': 1.0, 'high': 0.7, 'saturated': 0.5, 'unknown': 1.0}
- `v0.1+C70/50`: vendibilidad [0.67, 0.93, 1.46]; tipo {'hero': 1.79, 'catalog': 0.44, 'insumo': 0.42, 'none': 1.08}; concepto {'low': 1.0, 'mid': 1.0, 'high': 0.7, 'saturated': 0.5, 'unknown': 1.0}
- `v1-g+Ccal`: vendibilidad [0.66, 0.93, 1.47]; tipo {'hero': 1.73, 'catalog': 0.46, 'insumo': 0.41, 'none': 1.07}; concepto {'low': 1.36, 'mid': 0.71, 'high': 0.78, 'saturated': 1.15, 'unknown': 0.97}

## 5. Decisión

Regla: entre `v1-g` + un factor de la rejilla, las que tienen AUC del dueño ≥ la de v0.1 − 0.01 (p5 ≥ 0.65), C graduada ≥ la de v0.1 − 0.01, permutación de la C graduada p < 0.05 y menos conceptos llenos (high + saturated) entre los 48 primeros que `cv2.9` hoy; se elige la del factor más fuerte. Pasan: ['v1-g+C90/80']. Elegida: **v1-g+C90/80**.

## 6. Los 20 primeros con `v1-g+C90/80` (simulados)

| # | título | categoría | concepto | éxito | por qué |
|---|---|---|---|---|---|
| 1 | gomitas potenc chontaduro dropi cup | Bienestar | mid | 78 | Bienestar: el dueño dijo sí al 49% (suavizado); vendibilidad alta (×1.47); INVIMA verificado (×1.50) |
| 2 | clorofila alogreen con invima | Belleza | — | 62 | Belleza: el dueño dijo sí al 35% (suavizado); vendibilidad alta (×1.47); INVIMA declarado (×1.15) |
| 3 | emagrass 60 discos masticables | Salud | low | 60 | Salud: el dueño dijo sí al 34% (suavizado); vendibilidad alta (×1.47); INVIMA declarado (×1.15) |
| 4 | gomas kids multivitaminico | Bienestar | high | 77 | Bienestar: el dueño dijo sí al 49% (suavizado); vendibilidad alta (×1.47); concepto concurrido (7–12) (×0.90); INVIMA verificado (×1.50) |
| 5 | rebanador de queso | Importados | low | 49 | otras categorías: el dueño dijo sí al 27% (suavizado); vendibilidad alta (×1.47) |
| 6 | mobika suplemento articular | Mascotas | low | 48 | Mascotas: el dueño dijo sí al 27% (suavizado); vendibilidad alta (×1.47) |
| 7 | ashwan d life con invima | Salud | low | 60 | Salud: el dueño dijo sí al 34% (suavizado); vendibilidad alta (×1.47); INVIMA declarado (×1.15) |
| 8 | carduus mar con invima | Bienestar | low | 74 | Bienestar: el dueño dijo sí al 49% (suavizado); vendibilidad alta (×1.47); INVIMA declarado (×1.15) |
| 9 | alma serum kit | Belleza | low | 58 | Belleza: el dueño dijo sí al 35% (suavizado); vendibilidad alta (×1.47) |
| 10 | torox vigorizante 125ml | Sex Shop | mid | 40 | Adulto: sin votos en la categoría, tasa global 21%; vendibilidad alta (×1.47) |
| 11 | pumosan día caja x 24 sobres invima | Bienestar | — | 74 | Bienestar: el dueño dijo sí al 49% (suavizado); vendibilidad alta (×1.47); INVIMA declarado (×1.15) |
| 12 | natural system castaño de indias 500 mg | Salud | — | 60 | Salud: el dueño dijo sí al 34% (suavizado); vendibilidad alta (×1.47); INVIMA declarado (×1.15) |
| 13 | vysion plus privado c | Alimentos y Bebidas | — | 49 | otras categorías: el dueño dijo sí al 27% (suavizado); vendibilidad alta (×1.47) |
| 14 | collar abrazo eterno mascota perro | Mascotas | low | 48 | Mascotas: el dueño dijo sí al 27% (suavizado); vendibilidad alta (×1.47) |
| 15 | profesional hair care-minoxidil 5% | Belleza | low | 58 | Belleza: el dueño dijo sí al 35% (suavizado); vendibilidad alta (×1.47) |
| 16 | pumosan noche caja x 24 sobres invima | Bienestar | — | 74 | Bienestar: el dueño dijo sí al 49% (suavizado); vendibilidad alta (×1.47); INVIMA declarado (×1.15) |
| 17 | semillas de jazmin agua luz y mil aromas | Natural Home | low | 32 | Hogar: el dueño dijo sí al 16% (suavizado); vendibilidad alta (×1.47) |
| 18 | rompecabezas metal puzzle 20 pcs iq test | Jugueteria | low | 32 | Juguetería: el dueño dijo sí al 15% (suavizado); vendibilidad alta (×1.47) |
| 19 | pastillas goji + ginger | Salud | — | 60 | Salud: el dueño dijo sí al 34% (suavizado); vendibilidad alta (×1.47); INVIMA declarado (×1.15) |
| 20 | batido morado lipofiber x 500 invima | Bienestar | — | 74 | Bienestar: el dueño dijo sí al 49% (suavizado); vendibilidad alta (×1.47); INVIMA declarado (×1.15) |

Tiempo: 170 s.
