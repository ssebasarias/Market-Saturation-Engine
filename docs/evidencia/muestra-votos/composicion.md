# Composición de la muestra de votos (generado por `scripts/analysis/votos_muestra.py`)

- Build `cv2.8`, semilla 20260930, 2026-09-30 16:30 (hora local).
- Universo elegible: 131572 clústeres; 128379 tras excluir contenido adulto.
- Elegidos: 200 (dueno_bueno 24, estratificado 156, variedades 20).
- Descartes durante la selección: 95 ({'grupo_tipo_repetido': 60, 'tope_proveedor': 32, 'duplicado_siglip': 1, 'revision_visual': 2}).

### Grupo

| grupo | n |
|---|---|
| estratificado | 156 |
| dueno_bueno | 24 |
| variedades | 20 |

### Categoría × grupo

| categoría | n | meta | dueño | variedades | estratificado | universo |
|---|---|---|---|---|---|---|
| hogar | 25 | 25 | 2 | 4 | 19 | 23255 |
| moda | 25 | 25 | 2 | 1 | 22 | 22533 |
| belleza | 20 | 20 | 3 | 1 | 16 | 14555 |
| tecnologia | 18 | 18 | 1 | 3 | 14 | 12303 |
| deportes | 16 | 16 | 1 | 0 | 15 | 9782 |
| otros | 15 | 15 | 1 | 2 | 12 | 8630 |
| jugueteria | 14 | 14 | 1 | 2 | 11 | 7187 |
| bienestar | 14 | 14 | 5 | 0 | 9 | 7892 |
| vehiculos | 13 | 13 | 0 | 3 | 10 | 6131 |
| herramientas | 13 | 13 | 1 | 2 | 10 | 6626 |
| salud | 12 | 12 | 6 | 0 | 6 | 4967 |
| bebe | 8 | 8 | 0 | 2 | 6 | 2555 |
| mascotas | 7 | 7 | 1 | 0 | 6 | 1963 |

### Banda de costo (baja < 25.000; media 25.000–60.000; alta ≥ 60.000 COP, precio del proveedor)

| valor | n | meta |
|---|---|---|
| baja | 67 | 67 |
| media | 67 | 67 |
| alta | 66 | 66 |

### Tipo (`type_kind`, tipo-v2; sin_medir = nulo)

| valor | n | meta |
|---|---|---|
| hero | 79 | 80 |
| catalog | 51 | 50 |
| insumo | 20 | 20 |
| sin_medir | 50 | 50 |

### Nivel de saturación (regla de la API: sat-v1 + piso de marca)

| valor | n | meta |
|---|---|---|
| muy_baja | 40 | 40 |
| baja | 40 | 40 |
| media | 40 | 40 |
| alta | 40 | 40 |
| descartable | 40 | 40 |

### Demanda (`demand_units` > 0)

| valor | n | meta |
|---|---|---|
| con_demanda | 69 | 70 |
| sin_demanda | 131 | 130 |

### Variedades por término

| término | n |
|---|---|
| balde | 4 |
| cable | 5 |
| control remoto | 3 |
| cuaderno | 3 |
| planeador | 2 |
| repuesto | 3 |

### Buenos del dueño excluidos por los filtros

| product_id | nombre | motivo |
|---|---|---|
| 2054923 | tirador de mano con cable | foto no real (foto-siglip-lr-v1: False) |

- Costo: mínimo 2.200. mediana 34.000. máximo 580.000 COP.
- Fotos: 200 archivos, 5.65 MB en total (media 29 KB); lado mayor 480 px, JPEG calidad 80.
- Duplicados visuales: ninguna pareja elegida con pHash ≤ 8 ni coseno SigLIP ≥ 0.93 (se comprueba al elegir; verificación final abajo).

### Verificación final de fotos

| comprobación | valor |
|---|---|
| fotos_faltan | [] |
| fotos_ok | 200 |
| phash_min | 14 |
| sha1_repetidos | 0 |
| siglip_con_vector | 200 |
| siglip_max | 0.9129 |
