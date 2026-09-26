# Tablas de la evidencia (generadas por `scripts/ingenieria_refresco2_report.py`)

## Enriquecimiento: `COPY` + `UPDATE` frente a en memoria + `COPY` (tablas temporales)

| muestra | pares | COPY viejo s | UPDATE visual s | UPDATE pHash s | viejo total s | enriquecer en memoria s | COPY nuevo s | nuevo total s | discrepancias | tabla vieja MB | tabla nueva MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5,000 productos | 39,548 | 0.67 | 3.22 | 2.01 | 5.90 | 0.48 | 0.67 | 1.15 | 0 | 35.20 | 13.80 |
| 20,000 productos | 417,405 | 6.33 | 17.12 | 12.46 | 35.91 | 3.96 | 6.51 | 10.47 | 0 | 364.10 | 138.00 |

## kNN exacto de un carril (sintético, sin BD)

| archivo | n | dim | chunk | hilos | carril viejo s (est.) | carril nuevo s (est.) | × | idéntico |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bench-knn-145000 | 145,000 | 1,152 | 1,024 | 8 | 276.90 | 129.60 | 2.14 | sí |
| bench-knn-240000-d1024 | 240,000 | 1,024 | 1,024 | 8 | 827.70 | 367.80 | 2.25 | sí |
| bench-knn-240000-d384 | 240,000 | 384 | 1,024 | 8 | 729.00 | 237.20 | 3.07 | sí |
| bench-knn-240000 | 240,000 | 1,152 | 1,024 | 8 | 1,226.60 | 378.30 | 3.24 | sí |

## Carril pHash (sintético)

| archivo | hashes | pares | viejo s | nuevo s | × | idéntico |
|---|---:|---:|---:|---:|---:|---:|
| bench-phash-100000 | 100,000 | 199,869 | 52.08 | 13.70 | 3.80 | sí |

## Pares sobre datos reales, código anterior frente al nuevo (misma foto de la BD)

| productos | pares | carriles viejo s | carriles nuevo s | idénticos | hilos |
|---|---:|---:|---:|---:|---:|
| 40,000 | 1,260,698 | 68.74 | 38.93 | sí | 8 |

## Estimación a 240,000 productos y 15,000,000 pares (segundos)

| paso | código anterior | fix/refresco-2 | base |
|---|---:|---:|---:|
| carga, title_core, merge y señales | 195 | 195 | lineal en productos / pares |
| kNN visual + MiniLM + bge | 2,783 | 983 | sintético a 240k (bench-knn-240000*) |
| carril pHash | 505 | 113 | cuadrático en hashes (173,744 → 286,675) |
| enriquecimiento | 7,569 | 106 | viejo: UPDATE de cv2.5 × pares; nuevo: en memoria |
| COPY | 261 | 268 | cv2.5 × pares (+ columnas: muestra de 20k) |
| **total pares + enriquecimiento** | 11,313 | 1,665 | 189 min → 28 min |

## Vectorizador: prueba de memoria (servidor HTTPS local en otro proceso, generador falso, torch y transformers importados)

| variante | ciclos | imágenes | privada ciclo 1 MB | privada final MB | máx MB | MB/ciclo (2.ª mitad) | loops vivos (censos) | SSLProtocol vivos | gc final objetos | gc final MB | gc por ciclo (objetos, media desde el 2.º) | gc por ciclo s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A · código anterior (asyncio.run por ciclo) · con timeouts · 3.14.2 aiohttp 3.13.5 | 30 | 2,627 | 2,090.10 | 2,121.90 | 2,121.90 | 1.17 | 10/20/30 | 23/49/78 | 2,521 | 37.20 | — | — |
| A · código anterior (asyncio.run por ciclo) · sin timeouts · 3.14.2 aiohttp 3.13.5 | 60 | 5,907 | 2,087.00 | 2,083.50 | 2,089.70 | -0.08 | 0/0/0 | 0/0/0 | 0 | 0.00 | — | — |
| B · loop único, sin gc · con timeouts · 3.14.2 aiohttp 3.13.5 | 30 | 2,623 | 1,425.10 | 1,429.40 | 1,431.90 | 0.21 | 1/1/1 | 3/3/2 | 117 | 1.80 | — | — |
| C · loop único + gc/empty_cache · con timeouts · 3.14.2 aiohttp 3.13.5 | 30 | 2,669 | 1,434.20 | 1,436.20 | 1,439.70 | 0.06 | 1/1/1 | 3/3/2 | 0 | 0.00 | 0.00 | 0.14 |

## Vectorizador real (daemon del orquestador, código anterior): memoria privada cada minuto

| pid | arranque | primera muestra | MB | última muestra | MB | máx MB | a las | muestras |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 69220 | 22:22:11 | 22:28:41 | 9,313 | 23:36:57 | 10,244 | 10,540 | 23:27:45 | 68 |
