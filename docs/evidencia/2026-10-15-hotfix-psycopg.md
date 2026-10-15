# Hotfix: psycopg 3 bloqueado por el control de aplicaciones (2026-10-15)

Agente: agente-hotfix-psycopg. Rama `fix/psycopg-bloqueado` (worktree `mse-wt-psycopg`), commit de código `70abccb`.
Hallazgos H-720…H-724, decisiones D-700…D-704 (propuestas). BD `mse_dev:5434` solo lectura.

## 1. Diagnóstico (solo lectura)

```
py -m pip list | grep -i "psycopg|pgvector|django|numpy"
  psycopg 3.3.4, psycopg-binary 3.3.4, psycopg-pool 3.3.1, psycopg2-binary 2.9.11, pgvector 0.4.2   (Python global 3.14.2)
.venv/Scripts/python.exe -m pip list
  psycopg2-binary 2.9.13, pgvector 0.5.0          (sin psycopg 3)
```

- Archivo bloqueado: `C:\Users\guerr\AppData\Local\Python\pythoncore-3.14-64\Lib\site-packages\psycopg_binary\_psycopg.cp314-win_amd64.pyd`
  (`Get-AuthenticodeSignature` → `NotSigned`; la libpq que lo acompaña, `psycopg_binary.libs\libpq-e464….dll`, tampoco va firmada).
  `HKLM:\SYSTEM\CurrentControlSet\Control\CI\Policy` → `VerifiedAndReputablePolicyState = 1` (Smart App Control activo).
- A las 11:30–11:34 `import psycopg` **carga** (3/3; `psycopg.pq.__impl__` = `binary`; `connection.connection` es `psycopg.Connection`). A las
  07:27–07:31 no cargaba (H-705, H-715). El bloqueo es intermitente: por eso el código no puede depender de él.
- Modo `python` puro con la libpq de psycopg2: no viable sin renombrar DLL (psycopg2 trae `libpq-<hash>.dll`, también sin firma). No se probó.
- No se tocaron políticas de Windows, Smart App Control ni paquetes globales. Acción del dueño: D-700.

## 2. Daño medido (bloqueo simulado)

Para ensayar el bloqueo: una carpeta con un `psycopg.py` que hace `raise ImportError("DLL load failed … simulated")`, delante en `PYTHONPATH`
(Django 5.2 entonces usa psycopg2, como el día del bloqueo). En el checkout principal (`desarrollo`, b5cd7ef, sin el arreglo):

```
PYTHONPATH=…/claude/blocked py -m pytest -q -p no:cacheprovider tests/test_pair_scorer_chunks.py tests/test_retrieval_db.py tests/test_cluster_v2_db.py tests/test_pair_scorer_db.py
→ 35 failed, 13 passed   (ImportError / TypeError al usar psycopg.Cursor, ServerCursor, cur.copy sobre una conexión psycopg2)
```

Rotos con el bloqueo: `retrieval.fetch_vectors` (y con él `clustering_v2.data.load_*`, `winners_v2.brand_search`, `type_competition`, `concept_search`
salvo su rama propia), `load_pair_table`, `load_pair_scores`, `load_pair_frame`, y las escrituras `write_candidate_pairs`, `update_pair_column`,
`clustering_v2.persist._copy`, `write_pair_scores`, `title_embeddings._copy_upsert`.

## 3. Arreglo

Nuevo `saturation_engine/services/pg_compat.py` (un solo punto):

| Función | psycopg 3 | psycopg2 (3 bloqueado) |
|---|---|---|
| `fetch_vectors(sql, params, dim)` | `ServerCursor` binario (como antes) | `SELECT q.c0, vector_send(q.c1::vector) FROM (<sql>) q(c0,c1)` en cursor con nombre; `parse_pgvector_send` |
| `iter_batches(sql, params, chunk, name=None)` | `raw.cursor()` / `raw.cursor(name=…)` + `fetchmany` | igual (misma API) |
| `copy_rows(cur, table, cols, rows)` | `cur.copy` + `write_row` | formato texto de COPY por `copy_expert` (vectores como literal pgvector, dict/list como JSON, NULL `\N`) |
| `parse_pgvector_send`, `parse_halfvec` | puros | puros |

`MSE_FORCE_PSYCOPG2=1` fuerza la rama psycopg2. Aplicado en: `retrieval` (`fetch_vectors`, `_raw_connection`, `write_candidate_pairs`,
`update_pair_column`), `clustering_v2/data.py` (`load_pair_table`, `load_pair_scores`, `_raw_connection`), `clustering_v2/persist.py` (`_copy`),
`pair_scorer/features.py` (`load_pair_frame`), `pair_scorer/predict.py` (`write_pair_scores`), `title_embeddings.py` (`_copy_upsert`: los `Jsonb`
pasan a dict y se envuelven solo en la rama psycopg 3), `winners_v2/concept_search.py` (`load_vectors` usa `pg_compat.fetch_vectors`; se quitan
`_fetch_bge_halfvec` y la prueba de `import psycopg`; `parse_halfvec` se reexporta). Scripts: `bands_v4_impacto.py`, `bands_v4_winners.py`,
`exp/psf_v2.py` usan `connection.connection.cursor()` (sin `import psycopg`; solo compilados).

## 4. Pruebas

```
py -m pytest -q -p no:cacheprovider tests/test_pg_compat.py tests/test_api_v2.py tests/test_brand_search.py tests/test_cluster_v2_*.py \
  tests/test_concept_search.py tests/test_concept_v2.py tests/test_pair_scorer*.py tests/test_retrieval.py tests/test_retrieval_db.py \
  tests/test_type_competition.py tests/test_winners_v2_*.py
→ 564 passed in 59.36 s                      (psycopg 3 cargando)
PYTHONPATH=…/claude/blocked  (mismo comando)
→ 564 passed in 56.23 s                      (psycopg 3 bloqueado; Django sobre psycopg2)
```

`tests/test_pg_compat.py` (9): parseo de `vector_send`/`halfvec_send`, formato de valores COPY, elección del motor (`MSE_FORCE_PSYCOPG2`, caché, `ImportError`),
`fetch_vectors` igual con los dos motores (tabla temporal), cursor de cliente = cursor con nombre, `copy_rows` texto contra una conexión psycopg2 real
(tabs, saltos de línea, `\`, ñ, NaN, NULL, jsonb, timestamptz, vector) y `title_embeddings._copy_upsert` en la rama psycopg2.

Prueba real (solo lectura, `mse_dev:5434`, 1,000 `emb_bge`, script en el área temporal de la sesión):

```
driver: psycopg            fetch_vectors: (1000,) (1000, 1024) float32 0.14 s | halfvec ref (1000, 1024) 0.03 s
ids equal: True | max|m - ref| = 1.2e-4 (redondeo halfvec) | float16(m) == ref: True
driver: psycopg2.extensions fetch_vectors: (1000,) (1000, 1024) float32 0.07 s | halfvec ref 0.05 s   (psycopg 3 bloqueado)
ids equal: True | float16(m) == ref: True
matrices float32 de los dos motores: bit a bit idénticas (np.array_equal = True)
escala: 4,134 vectores en 0.2 s por psycopg2 (≈ 20,000/s; 240,000 ≈ 12 s)
```

## 5. Pendiente

- Scripts con `psycopg.connect(...)` propio (H-723): `votos_analisis.py`, `votos_muestra.py`, `scripts/exp/{brand_dump_phrases,dropi_probe_*}.py`,
  `judge_benchmark.py`, `similarity_study.py`. Con el bloqueo activo: psycopg2.
- Dueño (opcional, D-700): excepción de control de aplicaciones para `…\site-packages\psycopg_binary\`.
- Reinicios (D-704): ninguno de scraper/loader/vectorizador; solo procesos Django largos ya levantados.
