# Composición de la muestra de la ronda 2 (generado por `scripts/analysis/votos_muestra_r2.py`)

- Build `cv2.9`, semilla 20261015, 2026-10-15 08:02 (hora local).
- `exito` leído a las 2026-10-15 07:55:46 (instantánea REPEATABLE READ): versión {'exito-v1': 144843}; 144843 de 144843 clústeres con puntuación.
- Universo elegible: 134088 clústeres; 130731 sin contenido adulto; 58866 candidatos (en el orden éxito y fuera de la ronda 1).
- Elegidos: 200 (apuesta 50, duda 70, parecido 40, no_probable 25, control 15).
- Descartes durante la selección: 40 ({'mismo_producto': 1, 'titulo_parecido': 2, 'http_403': 2, 'duplicado_siglip': 2, 'title_core_repetido': 4, 'concepto_parecido': 5, 'revision_visual': 2, 'tope_proveedor': 21, 'grupo_tipo_repetido': 1}).

### Estrato (meta exacta)

| estrato | n | meta |
|---|---|---|
| apuesta | 50 | 50 |
| duda | 70 | 70 |
| parecido | 40 | 40 |
| no_probable | 25 | 25 |
| control | 15 | 15 |

### Categoría × estrato

| categoría | n | apuesta | duda | parecido | no_probable | control | universo |
|---|---|---|---|---|---|---|---|
| belleza | 29 | 9 | 4 | 12 | 0 | 4 | 14726 |
| bienestar | 25 | 9 | 3 | 9 | 0 | 4 | 7791 |
| hogar | 20 | 3 | 14 | 1 | 2 | 0 | 22795 |
| mascotas | 17 | 7 | 4 | 6 | 0 | 0 | 1929 |
| moda | 16 | 0 | 6 | 1 | 8 | 1 | 23835 |
| tecnologia | 15 | 1 | 6 | 3 | 4 | 1 | 12385 |
| salud | 15 | 6 | 4 | 4 | 0 | 1 | 4936 |
| vehiculos | 12 | 2 | 5 | 2 | 2 | 1 | 6576 |
| jugueteria | 12 | 2 | 8 | 0 | 2 | 0 | 7520 |
| deportes | 11 | 1 | 4 | 0 | 4 | 2 | 10104 |
| otros | 10 | 6 | 4 | 0 | 0 | 0 | 8849 |
| bebe | 9 | 2 | 3 | 1 | 2 | 1 | 2483 |
| herramientas | 9 | 2 | 5 | 1 | 1 | 0 | 6802 |

### banda_costo

| banda_costo | n | apuesta | duda | parecido | no_probable | control |
|---|---|---|---|---|---|---|
| baja | 82 | 29 | 14 | 22 | 9 | 8 |
| media | 90 | 19 | 41 | 17 | 8 | 5 |
| alta | 28 | 2 | 15 | 1 | 8 | 2 |

### tipo

| tipo | n | apuesta | duda | parecido | no_probable | control |
|---|---|---|---|---|---|---|
| hero | 132 | 50 | 42 | 22 | 11 | 7 |
| catalog | 1 | 0 | 0 | 0 | 0 | 1 |
| insumo | 1 | 0 | 0 | 1 | 0 | 0 |
| sin_medir | 66 | 0 | 28 | 17 | 14 | 7 |

### saturacion

| saturacion | n | apuesta | duda | parecido | no_probable | control |
|---|---|---|---|---|---|---|
| muy_baja | 94 | 44 | 31 | 12 | 4 | 3 |
| baja | 14 | 2 | 3 | 4 | 3 | 2 |
| media | 16 | 4 | 6 | 1 | 4 | 1 |
| alta | 57 | 0 | 30 | 11 | 14 | 2 |
| descartable | 19 | 0 | 0 | 12 | 0 | 7 |

### demanda

| demanda | n | apuesta | duda | parecido | no_probable | control |
|---|---|---|---|---|---|---|
| con_demanda | 59 | 33 | 16 | 1 | 5 | 4 |
| sin_demanda | 141 | 17 | 54 | 39 | 20 | 11 |

### prob_si y exito_score por estrato (mediana; mín–máx)

| estrato | prob_si mediana | prob_si rango | exito_score mediana |
|---|---|---|---|
| apuesta | 0.483 | 0.180–0.616 | 48.9 |
| duda | 0.225 | 0.217–0.231 | 19.0 |
| parecido | 0.479 | 0.168–0.667 | 41.4 |
| no_probable | 0.175 | 0.094–0.393 | 10.7 |
| control | 0.311 | 0.080–0.582 | 27.8 |

### Parecidos por ganador

| product_id del ganador | título | vecinos elegidos |
|---|---|---|
| 1627516 | Recolector de cacas de mascotas talla l | 5 |
| 1744080 | Base de maquillaje serum 10 | 5 |
| 1857663 | Camara de reversa espejo | 5 |
| 1979392 | Banda Anticólico Digital | 5 |
| 2103724 | Multivitaminico colvid | 5 |
| 2137858 | umex Bálsamo Reparador | 5 |
| 2151741 | Mascarilla labial glizen x 1 | 5 |
| 2222301 | Serum Premium NAD+ Peptide | 5 |

### Controles por voto del dueño en la ronda 1

| voto del dueño | n |
|---|---|
| si | 7 |
| no | 7 |
| duda | 1 |

### Modelo de P(sí) (votos de la ronda 1, validación cruzada 5 × 5)

| rasgos | AUC | AUC p5 | exactitud balanceada | Brier |
|---|---|---|---|---|
| solo estratos | 0.800 | 0.782 | 0.754 | 0.149 |
| estratos + imagen + título | 0.849 | 0.839 | 0.788 | 0.143 |

- Modelo elegido: **estratos+imagen+titulo**; frontera de P(sí) = 0.224 (exactitud balanceada 0.821); 199 productos de entrenamiento, 48 sí.

- Costo: mínimo 1.000. mediana 28.000. máximo 347.100 COP;
- Fotos: 200 archivos, 5.27 MB; lado mayor 480 px, JPEG calidad 80.

### Verificación final de fotos

| comprobación | valor |
|---|---|
| fotos_faltan | [] |
| fotos_ok | 200 |
| phash_min | 10 |
| sha1_repetidos | 0 |
| siglip_max | 0.9164 |
