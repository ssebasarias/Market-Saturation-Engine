# Evidencia · Auditoría del pipeline (agente auditor, 2026-09-24)

> Reporte del agente de auditoría (Opus) sobre el código de `saturation_engine/`
> y el seed de 3k productos. Los números marcados **[SEED]** salen de
> `seed/mse_seed.sql.gz` y `datasets/decider_dataset.csv`. El resumen en español
> y las causas raíz priorizadas están en `docs/bitacora/hallazgos.md` (H-006 … H-015).

**Main finding:** most "winners" are not low-saturation products. They are products the Decider could not decide on. The Ollama arbiter never resolved them, so they were saved as one-listing clusters. The winner formula then marks every one-listing cluster as a candidate automatically. The clusters themselves are wrong for three more reasons: the Decider was trained on a degenerate dataset, the physical fields are placeholder values, and connected components chain unrelated products together.

**Seed snapshot [SEED]:** 3000 products / 868 suppliers; `taxonomy_concept` NULL for all; `product_categories`, `categories`, `image_embeddings`, `product_images`, `concept_weights`, `market_*`, eval tables empty. 683/3000 products clustered into 296 clusters; 169 one-listing clusters; cluster 109 has zero members but `total_competitors=2`; in 30 clusters `total_competitors` > real member count. Memberships: DECIDER_MATCH 392, NEEDS_AUDIT 160, REPRESENTATIVE 131. 218/296 clusters `is_candidate` (74%); 160 of them one-listing (153 NEEDS_AUDIT orphans). Decision logs: 2928 pairs, ALL NEEDS_AUDIT with p in 0.40–0.85 (arbiter never reached). Physical placeholders: weight=1.00 on 2636/2870; dims 0x0x0 on 1789, 1x1x1 on 548, 10x10x10 on 122; mixed units. Text embeddings: 2498/3007 inputs contain raw HTML. Bad clusters: #225 "Arctic Air" holds water dispensers, blenders, compressors, soap dispenser, pet fountain; #12 knife sharpeners + pet feeder + silicone lids + corner guards; #232 has 52 listings (joggers/shorts/sweatshirts every size+colour + "ENVIO PRIORITARIO" + a jean) from 4 suppliers (almost all 13296) → counted as 52 competitors; #255 13 different headphone models.

## 1. Ingestion contract, schema, loader, saturation filter
- Contract `ingestion/base.py:11-25` (`title,price,category…`) vs loader reads `name, sale_price, suggested_price, sku, type` (`loader.py:461-466`, validation L263). Sample generator follows base.py → loaded as-is every product becomes "Sin Nombre".
- `category` ignored; nothing writes `product_categories`. `is_active` never set False. Upsert `ON CONFLICT (product_id)` overwrites `supplier_id` (L680, 690-693); `unique_together(product_id, supplier)` is dead.
- Saturation filter skips only products already in a cluster with `total_competitors > 5` (`saturation_filter.py:56-59,81-84`, `db_intel.py:42-46,83-108`) → new products always pass, but false saturation becomes permanent (never refreshed). Threshold 5 is a constant.
- DB defaults diverge: `loader.py:161-166` password `secure_password_123` port 5433; `clusterizer.py:111` same; `settings.py:75-79` `change_me`/5432; compose `mse_secret`.
- Schema: `profit_margin` never populated; `product_type` is SIMPLE/VARIABLE (not a category); `concept_name` never written; `visual_centroid`/medoids never computed (`services/centroid_calculator.py:61` crashes on numpy truthiness); `competition_tier` only written by `meta_scholar.py:234-238` (needs Meta Ads token); `ClusterConfig.threshold_visual_rescue` 0.15 unused vs 0.92 hardcoded; no HNSW indexes.

## 2. Classifier
- Picks newest 50 unclassified (`classifier.py:60-71`); context `title | description` stripped, 200/300 chars (L93-99); source categories always empty (L101-112); 20 visual neighbours, no floor (L126-149).
- Neighbour consensus (`ai_classifier.py:42-103`): neighbours with sim > 0.88 and a concept; ≥80% agreement copies label; `CONSENSUS_MIN_VALID_NEIGHBORS=1` → one neighbour suffices; `UNKNOWN` counts as a valid concept.
- LLM: Ollama `/api/generate` llama3.2, `format=json`, temp 0, 30 s (L184-204); prompt L107-112 "e-commerce taxonomist… Levels INDUSTRY|CONCEPT|PRODUCT" → free text, no vocabulary, no language rule. Parsing first `{` to last `}` no schema check. On None nothing is saved → same 50 re-selected forever (docstring claims UNKNOWN is kept: false). Failed Ollama lookup cached for process life (`_ensure_base_url` L133-141).
- Exact string comparison of free-text concepts in `clusterizer.py:247`, `feature_builder.py:288-296` → true duplicates fragment. README pipeline never runs the classifier; Decider path ignores taxonomy (`clusterizer.py:418-420`).

## 3. Clusterizer
### Legacy path (`clusterizer.py:199-317`)
Targets: no membership + visual embedding + `taxonomy_concept IS NOT NULL` (incl. UNKNOWN), 50/cycle. Candidates: already-clustered, same concept string, top-5 by centroid cosine (L238-250). Score `0.6*visual + 0.4*SequenceMatcher(title)` (L262-265); HYBRID ≥0.68; VISUAL_Rescue visual ≥0.92; TEXT_Rescue text ≥0.95 & visual >0.6 (L271-281). Greedy single link; <0.85 → NEEDS_AUDIT but merged (L304-305). `add_to_cluster` +1 per listing (L188-191); `update_cluster_metrics` is `pass`. 0.68 far too loose for same-SKU; order-dependent drift; counts listings.
### Decider path (`clusterizer.py:487-583`)
50 targets with embedding, no membership, no active filter (L416-447). Blocking → 22 features → `predict_proba`; ≥0.85 MATCH, ≤0.30 NO_MATCH, else arbiter; arbiter unavailable → NO_MATCH/NEEDS_AUDIT (L586-620). Connected components on this batch MATCH pairs only (L556). Each component → NEW cluster, `total_competitors=len(member_ids)`, confidence hardcoded 0.90 (L682-722); members stolen from existing clusters without decrementing (L715-722) → 30 stale counters, 1 ghost cluster. Non-matched targets → one-listing clusters tagged NEEDS_AUDIT (L568-575, 724-739). `exclude_same_supplier` False (`blocking_engine.py:87-92`); `provider_same` constant 0 in training. Uncalibrated 0.85/0.30 on a model trained on 83 rows ("ESTERILIZADOR DE LUJO" vs "DISPENSADOR DE AGUA BOTELLON" p=0.81).
### BlockingEngine
7 lanes: visual KNN 30, text KNN 30, bar_code, external_code (both empty), physical weight ±15% `LIMIT 50` unordered (noise: weight=1.00 on 92%), same concept `LIMIT 100`, same industry `LIMIT 100`; cap `set(list(candidates)[:200])` drops candidates at random (L151-152); `dimension_tolerance` unused; no active filter; text vectors from `title | raw HTML[:500] | attributes` truncated at 128 tokens (`text_pass.py:77-92`).
### OllamaArbiter
Spanish text-only prompt: title[:200], concept, weight (no unit), suggested price (L39-55); "Variantes muy cercanas del mismo producto cuentan como match" (L42-43) → over-merge; confidence ignored (`clusterizer.py:612-614`); failed lookup cached forever (L80-88).
### ClusterBuilder
scipy `connected_components` / union-find, keep size ≥2 (L90-152); no cannot-link, no max size, no coherence check. `cluster_service.py:68` orders by `-created_at` but field is `timestamp` → FieldError.

## 4. Decider
22 features (`decider_predictor.py:38-61`). `_ratio_min_max` returns 1.0 when both 0, 0.0 when one 0 (`feature_builder.py:88-101`) → placeholders become strong signal; `dimensions_volume_ratio` is #2 feature (278 gain). `same_taxonomy_concept` fooled by UNKNOWN. Weak labels: `title_exact`, `sku_ean`, `weak_sim` never generated (`build_decider_dataset.py:99-102` hardcodes `text_embeddings={}`); `neg_easy` = SIMPLE vs VARIABLE, all anchored on first product; `neg_hard` visual 0.50-0.75. Shipped dataset [SEED]: 111 rows, 36 pos, 75 neg all with `product_id_a=232`; negatives max visual 0.728 → model learned "visual > 0.73 ⇒ match"; per-image and text features 0 in every row. Title leakage: `title_lexical_similarity` = 50.8% of gain; control model (no title/text) F1 0.918 > full 0.880 but full is served (`train_decider.py:151-170`); random row split (L240-242), 28 validation rows; activation on F1 macro (L367-368); no calibration. Hyperparams: 200 trees, lr 0.03, 8 leaves, depth 4, min_child 10, balanced. Eval tables empty: never evaluated vs ground truth.

## 5. Winner scoring
`saturation = 1 - min(total_competitors/5, 1)`; `margin` = mean clamp01((sugg-sale)/sugg); `winner = 0.70*sat + 0.30*min(margin/0.40,1)`; candidate ≥0.55 (`winner_scorer.py:200-222`). One listing + 0% margin = 0.56 ≥ 0.55 → every one-listing cluster is a candidate (7 clusters at exactly 0.560). No demand signal (`product_stock_log` unused). Margin saturates (1358/2931 ≥40%). Match confidence ignored. `competition_tier`/`concept_name` never computed. `market_opportunity = 0.6*winner + 0.4*clamp01(0.55*trend+0.30*ads-0.25*ext_sat)` → `0.6*winner` without external data. `GoldMineService` dead code; view `client_safe.py` filters `is_candidate or winner ≥0.55`, shows margin as markup (inconsistent).

## 6. Settings / Ollama
Ollama read from env in 3 places (`ollama_client.py:23-30` default `http://ollama:11434`; `ai_classifier.py:33-34`; `ollama_arbiter.py:69-72`). Workers open their own DB connections with different defaults.

## 7. Docs vs code (discrepancies)
Classifier "runs before clustering" → never runs; dedup by (product_id, supplier_id) → product_id only; "one cluster = one SKU" → cross-category chains; saturation = listings not suppliers; 0.55 "needs thin competition + margin" → one listing 0% margin passes; tier never computed; NaN on missing physical → placeholders treated as real; per-image features → empty; weak_sim never generated; activation metric F1 not p@r95; Decider "ships disabled" → README enables it; "honest evaluation" → never evaluated; GoldMineService dead; base.py contract wrong; blocking dims never used.

## 8. Top 10 root causes (priority)
1. Gray-zone pairs → one-listing clusters → auto-winners (`clusterizer.py:609-611,573-575`; `ollama_arbiter.py:80-88`).
2. Winner formula makes every one-listing cluster a candidate; no demand input (`winner_scorer.py:200-207,64`).
3. Decider training data degenerate (111 rows, negatives anchored on one product, weak_sim never built, image/text features 0).
4. Title leakage + bad model selection + no calibration (`train_decider.py:151-170,240-242,367-368`).
5. Placeholder physical data treated as signal (`feature_builder.py:88-101,259-281`; `blocking_engine.py:255-282`).
6. Connected components chain without coherence; arbiter prompt encourages merging; confidence ignored.
7. Competitors = listings; same-supplier variants inflate counts (`clusterizer.py:701,188-191`; `blocking_engine.py:87-92`).
8. Saving clusters corrupts counts (`_persist_component` L682-722; `update_cluster_metrics` pass; `is_active` never False; loader filter makes it permanent).
9. Classifier: free-text concepts, 1-neighbour consensus, UNKNOWN propagation, text-only, exact-string bucketing, starvation on failure.
10. Blocking recall/noise; text embeddings from HTML truncated at 128 tokens.

Secondary: contract mismatch; `cluster_service.py:68` FieldError; `centroid_calculator.py:61` crash; inconsistent average_price basis; inconsistent margin definitions; divergent DB defaults.
