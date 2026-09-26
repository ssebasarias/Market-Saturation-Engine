# Auditoría 2 · flujo del dato y pérdidas por paso en `cv2.5`

- Generado por `py scripts/analysis/auditoria2_flujo.py` el 2026-09-25 22:10 (hora local, UTC-0500).
- BD `mse_dev` (solo lectura: sesión `READ ONLY`), build de clústeres `cv2.5` (foto con corte `2026-09-25T15:00:00-05:00`), identidad `sg-v1`.
- Tablas generadas por script; nada se copió a mano.

## 1. Carga e higiene (foto con corte)

```sql
SELECT listing_kind, is_active, count(*) FROM products
WHERE created_at <= '2026-09-25T15:00:00-05:00' GROUP BY 1, 2 ORDER BY 3 DESC
```

| listing_kind | activo | listados |
|---|---:|---:|
| PRODUCT | sí | 106,964 |
| SHIPPING_FEE | sí | 90 |
| TEST_OR_PLACEHOLDER | sí | 34 |
| SERVICE_OR_ADJUSTMENT | sí | 31 |

## 2. Señales por listado (universo del build)

```sql
WITH u AS (SELECT product_id FROM cluster_membership_v2 WHERE build_version = 'cv2.5' AND level = 'PRODUCT')
SELECT count(*) AS universo,
  count(*) FILTER (WHERE EXISTS (SELECT 1 FROM product_images i WHERE i.product_id = u.product_id)) AS con_galeria,
  count(*) FILTER (WHERE EXISTS (SELECT 1 FROM image_hashes h WHERE h.product_id = u.product_id AND h.status = 'OK')) AS con_hash_ok,
  count(*) FILTER (WHERE EXISTS (SELECT 1 FROM product_embeddings e WHERE e.product_id = u.product_id)) AS con_visual,
  count(*) FILTER (WHERE NOT EXISTS (SELECT 1 FROM product_embeddings e WHERE e.product_id = u.product_id)
                     AND EXISTS (SELECT 1 FROM product_images i WHERE i.product_id = u.product_id)) AS galeria_sin_visual,
  count(*) FILTER (WHERE NOT EXISTS (SELECT 1 FROM product_images i WHERE i.product_id = u.product_id)) AS sin_galeria,
  count(*) FILTER (WHERE EXISTS (SELECT 1 FROM product_title_embeddings t WHERE t.product_id = u.product_id AND t.emb_bge IS NOT NULL)) AS con_titulo_bge,
  count(*) FILTER (WHERE EXISTS (SELECT 1 FROM product_concepts c WHERE c.product_id = u.product_id AND c.concept_key IS NOT NULL)) AS con_concepto
FROM u
```

| señal | listados | % del universo | qué pasa si falta |
|---|---:|---:|---:|
| universo del build (activos `PRODUCT`, `created_at` ≤ T) | 106,964 | 100 % | — |
| con galería (`product_images`) | 101,707 | 95.1 % | sin foto: solo texto |
| con algún hash de imagen OK | 100,905 | 94.3 % | sin carril pHash |
| con embedding visual SigLIP | 100,233 | 93.7 % | carril solo texto: ρ = 0.18 (H-072); `TEXT_ONLY`/`TITLE_EXACT` sin foto |
| … galería sin embedding (descarga fallida o no vectorizado) | 1,474 | 1.4 % | ídem |
| … sin galería | 5,257 | 4.9 % | ídem |
| con embedding de título bge-m3 | 106,964 | 100.0 % | — |
| con concepto canónico (`concept_key`) | 17,858 | 16.7 % | sin concepto: no entra en FAMILY por concepto; **el concepto no se usa para emparejar** |

## 3. Recuperación (`candidate_pairs`, 145,456 productos, top-50 por carril)

```sql
WITH x AS (
  SELECT pid_a pid, visual_cos v FROM candidate_pairs
  WHERE NOT same_supplier AND lane_ranks->'visual_knn'->>0 IS NOT NULL
  UNION ALL
  SELECT pid_b, visual_cos FROM candidate_pairs
  WHERE NOT same_supplier AND lane_ranks->'visual_knn'->>1 IS NOT NULL),
l AS (SELECT pid, count(*) n, min(v) piso FROM x GROUP BY pid)
SELECT count(*) AS con_visual_en_universo,
  count(l.pid) AS con_lista_visual,
  count(*) FILTER (WHERE l.n >= 50) AS lista_llena_50,
  count(*) FILTER (WHERE l.n >= 50 AND l.piso >= 0.85) AS llena_piso_085,
  count(*) FILTER (WHERE l.n >= 50 AND l.piso >= 0.90) AS llena_piso_090,
  count(*) FILTER (WHERE l.n >= 50 AND l.piso >= 0.93) AS llena_piso_093
FROM (SELECT product_id FROM cluster_membership_v2 WHERE build_version = 'cv2.5' AND level = 'PRODUCT') u JOIN product_embeddings e USING (product_id) LEFT JOIN l ON l.pid = u.product_id
```

| lista visual de otros proveedores (top-50, coseno ≥ 0.78) | listados | % de los que tienen visual |
|---|---:|---:|
| listados del universo con visual | 100,233 | 100 % |
| con al menos un vecino visual de otro proveedor | 79,450 | 79.3 % |
| lista llena (50 vecinos): hay más parecidos que no entran | 37,044 | 37.0 % |
| … y el 50.º vecino ≥ 0.85 | 13,884 | 13.9 % |
| … y el 50.º vecino ≥ 0.90 | 4,429 | 4.4 % |
| … y el 50.º vecino ≥ 0.93 | 1,309 | 1.3 % |

Un listado con la lista llena y el piso ≥ 0.90 tiene más de 50 parecidos de otros proveedores por encima de 0.90: un duplicado real con coseno 0.88 (el 23–32 % de los pares de esa banda son el mismo producto, `vecinos-etiquetas.md` §1.2) solo entra si lo trae un carril de título o de pHash. Ese recorte es **irreversible** aguas abajo: ni las bandas, ni el juez, ni ganadores ven el par (solo `ρ`).

```sql
WITH x AS (
  SELECT pid_a pid, band FROM pair_decisions WHERE build_version = 'cv2.5' AND NOT same_supplier
  UNION ALL
  SELECT pid_b, band FROM pair_decisions WHERE build_version = 'cv2.5' AND NOT same_supplier),
a AS (SELECT pid, count(*) n, count(*) FILTER (WHERE band = 'ACCEPT') acc, count(*) FILTER (WHERE band = 'GRAY') gray
      FROM x GROUP BY pid)
SELECT count(*) AS universo, count(*) FILTER (WHERE a.pid IS NULL) AS sin_pares,
  count(*) FILTER (WHERE a.pid IS NOT NULL AND a.acc = 0 AND a.gray = 0) AS solo_reject,
  count(*) FILTER (WHERE a.gray > 0) AS con_gray, count(*) FILTER (WHERE a.acc > 0) AS con_accept,
  percentile_cont(0.5) WITHIN GROUP (ORDER BY COALESCE(a.n, 0)) AS mediana_pares
FROM (SELECT product_id FROM cluster_membership_v2 WHERE build_version = 'cv2.5' AND level = 'PRODUCT') u LEFT JOIN a ON a.pid = u.product_id
```

| pares entre proveedores del listado en `pair_decisions` de `cv2.5` | listados | % |
|---|---:|---:|
| sin ningún par entre proveedores | 693 | 0.6 % |
| solo pares REJECT (reglas o scorer) | 24,191 | 22.6 % |
| con algún par GRAY sin decidir | 80,466 | 75.2 % |
| con algún par ACCEPT | 44,075 | 41.2 % |
| mediana de pares por listado | 79.000 | — |

## 4. Bandas, juez y scorer (resumen del build, `cluster-v2/summary-cv2.5.json`)

| banda (pares entre proveedores) | tras las reglas | final (juez caché + scorer `ps2`) |
|---|---:|---:|
| ACCEPT | 159,397 | 166,353 |
| GRAY | 1,251,460 | 842,129 |
| REJECT | 3,165,526 | 3,567,901 |

| motivo final | pares |
|---|---:|
| LOW_SIGNAL | 2,234,845 |
| GRAY_VISUAL | 777,714 |
| PRICE_GAP | 632,851 |
| SCORER_REJECT | 402,341 |
| NO_VISUAL_LOW_TITLE | 297,344 |
| SAME_SUPPLIER | 286,150 |
| VISUAL_TITLE | 101,069 |
| GRAY_NO_VISUAL | 48,261 |
| VISUAL_HIGH | 37,527 |
| SAME_SUPPLIER_MODEL_CODE | 35,920 |
| TITLE_EXACT | 11,431 |
| PHASH | 8,124 |
| SCORER_ACCEPT | 6,948 |
| GRAY_TEXT_IMAGE_PENDING | 4,461 |
| GRAY_MODEL_CODE | 4,109 |
| GRAY_TITLE_LOW_VISUAL | 3,857 |
| GRAY_GENERIC_TITLE | 3,701 |
| VISUAL_JACCARD | 604 |
| TEXT_ONLY | 547 |
| HUMAN_DIFFERENT | 486 |
| HUMAN_SAME | 95 |
| JUDGE_DIFFERENT | 34 |
| JUDGE_WEAK_DIFFERENT | 23 |
| JUDGE_SAME | 8 |
| JUDGE_UNSURE | 3 |

### 4.1 Aristas ACCEPT que el average-linkage no fusionó (tensión del grafo: posibles puentes o productos partidos)

```sql
WITH m AS (SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE build_version = 'cv2.5' AND level = 'PRODUCT')
SELECT d.reason, count(*) AS accept, count(*) FILTER (WHERE ma.cluster_id <> mb.cluster_id) AS sin_fusionar
FROM pair_decisions d JOIN m ma ON ma.product_id = d.pid_a JOIN m mb ON mb.product_id = d.pid_b
WHERE d.build_version = 'cv2.5' AND NOT d.same_supplier AND d.band = 'ACCEPT'
GROUP BY ROLLUP (d.reason) ORDER BY 2 DESC
```

| motivo | ACCEPT | sin fusionar | % |
|---|---:|---:|---:|
| **total** | 166,353 | 116,853 | 70.2 % |
| VISUAL_TITLE | 101,069 | 71,456 | 70.7 % |
| VISUAL_HIGH | 37,527 | 30,739 | 81.9 % |
| TITLE_EXACT | 11,431 | 2,356 | 20.6 % |
| PHASH | 8,124 | 5,381 | 66.2 % |
| SCORER_ACCEPT | 6,948 | 6,059 | 87.2 % |
| VISUAL_JACCARD | 604 | 498 | 82.5 % |
| TEXT_ONLY | 547 | 337 | 61.6 % |
| HUMAN_SAME | 95 | 23 | 24.2 % |
| JUDGE_SAME | 8 | 4 | 50.0 % |

- Mayor componente conexa del grafo de ACCEPT: **13,612** listados (70 componentes por encima de la alarma). Con componentes conexas (el v1) sería un solo «producto»; el average-linkage lo parte, pero cada arista ACCEPT que queda entre dos clústeres es un par que las reglas dieron por igual y el clúster no: o la regla se equivocó (puente) o el clúster partió un producto.

## 5. Clústeres PRODUCT y FAMILY

| medida | valor |
|---|---:|
| clústeres PRODUCT | 78,619 |
| … de un listado | 62,292 (79.2 %) |
| … con ≥ 2 proveedores (identidades) | 12,761 |
| tamaño (listados): 1 / 2 / 3 / 4–5 / 6–10 / 11–20 / 21–50 | 62,292 / 10,618 / 3,166 / 1,759 / 669 / 108 / 7 |
| identidades: 1 / 2 / 3–5 / 6–10 / 11–20 / > 20 | 65,858 / 8,488 / 3,646 / 529 / 94 / 4 |
| pureza (clústeres multi) | 0.777 |
| membresías por método | AUTO_ACCEPT 21,546, SINGLETON 62,292, TITLE_EXACT 11,205, SCORER 883, SAME_SUPPLIER 7,467, PHASH 3,426, HUMAN 138, JUDGE_TEXT 7 |
| clústeres con menos identidades que cuentas | 1,079 |
| familias / clústeres PRODUCT con familia / con concepto | 17,658 / 44,320 / 14,021 |

## 6. Ganadores (`winners_v2` de `cv2.5`)

```sql
SELECT w.is_candidate, COALESCE(w.is_deliverable, false) AS entregable, w.verification_status, count(*) n,
  count(*) FILTER (WHERE c.n_listings = 1) AS de_un_listado,
  count(*) FILTER (WHERE c.n_suppliers = 1) AS k1, count(*) FILTER (WHERE c.n_suppliers = 2) AS k2,
  count(*) FILTER (WHERE c.n_accounts > c.n_suppliers) AS mas_cuentas_que_identidades,
  sum((w.breakdown->'pending'->>'gray_pending')::int) AS pares_gray_pendientes,
  count(*) FILTER (WHERE (w.breakdown->'pending'->>'gray_pending')::int > 0) AS con_gray_pendiente,
  count(*) FILTER (WHERE (w.breakdown->'pending'->>'external_pairs')::int = 0) AS sin_pares_externos_no_rechazados,
  count(*) FILTER (WHERE (w.breakdown->'pending'->>'gray_judged')::int > 0) AS con_par_juzgado,
  count(*) FILTER (WHERE (w.breakdown->'pending'->>'gray_scored')::int > 0) AS con_par_del_scorer,
  round(sum((w.breakdown->>'e_s')::numeric - c.n_suppliers), 1) AS proveedores_extra_esperados,
  round(avg(w.p_low_saturation)::numeric, 3) AS p_low_media
FROM winners_v2 w JOIN clusters_v2 c USING (cluster_id)
WHERE w.build_version = 'cv2.5'
GROUP BY ROLLUP (w.is_candidate, COALESCE(w.is_deliverable, false), w.verification_status)
ORDER BY 1, 2, 3
```

| candidato | entregable | estado | clústeres | de 1 listado | k=1 | k=2 | cuentas > identidades | pares GRAY pendientes | con GRAY pendiente | sin pares externos no rechazados | con par juzgado | con par decidido por el scorer | proveedores extra esperados (Σ E[S] − k) | P(S≤2) media |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| no | no | PENDING | 27,040 | 14,581 | 15,467 | 7,311 | 659 | 1,467,136 | 27,040 | 0 | 313 | 25,215 | 236,344 | 0.274 |
| no | no | REJECTED | 17 | 9 | 10 | 7 | 1 | 605 | 17 | 0 | 13 | 11 | 196.600 | 0.054 |
| no | no | UNVERIFIED | 14 | 11 | 11 | 3 | 0 | 0 | 0 | 10 | 0 | 4 | 3.300 | 0.892 |
| no | no | VERIFIED | 250 | 213 | 228 | 11 | 5 | 0 | 0 | 109 | 0 | 65 | 133.700 | 0.772 |
| no | no | (todos) | 27,321 | 14,814 | 15,716 | 7,332 | 665 | 1,467,741 | 27,057 | 119 | 326 | 25,295 | 236,678 | 0.278 |
| no | — | (todos) | 27,321 | 14,814 | 15,716 | 7,332 | 665 | 1,467,741 | 27,057 | 119 | 326 | 25,295 | 236,678 | 0.278 |
| sí | no | PENDING | 13,707 | 12,685 | 13,410 | 297 | 82 | 81,829 | 13,707 | 0 | 98 | 8,550 | 2,693 | 0.957 |
| sí | no | UNVERIFIED | 1,244 | 1,156 | 1,244 | 0 | 0 | 0 | 0 | 1,053 | 2 | 188 | 231.700 | 0.960 |
| sí | no | VERIFIED | 11,556 | 10,697 | 11,380 | 176 | 39 | 0 | 0 | 9,819 | 11 | 1,703 | 137.300 | 0.998 |
| sí | no | (todos) | 26,507 | 24,538 | 26,034 | 473 | 121 | 81,829 | 13,707 | 10,872 | 111 | 10,441 | 3,062 | 0.975 |
| sí | sí | PENDING | 14,011 | 12,917 | 13,636 | 375 | 186 | 86,293 | 14,011 | 0 | 63 | 8,530 | 3,097 | 0.951 |
| sí | sí | UNVERIFIED | 671 | 669 | 671 | 0 | 0 | 0 | 0 | 563 | 1 | 107 | 124.700 | 0.960 |
| sí | sí | VERIFIED | 10,109 | 9,354 | 9,801 | 308 | 107 | 0 | 0 | 8,765 | 6 | 1,313 | 98.400 | 0.997 |
| sí | sí | (todos) | 24,791 | 22,940 | 24,108 | 683 | 293 | 86,293 | 14,011 | 9,328 | 70 | 9,950 | 3,320 | 0.970 |
| sí | — | (todos) | 51,298 | 47,478 | 50,142 | 1,156 | 414 | 168,122 | 27,718 | 20,200 | 181 | 20,391 | 6,382 | 0.973 |
| — | — | (todos) | 78,619 | 62,292 | 65,858 | 8,488 | 1,079 | 1,635,863 | 54,775 | 20,319 | 507 | 45,686 | 243,060 | 0.731 |

«sin pares externos no rechazados» = todos los pares hacia otros proveedores los rechazó una **regla** (`LOW_SIGNAL`, `PRICE_GAP`, `NO_VISUAL_LOW_TITLE`): ganadores no los carga (`scoring.py`, `band <> 'REJECT' OR band_initial = 'GRAY'`), así que el clúster queda VERIFIED sin que nadie mire un par.

### 6.1 Candidatos por identidades (`n_suppliers`, `sg-v1`) y cuentas (`n_accounts`)

```sql
SELECT c.n_suppliers AS identidades, c.n_accounts AS cuentas, count(*) AS candidatos,
  count(*) FILTER (WHERE w.is_deliverable) AS entregables
FROM winners_v2 w JOIN clusters_v2 c USING (cluster_id)
WHERE w.build_version = 'cv2.5' AND w.is_candidate GROUP BY 1, 2 ORDER BY 1, 2
```

| identidades | cuentas | candidatos | entregables |
|---|---:|---:|---:|
| 1 | 1 | 49,751 | 23,828 |
| 1 | 2 | 362 | 256 |
| 1 | 3 | 24 | 19 |
| 1 | 4 | 5 | 5 |
| 2 | 2 | 1,133 | 670 |
| 2 | 3 | 18 | 10 |
| 2 | 4 | 2 | 1 |
| 2 | 5 | 2 | 1 |
| 2 | 6 | 1 | 1 |

### 6.2 Todos los clústeres PRODUCT por identidades

| identidades | clústeres | listados |
|---|---:|---:|
| 1 | 65,858 | 70,732 |
| 2 | 8,488 | 17,954 |
| 3 | 2,310 | 7,130 |
| 4 | 907 | 3,713 |
| 5 | 429 | 2,203 |
| 6+ | 627 | 5,232 |

### 6.3 Base de la verificación de los candidatos (`verification_basis`, D-149)

| estado | base | candidatos |
|---|---:|---:|
| PENDING | judge | 38 |
| PENDING | mixed | 123 |
| PENDING | none | 10,600 |
| PENDING | scorer | 16,957 |
| UNVERIFIED | mixed | 3 |
| UNVERIFIED | none | 1,620 |
| UNVERIFIED | scorer | 292 |
| VERIFIED | judge | 11 |
| VERIFIED | mixed | 6 |
| VERIFIED | none | 18,638 |
| VERIFIED | scorer | 3,010 |

### 6.4 Pares GRAY sin decidir que tocan candidatos, por `p_same` (`ps2`)

```sql
WITH cand AS (SELECT cluster_id FROM winners_v2 WHERE build_version = 'cv2.5' AND is_candidate),
mem AS (SELECT m.product_id, m.cluster_id FROM cluster_membership_v2 m JOIN cand USING (cluster_id)
        WHERE m.level = 'PRODUCT' AND m.build_version = 'cv2.5'),
g AS (
  SELECT d.pid_a, d.pid_b, d.p_same FROM pair_decisions d JOIN mem ON mem.product_id = d.pid_a
  WHERE d.build_version = 'cv2.5' AND d.band = 'GRAY' AND NOT d.same_supplier
  UNION
  SELECT d.pid_a, d.pid_b, d.p_same FROM pair_decisions d JOIN mem ON mem.product_id = d.pid_b
  WHERE d.build_version = 'cv2.5' AND d.band = 'GRAY' AND NOT d.same_supplier)
SELECT CASE WHEN p_same < 0.02 THEN 'a [0.005, 0.02)' WHEN p_same < 0.05 THEN 'b [0.02, 0.05)'
            WHEN p_same < 0.2 THEN 'c [0.05, 0.2)' ELSE 'd [0.2, 0.5)' END AS p_same_ps2, count(*), round(sum(p_same)::numeric, 1)
FROM g GROUP BY ROLLUP (1) ORDER BY 1
```

| `p_same` | pares | Σ p_same |
|---|---:|---:|
| a [0.005, 0.02) | 104,605 | 973.500 |
| b [0.02, 0.05) | 26,179 | 820.500 |
| c [0.05, 0.2) | 7,999 | 666.500 |
| d [0.2, 0.5) | 1,913 | 477.600 |
| **total** | 140,696 | 2,938 |

H-243: en la muestra probabilística, los pares con `p_same` en [0.05, 0.2) son el mismo producto el 31 % de las veces y en [0.2, 0.5) el 80 %: la Σ p_same de la tabla subestima los duplicados pendientes.

_Tiempo de generación: 93 s._
