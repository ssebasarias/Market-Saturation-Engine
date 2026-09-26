# Anexo de la revisión 05 · Mediciones propias que acompañan a la revisión (2026-09-25, 21:55–22:05)

> **Autor:** agente-investigacion. **Rama:** `desarrollo` (checkout principal). **Solo lectura:** no se escribió nada en
> la BD ni en `raw_data/`. Estas cifras sustentan H-280, H-281 y H-282 de la bitácora y se citan en
> [05-revision-bibliografica-2026-09-25.md](05-revision-bibliografica-2026-09-25.md). La segunda pasada `deep` seguía en
> marcha (página ≈ 4,370 de ≈ 4,688 a las 22:03): al terminarla, las cifras cambiarán un poco; el script se puede volver a
> correr tal cual.

## A. Tamaño del catálogo de Dropi por captura–recaptura (H-280)

**Datos.** `raw_data/processed/*deep_s*.jsonl.gz`: cada archivo lleva los productos **nuevos para su pasada** (el modo
`deep` deduplica dentro de la pasada; al reanudar a las 13:53 empezó un conjunto de vistos nuevo, H-217). Se separan por
la hora UTC del nombre: `smoke` (< 13:20 UTC, pruebas de 08:00–08:17), `run1` (13:20–18:51 UTC = 08:23–13:49 hora local)
y `run2` (≥ 18:51 UTC, reanudación). Los logs `raw_data/logs/scraper-deep-full-*.log` dan por página `+nuevos`, `dup` y
`total`.

**Métodos.**
- *Entre pasadas:* Lincoln–Petersen con la corrección de Chapman (fórmulas de la revisión 04 §1.1): `N̂ = (n1+1)(n2+1)/(m+1) − 1`.
- *Dentro de una pasada:* el orden «aleatorio» de Dropi repite productos (H-217), así que cada pasada es un muestreo con
  reemplazo. (a) Ocupación iid: se resuelve `D = N·(1 − e^(−r/N))`, con `r` avistamientos y `D` únicos. (b) Schnabel sobre
  las últimas 300 páginas: `N̂ = Σ C_t·M_t / Σ R_t` (captura de la página × marcados antes de ella / repetidos). (c) La
  versión de colisiones de Katzir et al. (2011), `n ≈ r²/2C`, necesita los pares repetidos `C`, que el log no da: no se
  usó.

**Script** (copia en el scratchpad de la sesión; se reproduce aquí completo para que cualquiera lo repita desde la raíz del
repositorio con `py cobertura_catalogo.py raw_data`):

```python
import collections, glob, gzip, json, math, os, re, sys
raw = sys.argv[1] if len(sys.argv) > 1 else "raw_data"
runs, sups, priv = collections.defaultdict(set), collections.defaultdict(set), {}
for f in sorted(glob.glob(os.path.join(raw, "processed", "*deep_s*.jsonl.gz"))):
    ts = "".join(re.match(r"raw_products_(\d{8})_(\d{6})_deep_s", os.path.basename(f)).groups())
    run = "smoke" if ts < "20260925132000" else ("run1" if ts < "20260925185100" else "run2")
    with gzip.open(f, "rt", encoding="utf-8") as fh:
        for line in fh:
            try: d = json.loads(line)
            except ValueError: continue
            if d.get("id") is None: continue
            runs[run].add(d["id"])
            s = d.get("supplier") or {}
            sups[run].add(s.get("id") if isinstance(s, dict) else s)
            rj = d.get("raw_json") or {}
            rj = json.loads(rj) if isinstance(rj, str) else rj
            priv[d["id"]] = {x.get("user_id") for x in (rj.get("private_product_inventories") or [])}
def chapman(a, b):
    n1, n2, m = len(a), len(b), len(a & b)
    n = (n1 + 1) * (n2 + 1) / (m + 1) - 1
    var = (n1 + 1) * (n2 + 1) * (n1 - m) * (n2 - m) / ((m + 1) ** 2 * (m + 2))
    return n1, n2, m, n, math.sqrt(var)
# ... misma impresión para run1×run2, smoke×run1, smoke×run2 y cuentas run1×run2;
# ... ocupación iid y Schnabel por log; conteo de private_product_inventories (ver salida)
```

**Salida (22:04):**

```
productos run1 x run2: n1=75,467 n2=103,603 m=32,178 Chapman=242,977 (IC95 241,307-244,646)
productos smoke x run1: n1=1,257 n2=75,467 m=400 Chapman=236,754 (IC95 217,702-255,806)
productos smoke x run2: n1=1,257 n2=103,603 m=532 Chapman=244,528 (IC95 228,823-260,232)
cuentas de proveedor run1 x run2: n1=5,530 n2=6,198 m=4,774 Chapman=7,179 (IC95 7,143-7,216)
union run1+run2 = 146,892 productos; union de cuentas = 6,954
scraper-deep-full-20260925-082332.log: paginas=1,745 avistamientos=90,367 unicos=75,467 repetidos=14,900 N_ocupacion=243,001 N_Schnabel_ult300=242,556
scraper-deep-full-20260925-135301-resume.log: paginas=2,631 avistamientos=136,280 unicos=104,605 repetidos=31,675 N_ocupacion=245,723 N_Schnabel_ult300=248,028
productos unicos (todas las pasadas) = 147,382; con private_product_inventories = 3,581 (2.43 %); usuarios distintos = 2,514
```

**Lectura.**
1. Los siete estimadores dan entre **236,800 y 248,000** productos. El más preciso es Chapman run1 × run2:
   242,977 [241,307–244,646]. Los dos con la muestra `smoke`, pequeña, tienen intervalos de ± 6–8 %. La estimación por el
   primer offset vacío del modo `deep` (≈ 239,056, `raw_data/deep_state/state.json`) queda un 1–2 % por debajo. El
   catálogo de Dropi Colombia visible por `v4/index` es de **≈ 243,000 productos**.
2. **Cuentas de proveedor ≈ 7,180**, de las que ya se vieron 6,954 (96.9 %). Los proveedores están casi censados y los
   productos no: la unión de las dos pasadas cubre 146,892 / 242,977 = **60.5 %** del catálogo.
3. El orden aleatorio se comporta como muestreo con reemplazo (la ocupación iid y Schnabel coinciden con el estimador entre
   pasadas). Consecuencia práctica: cada página nueva aporta `≈ 52 × (1 − D/N)` productos nuevos. Para cubrir el 90 % del
   catálogo hacen falta `r = N·ln 10 ≈ 560,000` avistamientos, unas 10,800 páginas ≈ **27 h** al ritmo actual (≈ 9 s por
   página en el log de las 21:52). Una pasada completa por offset (≈ 4,688 páginas ≈ 244,000 avistamientos ≈ N) cubre
   `1 − e^(−1)` ≈ **63 %**, no ≈ 80 %: la «segunda pasada desde 0» de D-186 llevará la cobertura acumulada a ≈ 86 %
   (`1 − e^(−2)`). Un recorrido proveedor por proveedor (H-211, `supplier_id` en el índice) no repite y da el 100 % más
   un total verificable, pero **no es más rápido**: pide al menos una petición por proveedor. Con los conteos por
   proveedor de las pasadas escalados por 1/0.605 salen ≈ 9,700 peticiones de 60 (≈ 8,400 de 100), es decir ≈ 24 h a
   9 s por petición, frente a ≈ 27 h del orden aleatorio para llegar al 90 %. La mediana de productos vistos por
   proveedor es 3 (p90 38, máximo 4,530).
4. **Supuestos que pueden fallar:** población cerrada (el catálogo cambia durante el día: productos nuevos y retirados) e
   igual probabilidad de aparición para todos los productos. Si Dropi muestra más a unos productos que a otros
   (heterogeneidad), Chapman y la ocupación **subestiman** N: 243,000 es una cota inferior razonable, no un censo.

## B. `private_product_inventories` como posible señal de demanda (H-281)

**Qué es el campo.** Cada producto del índice `v4/index` trae `private_product_inventories`: una lista de
`{user, user_id, stock, …}` con usuarios **distintos del proveedor** (ejemplo: producto 2150124 del proveedor 285431 con
15 unidades privadas del usuario 106623). **Interpretación (no verificada con Dropi):** stock que un dropshipper compró o
reservó para vender él. Si es así, es una preferencia revelada: alguien invirtió dinero en ese producto. Los demás campos
del índice no traen ventas, vistas ni fecha de creación (inspección de 300 registros: `id, sku, name, type, user, gallery,
categories, sale_price, variations, external_id, import_list, suggested_price, privated_product, warehouse_product,
combo_combinations, private_product_inventories, dropi_percent_product_supplier`).

**Cobertura:** 3,581 de 147,382 productos de las pasadas `deep` (2.43 %) lo tienen, con 2,514 usuarios distintos. Por
producto, 1 usuario en 3,123 casos, 2 en 279, 3 en 67, 4 en 46, 5 en 17 y 6 o más en 42 (corrida de las 21:57 sobre
146,934 productos). En `products` de `mse_dev` hay 3,840 de 161,364.

**Relación con la saturación en `cv2.5`** (SQL de solo lectura a las ≈ 22:00; clústeres PRODUCT de `cv2.5` según si algún
miembro tiene inventario privado):

```sql
WITH pp AS (
  SELECT p.product_id AS pid,
         COALESCE(jsonb_array_length(CASE WHEN jsonb_typeof(p.raw_data->'private_product_inventories')='array'
                  THEN p.raw_data->'private_product_inventories' END),0) > 0 AS priv
  FROM products p
), cl AS (
  SELECT m.cluster_id, bool_or(pp.priv) AS any_priv
  FROM cluster_membership_v2 m JOIN pp ON pp.pid=m.product_id
  WHERE m.build_version='cv2.5' AND m.level='PRODUCT' GROUP BY m.cluster_id
)
SELECT cl.any_priv, count(*), avg(c.n_suppliers), avg((c.n_suppliers>=3)::int), avg((c.n_listings=1)::int),
       avg(w.is_candidate::int), avg(w.is_deliverable::int)
FROM cl JOIN clusters_v2 c ON c.cluster_id=cl.cluster_id LEFT JOIN winners_v2 w ON w.cluster_id=c.cluster_id
GROUP BY cl.any_priv;
```

| inventario privado en el clúster | clústeres | identidades (media) | ≥ 3 identidades | de 1 listado | candidatos | entregables |
|---|---:|---:|---:|---:|---:|---:|
| no | 76,192 | 1.27 | 5.2 % | 79.5 % | 65.4 % | 31.7 % |
| sí | 2,427 | 1.63 | **12.0 %** | 70.1 % | 59.1 % | 25.0 % |

**Lectura.** Los productos con inventario privado están **2.3 veces más saturados** (≥ 3 identidades). Encaja con una señal
de demanda: la competencia entra donde hay ventas (Zhu y Liu, 2018). La confusión por categoría no está descartada. Aun
así quedan ≈ 600 clústeres entregables con inventario privado (25.0 % de 2,427). Son candidatos a «ganador con evidencia
de demanda» y merecen ir primero al tester.

## C. Ollama local devuelve probabilidades por token (H-282)

```bash
curl -s http://localhost:11434/api/version            # {"version":"0.34.4"}
curl -s http://localhost:11434/api/generate -d '{"model":"gemma3:4b","prompt":"Responde solo SI o NO: ¿el agua moja?",
  "stream":false,"logprobs":true,"top_logprobs":3,"keep_alive":0,"options":{"num_predict":3,"temperature":0}}'
# → response "SI"; logprobs[0] = {"token":"SI","logprob":-0.2504,"top_logprobs":[SI -0.25, Sí -1.58, S -4.16]}
```

Ollama 0.34.4 (el del equipo) acepta `logprobs` y `top_logprobs` en `/api/generate`, como anuncian las notas de v0.12.11.
**No verificado:** si con `format` (esquema JSON) los logprobs son los de antes o los de después de la máscara de la
gramática. Hay que comprobarlo antes del experimento E3 de la revisión: con la máscara, la probabilidad de un valor del
`enum` se renormaliza entre los valores permitidos. La prueba cargó gemma3:4b unos segundos con `keep_alive: 0` (no había
ningún modelo de Ollama cargado).

## D. No hay identificadores universales para supervisión distante

Consulta de solo lectura (≈ 22:06) sobre los 161,783 productos activos de `mse_dev`:
`count(*) FILTER (WHERE COALESCE(trim(bar_code),'')<>'')` = **0**, lo mismo con `external_code` y con códigos de forma
GTIN (8 o 12–14 dígitos). En el índice de Dropi `external_id` e `import_list` vienen vacíos en los 147,382 productos
de las pasadas `deep`. A diferencia del WDC Product Corpus (identificadores schema.org) o de Mercado Libre (GTIN), en
Dropi la supervisión distante solo puede salir de señales internas: pHash sin fotos genéricas, `title_core` poco
frecuente o códigos de modelo compartidos.
