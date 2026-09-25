# Hashes perceptuales de imágenes (`image_hashes`)

Señal barata y de alta precisión para detectar **la misma foto re-subida por
otro proveedor** (research 01 §5-§6; plan v2, fase 0c). Complementa a SigLIP:
el embedding dice "se parecen", el hash dice "es literalmente la misma foto".

## Qué se guarda

Tabla `image_hashes` (modelo `ImageHash`, migración `0004_image_hashes`), una
fila por `product_images.id`:

| Columna | Contenido |
|---|---|
| `image_id` (PK) / `product_id` | imagen y producto (FK redundante para agrupar sin JOIN) |
| `phash`, `dhash`, `ahash` | hashes de 64 bits (8×8) en hex, 16 caracteres; `phash` y `dhash` indexados |
| `phash_int` | los mismos bits del pHash como `bigint` con signo (XOR + popcount) |
| `width`, `height`, `bytes` | tamaño de la imagen descargada |
| `status`, `error` | `OK`, `DOWNLOAD_ERROR` (`http_403`, `timeout`, `no_url`…) o `DECODE_ERROR` |
| `computed_at` | fecha del cálculo |

Los bytes descargados **no se guardan**: se hashean en memoria y se descartan.

## Cómo se calcula

```bash
py manage.py compute_image_hashes                  # todas (principales primero)
py manage.py compute_image_hashes --only-missing   # reanudar
py manage.py compute_image_hashes --retry-errors   # reintentar errores
py manage.py compute_image_hashes --main-only --limit 500
```

- `saturation_engine/services/image_hashing.py`: `compute_hashes(bytes)`
  (aplica la orientación EXIF y aplana la transparencia sobre blanco antes de
  hashear), `hamming(a, b)`, `resolve_image_url()` / `image_url_candidates()`
  (reexportadas de `services/image_urls.py`, D-184) y el descargador asíncrono
  (aiohttp; 16 conexiones, tope global de 25 req/s, timeout 20 s, 2 reintentos
  con backoff en timeouts/5xx/429; si el CDN responde 429/503 baja el tope a la
  mitad).
- `product_images.url` guarda la clave S3 **cruda** (espacios, `Ñ`, `%`, `#`,
  `?`…). Se pide primero la URL guardada tal cual (solo se codifica lo ilegal;
  `%20` ya codificado no se recodifica, H-220) y, si el CDN responde 4xx, la clave
  completa codificada (`quote(key, safe="/")`): un cliente ingenuo toma `#` como
  fragmento y `%xx` como escape y recibe **403** (ver H-081).
- Las filas con el dominio de relleno `https://cdn.example.com/` (loader sin
  `IMAGE_CDN_BASE`, H-216) y las rutas relativas se piden a `IMAGE_CDN_BASE`.
- Una URL compartida por varias filas se descarga una sola vez.

## Cómo se usa

```python
from saturation_engine.services.image_duplicates import (
    find_cross_supplier_duplicates, free_positive_pairs, find_placeholder_hashes,
    find_generic_images, load_hash_rows, load_titles)

etiquetas = free_positive_pairs(max_hamming=2)          # positivos libres (~95 % visual)
pares = find_cross_supplier_duplicates(max_hamming=4)   # crudo, para features
placeholders = find_placeholder_hashes(max_products=50) # misma foto en > 50 productos
genericas = find_generic_images(load_hash_rows(), load_titles())
```

- `PairHit`: `product_a < product_b`, proveedores, par de imágenes más cercano,
  `hamming` mínimo sobre todos los pares de imágenes, `dhash_hamming` de ese
  par, `n_image_pairs`, `same_supplier` (solo con `include_same_supplier=True`)
  y `low_information` (una de las dos fotos es de fondo plano).
- Iguales exactos: self-join SQL sobre `phash`. Casi iguales: búsqueda
  multi-índice por palomar (64 bits en `max_hamming + 1` segmentos) — exacta,
  no pierde pares que difieren en los primeros bits.
- Filtros (por imagen, antes de emparejar):
  - placeholders: pHash en más de 50 productos (siempre);
  - `exclude_low_information`: aHash con `|unos − 32| ≥ 13` (fotos negras,
    blancas, objeto delgado sobre blanco);
  - `exclude_generic`: la foto aparece (≤ 4 bits) en ≥ 6 productos cuyos
    títulos no comparten palabras ("PRODUCTO PRIVADO", logos, plantillas).
- El pHash de `imagehash` siempre tiene 32 unos, así que las distancias son
  **pares**: los umbrales útiles son 0, 2 y 4.

En SQL, la distancia entre dos imágenes:

```sql
SELECT bit_count((a.phash_int # b.phash_int)::bit(64)) FROM image_hashes a, image_hashes b WHERE …;
```

## Reporte

```bash
py manage.py image_duplicates_report --json r.json --pairs-csv pares.csv
py manage.py image_duplicates_report --max-hamming 10 --skip-nn --examples 0
```

Cobertura, placeholders, imágenes genéricas, pares por distancia (con
concordancia de títulos como indicador de precisión), etiquetas libres,
distribución de la distancia al vecino más cercano y ejemplos. Resultado de la
primera corrida: `docs/evidencia/2026-09-24-image-hashes.md`.

## Umbrales recomendados (D-046)

| Uso | Regla | Precisión visual |
|---|---|---|
| Etiqueta positiva libre | `free_positive_pairs(max_hamming=2)` (747 pares) | 19/20 a d=0, 19/20 a d=2 |
| Candidato fuerte / feature | `hamming ≤ 4` sin fondo plano ni genérica (939 pares) | d=4: 15/20 misma foto + 3/20 variante de color |
| Nunca como match | fondo plano, o `hamming ≥ 6` | fondo plano: 0/30 |

pHash no ve el color (variantes de color de la misma foto de estudio chocan) y
falla con rotaciones, recortes fuertes y collages: por eso es una feature más
del Decider (`min_hamming`, `n_image_pairs`, `low_information`) y no un
veredicto.
