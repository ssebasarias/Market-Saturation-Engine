"""Cola ``verif``: verificación de la cabeza de la lista de ganadores con el anotador Claude (D-282, D-320).

Para los ``top`` primeros **entregables** de un build (``winners_v2.is_deliverable`` por ``rank_v2``; un build sin
ranking-v2 usa los candidatos por ``rank``) y, por cada candidato, los pares que decidirían si de verdad lo venden
≤ 2 proveedores:

(a) ``verif:top`` — sus pares de ``pair_decisions`` (build ``build``) con un listado vendible de **otra identidad**
    (``supplier_groups``, la versión que contó el build; sin ella, cuentas) que no está en su clúster y que **ninguna
    etiqueta decidió**, en cualquier banda: GRAY, ACCEPT sin fusionar y REJECT (por regla —``PRICE_GAP``,
    ``LOW_SIGNAL``…— o por el scorer) solo si ``visual_cos`` o el coseno de título (el mayor de MiniLM y bge) llega a
    ``strong_cos`` (0.85). Orden: primero los que no son REJECT; dentro, ``p_same`` y fuerza, de mayor a menor.
(b) ``verif:text`` — hasta ``text_k`` (5) vecinos de **texto** de sus miembros: kNN exacto sobre
    ``product_title_embeddings`` (bge-m3 por defecto, ``text_model="minilm"`` para MiniLM) con coseno ≥ ``text_min``
    (0.80), de otra identidad, fuera del clúster, **sin par visual** con el miembro (coseno visual < ``strong_cos`` o
    desconocido: el de ``candidate_pairs`` o, si el par no está, el de los centroides SigLIP) y que no estén ya en (a).
    Es el mismo producto con otra foto, el 53 % de los duplicados que se pierden junto a los candidatos (H-314). Uno por
    identidad (el de mayor coseno) y, como el kNN no mira el corte del build, pueden ser listados cargados después.
(c) ``verif:nbr`` (D-475, H-495…H-499, agente-verif-3) — hasta ``nbr_visual`` vecinos por **foto** (kNN exacto sobre
    ``product_embeddings``, SigLIP) y ``nbr_title`` por **título bge** (``product_title_embeddings``) de cada miembro
    vendible, de otra identidad, del catálogo activo **vendible y con foto** (``url_image_s3``), fuera del clúster del
    build, **sin piso de coseno** (ni ``min_title``/``min_visual`` de (a)/(b): H-480 halla que la copia perdida suele
    ser uno de los 3 primeros vecinos por foto o por título del ganador aunque su coseno sea bajo, y el coseno visual
    no separa copias de distintos). Reutiliza la auditoría de recobrado (``docs/evidencia/auditoria-recobrado/scripts``,
    H-480…H-484): mismo par de consultas kNN, ahora contra la identidad del build y con las exclusiones de la cola.
    Una consulta kNN **por producto** y lote (sin índice vectorial: ≈ 1–3 s cada una, H-352); nada carga todos los
    embeddings en memoria. Desactivada por defecto (``nbr_visual=nbr_title=0``, D-475): se activa con
    ``--verif-nbr-visual``/``--verif-nbr-title`` (o el atajo ``--verif-nbr``) > 0.

Excluye los pares con etiqueta de ``label_sources`` (HUMAN y CLAUDE en el script; solo HUMAN en la API, D-192) y los de
``skip``; un par que toca a dos candidatos sale una vez (el de mejor rango); (c) además excluye los pares que (a)/(b)
**ya eligieron de verdad** para el mismo candidato (después de sus pisos y del tope por identidad, antes del recorte
de ``per_candidate``) — no lo que solo intentaron y descartaron: el vecino con la misma foto que (b) quita por
``strong_cos`` sigue disponible para (c), que es justo el caso que H-480 pide recobrar. Tope por candidato
``per_candidate`` (12; los vecinos de texto y de (c) tienen reservados sus huecos) y total ``total`` (1,600).

Coste (H-352): (a) usa los índices de ``pair_decisions`` (2.8 s para los 109 miembros del top-100 de ``cv2.5``); (b)
recorre ``product_title_embeddings`` una vez por bloque de candidatos, sin índice vectorial: con bge-m3 (vectores de
4,100 B que van a TOAST y se descomprimen en cada comparación) ≈ 7 min para esos 109 miembros sobre 135,489 títulos;
con MiniLM (1,544 B, en línea) 55 s. La API pide ``text_k = 0`` por defecto.

Cola más estrecha (H-412, H-475…H-479, D-455, propuesta): el lote ``b08`` (verificación del top-300 de ``cv2.7``,
646 pares) dio 0 SAME, 4 VARIANT, 622 DIFFERENT, 20 UNSURE (tasa de positivos 0.6 %); junto con ``b05`` (top-100,
292 pares: 1 SAME, 16 UNSURE, 275 DIFFERENT) son 938 pares etiquetados. Casi todo lo trivial (una estrella de un
listado ancla contra un artículo que solo comparte una palabra del título o la categoría) ya pasó el piso
``strong_cos`` (visual o título ≥ 0.85 para entrar en REJECT), así que un piso de similitud por sí solo apenas filtra
(H-476). El ahorro medido viene sobre todo de (a) sin deduplicar por identidad rival: un candidato con varios
miembros (serie numerada) puede traer varios pares contra el **mismo** proveedor rival, casi siempre con el mismo
veredicto. Tres opciones nuevas, todas **0/0.0 por defecto (sin cambio de comportamiento)**:

* ``max_per_identity`` — tope de pares de (a) por (candidato, identidad rival); conserva los primeros según el orden
  ya usado (no-REJECT primero, luego ``p_same`` y fuerza de mayor a menor), así que el par más fuerte de cada
  identidad sobrevive siempre. Con ``max_per_identity=2`` sobre ``b05``+``b08``: quita 118/897 DIFFERENT (13.2 %)
  **sin perder ningún SAME/VARIANT/UNSURE** medido (H-477); con 1 en vez de 2 se pierde 1 UNSURE de 36 porque un
  mismo proveedor rival tenía dos artículos distintos agrupados bajo la misma identidad (H-477, riesgo conocido).
* ``min_title`` — piso del título ((a): el mayor de MiniLM/bge; (b): el coseno del kNN ya usado para retener el
  vecino). Con 0.65: quita 28/897 DIFFERENT (3.1 %) sin tocar ningún positivo/UNSURE de ``b05``+``b08`` (el mínimo
  medido entre ellos es 0.6801) (H-476).
* ``min_visual`` — piso de ``visual_cos`` (o el de los centroides en (b)) cuando se conoce; un par sin visual nunca se
  descarta por esto. Con 0.28: quita ~4-12/897 adicionales sin riesgo medido (el mínimo entre los positivos/UNSURE es
  0.2898) (H-476).

Combinando ``max_per_identity=2`` + ``min_title=0.65`` + ``min_visual=0.28``: de 938 pares quedan 820 (-12.6 %); de
los 897 DIFFERENT quedan 779 (-13.2 %); los 5 SAME/VARIANT y los 36 UNSURE se conservan todos. Evidencia completa,
soporte y riesgo: ``docs/evidencia/2026-09-27-verif-queue-2.md``. No se implementa un filtro de «misma categoría»:
requerirlo habría descartado 7 de los 41 positivos/UNSURE medidos (2 VARIANT confirmados entre ellos, H-477) por muy
poca ganancia adicional (H-478).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from saturation_engine.models import ClusterV2
from saturation_engine.services import labels_common
from saturation_engine.services import supplier_identity as si

from .common import SIGNAL_COLUMNS, OptionalTables, fetch_dicts, pair_key, to_float

ORIGIN_TOP = "verif:top"
ORIGIN_TEXT = "verif:text"
ORIGIN_NBR = "verif:nbr"
RELATION_TOP = "verif_top"
RELATION_TEXT = "verif_text"
RELATION_NBR = "verif_nbr"
TEXT_MODELS = {"bge": "emb_bge", "minilm": "emb_minilm"}
TEXT_LANE = "verif_text_knn"
NBR_LANES = {"visual": "verif_nbr_visual", "title": "verif_nbr_title"}  # (c): de qué kNN vino cada vecino


@dataclass(frozen=True)
class VerifOptions:
    top: int = 100  # entregables de la cabeza (por rank_v2)
    per_candidate: int = 12  # pares por candidato, (a) + (b)
    total: int = 1600  # pares en total
    text_k: int = 5  # vecinos de texto por candidato (0 = sin kNN)
    text_min: float = 0.80  # coseno mínimo del kNN de títulos
    strong_cos: float = 0.85  # REJECT entra en (a) si visual o título llega aquí; (b) exige visual por debajo
    text_model: str = "bge"  # bge | minilm
    text_per_identity: int = 1  # vecinos de texto por identidad del otro lado
    identity: str = "build"  # versión de supplier_groups: build | auto | none | <versión>
    chunk: int = 100  # candidatos por pasada del kNN (una pasada = un recorrido de la tabla de títulos)
    # D-455 (agente-verif-2, H-475…H-479): cola más estrecha, sin cambiar el comportamiento por defecto (0 = sin
    # tope/piso). Medido en b05+b08 (938 pares etiquetados de cv2.7): H-475/H-476.
    max_per_identity: int = 0  # (a): tope de pares por (candidato, identidad rival), 0 = sin tope (como hoy); se
    # conserva el orden ya usado para el tope por candidato (no-REJECT primero, luego p_same y fuerza de mayor a
    # menor), así que el o los pares más fuertes de cada identidad sobreviven siempre.
    min_title: float = 0.0  # piso de título ((a): máx. de title_cos_minilm/bge; (b): coseno del kNN), 0.0 = sin piso
    min_visual: float = 0.0  # piso de visual_cos (solo si se conoce; nulo pasa siempre), 0.0 = sin piso
    # D-475 (agente-verif-3, H-495…H-499): sub-cola (c) verif:nbr, desactivada por defecto (0 = sin cambio de
    # comportamiento, como D-455). K vecinos por foto (SigLIP) y por título bge de otra identidad, sin piso de
    # coseno ni los pisos min_title/min_visual de arriba (H-480: la copia perdida suele estar entre los 3 primeros
    # vecinos con coseno bajo o alto por igual).
    nbr_visual: int = 0  # vecinos por foto por miembro vendible, 0 = sin verif:nbr por foto (recomendado 3)
    nbr_title: int = 0  # vecinos por título bge por miembro vendible, 0 = sin verif:nbr por título (recomendado 3)

    def validate(self) -> None:
        if not 1 <= self.top <= 5000:
            raise ValueError("top debe estar entre 1 y 5000")
        if not 1 <= self.per_candidate <= 100:
            raise ValueError("per_candidate debe estar entre 1 y 100")
        if not 1 <= self.total <= 20000:
            raise ValueError("total debe estar entre 1 y 20000")
        if not 0 <= self.text_k <= 50:
            raise ValueError("text_k debe estar entre 0 y 50")
        if not 0.0 < self.text_min <= 1.0 or not 0.0 < self.strong_cos <= 1.0:
            raise ValueError("text_min y strong_cos deben estar en (0, 1]")
        if self.text_model not in TEXT_MODELS:
            raise ValueError(f"text_model desconocido {self.text_model!r}; use {sorted(TEXT_MODELS)}")
        if self.text_per_identity < 1 or self.chunk < 1:
            raise ValueError("text_per_identity y chunk deben ser ≥ 1")
        if self.max_per_identity < 0:
            raise ValueError("max_per_identity debe ser >= 0 (0 = sin tope)")
        if not 0.0 <= self.min_title <= 1.0 or not 0.0 <= self.min_visual <= 1.0:
            raise ValueError("min_title y min_visual deben estar en [0, 1]")
        if not 0 <= self.nbr_visual <= 50 or not 0 <= self.nbr_title <= 50:
            raise ValueError("nbr_visual y nbr_title deben estar entre 0 (desactivado) y 50")


# ── lectura ───────────────────────────────────────────────────────────────────
def identity_version(build: str, requested: str = "build") -> str | None:
    """Versión de ``supplier_groups`` con la que se decide «otro proveedor»: la que contó el build (``build``, D-221);
    ``auto`` / ``none`` / una versión como en ``supplier_identity.resolve_version``. Sin filas de esa versión: cuentas."""
    req = (requested or "build").strip()
    if req.lower() == "build":
        v = (ClusterV2.objects.filter(build_version=build, level=ClusterV2.LEVEL_PRODUCT)
             .exclude(supplier_identity_version=None).values_list("supplier_identity_version", flat=True).first())
        return v if v and si.rows_count(v) else None
    return si.resolve_version(req)


def head_candidates(build: str, top: int) -> tuple[list[dict], str]:
    """``([{cluster_id, winner_rank, rank_v1, title}], orden)``: los entregables por ``rank_v2``; sin ranking-v2
    escrito, los candidatos por ``rank`` (orden ``rank``)."""
    rows = fetch_dicts(
        """SELECT w.cluster_id, w.rank_v2 AS winner_rank, w.rank AS rank_v1, c.canonical_title AS title
           FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
           WHERE w.build_version = %s AND w.is_deliverable AND w.rank_v2 IS NOT NULL
           ORDER BY w.rank_v2, w.cluster_id LIMIT %s""",
        [build, top],
    )
    if rows:
        return rows, "rank_v2"
    rows = fetch_dicts(
        """SELECT w.cluster_id, w.rank AS winner_rank, w.rank AS rank_v1, c.canonical_title AS title
           FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
           WHERE w.build_version = %s AND w.is_candidate AND w.rank IS NOT NULL
           ORDER BY w.rank, w.cluster_id LIMIT %s""",
        [build, top],
    )
    return rows, "rank"


def _sellable(alias: str) -> str:
    return f"{alias}.listing_kind = 'PRODUCT' AND {alias}.is_active AND {alias}.supplier_id IS NOT NULL"


def cluster_members(cluster_ids: Sequence[int], ident_version: str | None) -> list[dict]:
    """Miembros PRODUCT de los clústeres con su identidad y si son vendibles."""
    if not cluster_ids:
        return []
    return fetch_dicts(
        f"""SELECT m.cluster_id, m.product_id, p.supplier_id, COALESCE(g.group_id, p.supplier_id) AS ident,
                   ({_sellable('p')}) AS sellable
            FROM cluster_membership_v2 m
            JOIN products p ON p.product_id = m.product_id
            LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = %s
            WHERE m.cluster_id = ANY(%s) AND m.level = 'PRODUCT'
            ORDER BY m.cluster_id, m.product_id""",
        [ident_version, list(cluster_ids)],
        jit=False,
    )


def _title_cos_expr(ot: OptionalTables, alias: str = "cp") -> str:
    cols = ot.columns("candidate_pairs")
    parts = [f"COALESCE({alias}.{c}, 0)" for c in ("title_cos_minilm", "title_cos_bge") if c in cols]
    if not parts:
        return "0"
    return parts[0] if len(parts) == 1 else "GREATEST(" + ", ".join(parts) + ")"


def decision_pairs(ot: OptionalTables, build: str, member_pids: Sequence[int], ident_version: str | None,
                   strong_cos: float) -> list[dict]:
    """(a): pares de ``pair_decisions`` de los miembros con otro listado vendible que ninguna etiqueta decidió; los
    REJECT solo con visual o título ≥ ``strong_cos``. Sin ``pair_decisions`` del build: []."""
    if not member_pids or not ot.has("pair_decisions", "pid_a", "pid_b", "band", "build_version", "same_supplier"):
        return []
    pd_cols = ot.columns("pair_decisions")
    opt = {c: (f"d.{c}" if c in pd_cols else f"NULL AS {c}")
           for c in ("band_initial", "reason", "band_source", "p_same", "fused", "judge_priority")}
    side = (
        "SELECT me.pid AS me, d.pid_a, d.pid_b, d.{other} AS other, d.band, "
        + ", ".join(opt.values())
        + " FROM pair_decisions d WHERE d.{me} = me.pid AND d.build_version = %s AND NOT d.same_supplier "
          "AND d.band <> 'SAME_SUPPLIER'"
    )
    has_cp = ot.has("candidate_pairs", "pid_a", "pid_b")
    cp_cols = ot.columns("candidate_pairs") if has_cp else frozenset()
    visual = "cp.visual_cos" if "visual_cos" in cp_cols else "NULL::float"
    title = _title_cos_expr(ot) if has_cp else "0"
    join_cp = "LEFT JOIN candidate_pairs cp ON cp.pid_a = x.pid_a AND cp.pid_b = x.pid_b" if has_cp else ""
    tmin = "cp.title_cos_minilm" if "title_cos_minilm" in cp_cols else "NULL::float"
    tbge = "cp.title_cos_bge" if "title_cos_bge" in cp_cols else "NULL::float"
    label_decided = "COALESCE(x.band_source, '') NOT IN ('HUMAN', 'CLAUDE')" if "band_source" in pd_cols else "TRUE"
    reason_ok = "COALESCE(x.reason, '') NOT LIKE 'HUMAN%%'" if "reason" in pd_cols else "TRUE"
    sql = f"""
        SELECT x.me, x.pid_a, x.pid_b, x.other, x.band, x.band_initial, x.reason, x.band_source, x.p_same, x.fused,
               x.judge_priority, {visual} AS visual_cos, {tmin} AS title_cos_minilm, {tbge} AS title_cos_bge,
               po.supplier_id AS other_supplier, COALESCE(go.group_id, po.supplier_id) AS other_ident,
               mo.cluster_id AS other_cluster, TRUE AS other_in_build
        FROM unnest(%s::bigint[]) AS me(pid)
        CROSS JOIN LATERAL ({side.format(me='pid_a', other='pid_b')} UNION ALL
                            {side.format(me='pid_b', other='pid_a')}) x
        JOIN products po ON po.product_id = x.other
        LEFT JOIN supplier_groups go ON go.supplier_id = po.supplier_id AND go.version = %s
        {join_cp}
        LEFT JOIN cluster_membership_v2 mo
               ON mo.product_id = x.other AND mo.level = 'PRODUCT' AND mo.build_version = %s
        WHERE {_sellable('po')}
          AND {label_decided} AND {reason_ok}
          AND (x.band IN ('GRAY', 'ACCEPT')
               OR (x.band = 'REJECT' AND (COALESCE({visual}, 0) >= %s OR {title} >= %s)))
    """
    return fetch_dicts(sql, [list(member_pids), build, build, ident_version, build, strong_cos, strong_cos],
                       jit=False)


def text_neighbours(ot: OptionalTables, build: str, member_pids: Sequence[int], ident_version: str | None,
                    text_min: float, text_model: str = "bge") -> list[dict]:
    """(b): vecinos de título de los miembros con coseno ≥ ``text_min`` (kNN exacto, una pasada por la tabla), con el
    otro listado vendible, su identidad, su clúster del build, el coseno visual (``candidate_pairs`` o centroides) y la
    banda del par en ``pair_decisions`` si la tiene."""
    col = TEXT_MODELS[text_model]
    if not member_pids or not ot.has("product_title_embeddings", "product_id", col):
        return []
    has_cp = ot.has("candidate_pairs", "pid_a", "pid_b", "visual_cos")
    has_pe = ot.has("product_embeddings", "product_id", "embedding_visual")
    has_pd = ot.has("pair_decisions", "pid_a", "pid_b", "band", "build_version")
    pd_cols = ot.columns("pair_decisions") if has_pd else frozenset()
    join_cp = ("LEFT JOIN candidate_pairs cp ON cp.pid_a = LEAST(nb.me, nb.other) "
               "AND cp.pid_b = GREATEST(nb.me, nb.other)") if has_cp else ""
    join_pe = ("LEFT JOIN product_embeddings ea ON ea.product_id = nb.me "
               "LEFT JOIN product_embeddings eb ON eb.product_id = nb.other") if has_pe else ""
    join_pd = ("LEFT JOIN pair_decisions d ON d.pid_a = LEAST(nb.me, nb.other) "
               "AND d.pid_b = GREATEST(nb.me, nb.other) AND d.build_version = %s") if has_pd else ""
    cp_visual = "cp.visual_cos" if has_cp else "NULL::float"
    centroid = ("CASE WHEN ea.embedding_visual IS NOT NULL AND eb.embedding_visual IS NOT NULL "
                "THEN 1 - (ea.embedding_visual <=> eb.embedding_visual) END") if has_pe else "NULL::float"
    band = "d.band" if has_pd else "NULL::varchar"
    band_source = "d.band_source" if "band_source" in pd_cols else "NULL::varchar"
    reason = "d.reason" if "reason" in pd_cols else "NULL::varchar"
    sql = f"""
        WITH q AS MATERIALIZED (
            SELECT product_id AS me, {col} AS v FROM product_title_embeddings
            WHERE product_id = ANY(%s) AND {col} IS NOT NULL
        ), nb AS MATERIALIZED (
            SELECT q.me, t.product_id AS other, 1 - (t.{col} <=> q.v) AS cos
            FROM product_title_embeddings t CROSS JOIN q
            WHERE t.{col} IS NOT NULL AND t.product_id <> q.me AND (t.{col} <=> q.v) <= %s
        )
        SELECT nb.me, nb.other, nb.cos, LEAST(nb.me, nb.other) AS pid_a, GREATEST(nb.me, nb.other) AS pid_b,
               po.supplier_id AS other_supplier, COALESCE(go.group_id, po.supplier_id) AS other_ident,
               mo.cluster_id AS other_cluster, (mo.cluster_id IS NOT NULL) AS other_in_build,
               {cp_visual} AS cp_visual, {centroid} AS centroid_visual, ({cp_visual} IS NOT NULL) AS in_candidate_pairs,
               {band} AS band, {band_source} AS band_source, {reason} AS reason
        FROM nb
        JOIN products po ON po.product_id = nb.other
        LEFT JOIN supplier_groups go ON go.supplier_id = po.supplier_id AND go.version = %s
        LEFT JOIN cluster_membership_v2 mo
               ON mo.product_id = nb.other AND mo.level = 'PRODUCT' AND mo.build_version = %s
        {join_cp}
        {join_pe}
        {join_pd}
        WHERE {_sellable('po')}
    """
    params = [list(member_pids), 1.0 - float(text_min), ident_version, build]
    if has_pd:
        params.append(build)
    return fetch_dicts(sql, params, jit=False)


def _photo_expr(alias: str) -> str:
    return f"({alias}.url_image_s3 IS NOT NULL AND {alias}.url_image_s3 <> '')"


SQL_NBR_VISUAL = f"""
    WITH q AS (SELECT embedding_visual AS v FROM product_embeddings WHERE product_id = %s)
    SELECT e.product_id, 1 - (e.embedding_visual <=> q.v) AS cos
    FROM q, product_embeddings e
    JOIN products p ON p.product_id = e.product_id
    LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = %s
    LEFT JOIN cluster_membership_v2 cm ON cm.product_id = e.product_id AND cm.level = 'PRODUCT'
                                       AND cm.build_version = %s
    WHERE e.product_id <> %s AND {_sellable('p')} AND {_photo_expr('p')}
      AND COALESCE(g.group_id, p.supplier_id) <> ALL(%s)
      AND (cm.cluster_id IS NULL OR cm.cluster_id <> %s)
    ORDER BY e.embedding_visual <=> q.v, e.product_id
    LIMIT %s
"""

SQL_NBR_TITLE = f"""
    WITH q AS (SELECT emb_bge AS v FROM product_title_embeddings WHERE product_id = %s AND emb_bge IS NOT NULL)
    SELECT t.product_id, 1 - (t.emb_bge <=> q.v) AS cos
    FROM q, product_title_embeddings t
    JOIN products p ON p.product_id = t.product_id
    LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = %s
    LEFT JOIN cluster_membership_v2 cm ON cm.product_id = t.product_id AND cm.level = 'PRODUCT'
                                       AND cm.build_version = %s
    WHERE t.product_id <> %s AND t.emb_bge IS NOT NULL AND {_sellable('p')} AND {_photo_expr('p')}
      AND COALESCE(g.group_id, p.supplier_id) <> ALL(%s)
      AND (cm.cluster_id IS NULL OR cm.cluster_id <> %s)
    ORDER BY t.emb_bge <=> q.v, t.product_id
    LIMIT %s
"""


def nbr_neighbours(
    ot: OptionalTables, build: str, sellable_pids: Sequence[int], cluster_of: Mapping[int, int],
    idents_by_cluster: Mapping[int, Iterable[int]], ident_version: str | None, nbr_visual: int, nbr_title: int,
) -> list[dict]:
    """(c) ``verif:nbr`` (D-475, H-495…H-499): por cada miembro vendible, hasta ``nbr_visual`` vecinos por **foto**
    (``product_embeddings``, SigLIP) y ``nbr_title`` por **título bge** (``product_title_embeddings``) de otra
    identidad, del catálogo activo vendible y con foto, fuera del clúster del build — sin piso de coseno (reutiliza
    las consultas de la auditoría de recobrado, ``docs/evidencia/auditoria-recobrado/scripts/s2_busqueda.py``).

    Una consulta kNN por producto y por lente (visual/título); con ``nbr_visual=nbr_title=0`` no consulta nada.
    """
    if (nbr_visual <= 0 and nbr_title <= 0) or not sellable_pids:
        return []
    has_pe = ot.has("product_embeddings", "product_id", "embedding_visual")
    has_te = ot.has("product_title_embeddings", "product_id", "emb_bge")
    out: list[dict] = []
    for pid in sellable_pids:
        cid = cluster_of.get(pid)
        idents = list(idents_by_cluster.get(cid) or ())
        if cid is None or not idents:
            continue
        if nbr_visual > 0 and has_pe:
            rows = fetch_dicts(SQL_NBR_VISUAL, [pid, ident_version, build, pid, idents, cid, nbr_visual], jit=False)
            for r in rows:
                out.append({"me": pid, "other": int(r["product_id"]), "cos": to_float(r["cos"]), "lane": "visual",
                           "cluster_id": cid})
        if nbr_title > 0 and has_te:
            rows = fetch_dicts(SQL_NBR_TITLE, [pid, ident_version, build, pid, idents, cid, nbr_title], jit=False)
            for r in rows:
                out.append({"me": pid, "other": int(r["product_id"]), "cos": to_float(r["cos"]), "lane": "title",
                           "cluster_id": cid})
    return out


def labeled_keys(keys: Iterable[tuple[int, int]], sources: Sequence[str]) -> set[tuple[int, int]]:
    """Pares de ``keys`` (``pid_a < pid_b``) con alguna etiqueta de ``sources``."""
    keys = sorted(set(keys))
    if not keys or not sources:
        return set()
    rows = fetch_dicts(
        f"""SELECT DISTINCT l.pid_a, l.pid_b FROM pair_labels l
            JOIN unnest(%s::bigint[], %s::bigint[]) AS k(a, b) ON l.pid_a = k.a AND l.pid_b = k.b
            WHERE l.source IN ({labels_common.sql_source_list(sources)})""",
        [[a for a, _ in keys], [b for _, b in keys]],
    )
    return {(int(r["pid_a"]), int(r["pid_b"])) for r in rows}


# ── selección (pura) ──────────────────────────────────────────────────────────
def _num(x) -> float | None:
    return to_float(x)


def _strength(row: Mapping) -> float:
    vals = [_num(row.get(c)) for c in ("visual_cos", "title_cos_minilm", "title_cos_bge")]
    return max([v for v in vals if v is not None] or [0.0])


def _text_visual(row: Mapping) -> float | None:
    v = _num(row.get("cp_visual"))
    return v if v is not None else _num(row.get("centroid_visual"))


def _title_strength(row: Mapping, *, is_text: bool) -> float:
    """Título de la fila: (a) el mayor de MiniLM/bge; (b) el coseno del kNN (``cos``, ya del modelo elegido)."""
    if is_text:
        return _num(row.get("cos")) or 0.0
    vals = [_num(row.get(c)) for c in ("title_cos_minilm", "title_cos_bge")]
    return max([v for v in vals if v is not None] or [0.0])


def _passes_floor(row: Mapping, opts: "VerifOptions", *, is_text: bool) -> bool:
    """``min_title``/``min_visual`` (H-475…H-477, D-455): un piso desconocido (0.0) no filtra nada (comportamiento
    igual al de antes de D-455); un visual desconocido siempre pasa (no se penaliza lo que no se pudo medir)."""
    if opts.min_title > 0.0 and _title_strength(row, is_text=is_text) < opts.min_title:
        return False
    if opts.min_visual > 0.0:
        vis = _text_visual(row) if is_text else _num(row.get("visual_cos"))
        if vis is not None and vis < opts.min_visual:
            return False
    return True


def select_verif_pairs(
    candidates: Sequence[Mapping],
    top_rows: Sequence[Mapping],
    text_rows: Sequence[Mapping],
    opts: VerifOptions,
    *,
    nbr_rows: Sequence[Mapping] = (),
    exclude: Iterable[tuple[int, int]] = (),
    used: set | None = None,
    stats: dict | None = None,
) -> list[dict]:
    """Pares de la cola ``verif`` en orden de candidato. Puro (sin BD).

    ``candidates``: ``{cluster_id, winner_rank, title, idents, members}`` en orden; ``top_rows`` / ``text_rows`` /
    ``nbr_rows``: filas de :func:`decision_pairs` / :func:`text_neighbours` / :func:`nbr_neighbours` con
    ``cluster_id`` (el del miembro) añadido; ``exclude``: pares etiquetados o de otros lotes; ``used``: pares ya
    elegidos (se actualiza: un par sale una sola vez). (c) ``nbr_rows`` no pasa por ``eligible()`` (la propia consulta
    de :func:`nbr_neighbours` ya excluye el mismo clúster e identidad) ni por los pisos de ``min_title``/``min_visual``.
    """
    used = set() if used is None else used
    stats = stats if stats is not None else new_stats()
    exclude = set(exclude)
    top_by: dict[int, list[Mapping]] = defaultdict(list)
    for r in top_rows:
        top_by[int(r["cluster_id"])].append(r)
    text_by: dict[int, list[Mapping]] = defaultdict(list)
    for r in text_rows:
        text_by[int(r["cluster_id"])].append(r)
    nbr_by: dict[int, list[Mapping]] = defaultdict(list)
    for r in nbr_rows:
        nbr_by[int(r["cluster_id"])].append(r)

    out: list[dict] = []
    for c in candidates:
        cid = int(c["cluster_id"])
        idents = set(c.get("idents") or ())
        members = set(c.get("members") or ())
        stats["candidates"] += 1

        def eligible(row: Mapping) -> bool:
            other = int(row["other"])
            return (other not in members and row.get("other_cluster") != cid
                    and row.get("other_ident") is not None and int(row["other_ident"]) not in idents)

        a_rows: list[Mapping] = []
        seen_a: set[tuple[int, int]] = set()
        for r in top_by.get(cid, []):
            k = pair_key(int(r["pid_a"]), int(r["pid_b"]))
            if k in seen_a or not eligible(r):
                continue
            seen_a.add(k)
            if k in exclude:
                stats["excluded_labeled_or_exported"] += 1
                continue
            if k in used:
                stats["duplicates_other_candidate"] += 1
                continue
            a_rows.append(r)
        a_rows.sort(key=lambda r: (r.get("band") == "REJECT", -(_num(r.get("p_same")) or 0.0), -_strength(r),
                                   int(r["pid_a"]), int(r["pid_b"])))
        if opts.min_title > 0.0 or opts.min_visual > 0.0:
            kept = [r for r in a_rows if _passes_floor(r, opts, is_text=False)]
            stats["dropped_by_floor"] += len(a_rows) - len(kept)
            a_rows = kept
        if opts.max_per_identity > 0:
            per_ident: dict[int, int] = defaultdict(int)
            capped: list[Mapping] = []
            for r in a_rows:  # ya en orden (no-REJECT primero, p_same y fuerza de mayor a menor): sobreviven los mejores
                ident = int(r["other_ident"])
                if per_ident[ident] >= opts.max_per_identity:
                    stats["dropped_by_identity_cap"] += 1
                    continue
                per_ident[ident] += 1
                capped.append(r)
            a_rows = capped

        b_best: dict[int, list[Mapping]] = defaultdict(list)
        seen_b: set[tuple[int, int]] = set()
        for r in sorted(text_by.get(cid, []), key=lambda r: (-(_num(r.get("cos")) or 0.0), int(r["other"]))):
            k = pair_key(int(r["me"]), int(r["other"]))
            if k in seen_b or k in seen_a or not eligible(r):
                continue
            seen_b.add(k)
            vis = _text_visual(r)
            if vis is not None and vis >= opts.strong_cos:
                stats["text_with_visual_pair"] += 1
                continue
            if k in exclude or k in used:
                continue
            ident = int(r["other_ident"])
            if len(b_best[ident]) < opts.text_per_identity:
                b_best[ident].append(r)
        b_rows = sorted((r for rs in b_best.values() for r in rs),
                        key=lambda r: (-(_num(r.get("cos")) or 0.0), int(r["other"])))
        if opts.min_title > 0.0 or opts.min_visual > 0.0:
            kept_b = [r for r in b_rows if _passes_floor(r, opts, is_text=True)]
            stats["dropped_by_floor"] += len(b_rows) - len(kept_b)
            b_rows = kept_b

        # (c) verif:nbr: sin piso ni eligible() (la consulta ya excluye clúster/identidad); solo dedup con lo que
        # (a)/(b) terminan sacando de verdad — no con lo que solo «vieron» y descartaron (p. ej. el vecino con la
        # misma foto que verif:text quita por strong_cos, H-480: es justo el caso que (c) debe poder recobrar) — y
        # con lo ya etiquetado/elegido por otro candidato (D-475).
        a_keys = {pair_key(int(r["pid_a"]), int(r["pid_b"])) for r in a_rows}
        b_keys = {pair_key(int(r["me"]), int(r["other"])) for r in b_rows}
        n_rows: list[Mapping] = []
        seen_n: set[tuple[int, int]] = set()
        for r in sorted(nbr_by.get(cid, []), key=lambda r: (-(_num(r.get("cos")) or 0.0), int(r["other"]))):
            k = pair_key(int(r["me"]), int(r["other"]))
            if k in seen_n or k in a_keys or k in b_keys:
                continue
            seen_n.add(k)
            if k in exclude or k in used:
                continue
            n_rows.append(r)

        reserve_b = min(len(b_rows), opts.text_k)
        reserve_n = min(len(n_rows), opts.nbr_visual + opts.nbr_title)
        n_a = min(len(a_rows), max(0, opts.per_candidate - reserve_b - reserve_n))
        n_b = min(len(b_rows), opts.text_k, max(0, opts.per_candidate - n_a - reserve_n))
        n_n = min(len(n_rows), reserve_n, max(0, opts.per_candidate - n_a - n_b))
        if len(a_rows) > n_a or len(b_rows) > n_b or len(n_rows) > n_n:
            stats["candidates_capped"] += 1
        picked = ([(ORIGIN_TOP, r) for r in a_rows[:n_a]] + [(ORIGIN_TEXT, r) for r in b_rows[:n_b]]
                  + [(ORIGIN_NBR, r) for r in n_rows[:n_n]])
        room = opts.total - len(out)
        if room <= 0:
            stats["candidates_after_total_cap"] += 1
            stats["total_cap_hit"] = True
            continue
        if len(picked) > room:
            stats["total_cap_hit"] = True
            picked = picked[:room]
        if picked:
            stats["candidates_with_pairs"] += 1
        else:
            stats["candidates_without_pairs"] += 1
        stats["pairs_per_candidate"][len(picked)] += 1
        for origin, r in picked:
            if origin == ORIGIN_TOP:
                k = pair_key(int(r["pid_a"]), int(r["pid_b"]))
                stats["by_band"][str(r.get("band"))] += 1
                stats["by_reason"][str(r.get("reason"))] += 1
                out.append({
                    "pid_a": k[0], "pid_b": k[1], "origin": ORIGIN_TOP, "relation": RELATION_TOP,
                    "winner_cluster_id": cid, "winner_cluster_title": c.get("title"),
                    "winner_rank": c.get("winner_rank"), "winner_is_candidate": True, "band": r.get("band"),
                    "judge_priority": r.get("judge_priority"), "fused": _num(r.get("fused")),
                    "other_in_build": True,
                })
            elif origin == ORIGIN_TEXT:
                k = pair_key(int(r["me"]), int(r["other"]))
                stats["text_in_candidate_pairs"] += int(bool(r.get("in_candidate_pairs")))
                stats["text_other_outside_build"] += int(not r.get("other_in_build"))
                stats["text_band"][str(r.get("band"))] += 1
                sig = {col: None for col in SIGNAL_COLUMNS}
                sig["visual_cos"] = _text_visual(r)
                sig["title_cos_bge" if opts.text_model == "bge" else "title_cos_minilm"] = _num(r.get("cos"))
                sig["lanes"] = [TEXT_LANE]
                out.append({
                    "pid_a": k[0], "pid_b": k[1], "origin": ORIGIN_TEXT, "relation": RELATION_TEXT,
                    "winner_cluster_id": cid, "winner_cluster_title": c.get("title"),
                    "winner_rank": c.get("winner_rank"), "winner_is_candidate": True, "band": r.get("band"),
                    "judge_priority": None, "fused": None, "text_cos": _num(r.get("cos")),
                    "other_in_build": bool(r.get("other_in_build")), "signals_fallback": sig,
                })
            else:  # ORIGIN_NBR (c): sin decisión previa (band=None); coseno crudo del kNN por foto o por título
                k = pair_key(int(r["me"]), int(r["other"]))
                lane = r.get("lane")
                stats["nbr_by_lane"][str(lane)] += 1
                sig = {col: None for col in SIGNAL_COLUMNS}
                sig["visual_cos" if lane == "visual" else "title_cos_bge"] = _num(r.get("cos"))
                sig["lanes"] = [NBR_LANES.get(lane, "verif_nbr")]
                out.append({
                    "pid_a": k[0], "pid_b": k[1], "origin": ORIGIN_NBR, "relation": RELATION_NBR,
                    "winner_cluster_id": cid, "winner_cluster_title": c.get("title"),
                    "winner_rank": c.get("winner_rank"), "winner_is_candidate": True, "band": None,
                    "judge_priority": None, "fused": None, "nbr_lane": lane, "nbr_cos": _num(r.get("cos")),
                    "signals_fallback": sig,
                })
            stats["by_origin"][origin] += 1
            used.add(k)
    return out


def new_stats() -> dict:
    return {
        "candidates": 0, "candidates_with_pairs": 0, "candidates_without_pairs": 0, "candidates_capped": 0,
        "candidates_after_total_cap": 0, "total_cap_hit": False, "excluded_labeled_or_exported": 0,
        "duplicates_other_candidate": 0, "text_with_visual_pair": 0, "text_in_candidate_pairs": 0,
        "text_other_outside_build": 0, "by_origin": Counter(), "by_band": Counter(), "by_reason": Counter(),
        "text_band": Counter(), "pairs_per_candidate": Counter(),
        # D-455 (H-475…H-477): pares de (a)/(b) descartados por --verif-max-per-identity y
        # --verif-min-title/--verif-min-visual (0 con las opciones por defecto).
        "dropped_by_identity_cap": 0, "dropped_by_floor": 0,
        # D-475 (H-495…H-499): pares de (c) verif:nbr elegidos, por lente (visual/title); vacío si nbr está apagado.
        "nbr_by_lane": Counter(),
    }


def stats_json(stats: Mapping) -> dict:
    """Estadísticas con contadores como dicts ordenados (para JSON y el manifiesto)."""
    out = {}
    for k, v in stats.items():
        if isinstance(v, Counter):
            out[k] = {str(x): n for x, n in sorted(v.items(), key=lambda kv: (-kv[1], str(kv[0])))}
        else:
            out[k] = v
    ppc = stats.get("pairs_per_candidate") or {}
    out["pairs_per_candidate"] = {str(n): ppc[n] for n in sorted(ppc)}
    return out


# ── cola ──────────────────────────────────────────────────────────────────────
def verif_pairs(
    ot: OptionalTables,
    build: str | None,
    limit: int,
    skip: Iterable[tuple[int, int]],
    opts: VerifOptions | None = None,
    *,
    label_sources: Sequence[str] = (labels_common.SOURCE_HUMAN,),
    progress=None,
) -> tuple[list[dict], str, dict]:
    """``(pares, fuente, info)`` de la cola ``verif`` del build (ver el docstring del módulo).

    ``limit`` recorta el total (la API pide pocos; el script pasa ``opts.total``). Los candidatos se procesan en bloques
    de ``opts.chunk``: cada bloque es una consulta de (a) y una pasada del kNN de (b).
    """
    opts = opts or VerifOptions()
    opts.validate()
    say = progress or (lambda _m: None)
    info: dict = {"options": {k: getattr(opts, k) for k in VerifOptions.__dataclass_fields__}}
    if not build:
        return [], "none", {**info, "note": "sin build"}
    cands, order = head_candidates(build, opts.top)
    info.update({"order": order, "n_candidates_requested": opts.top, "n_candidates_found": len(cands)})
    if not cands:
        return [], "none", {**info, "note": "El build no tiene entregables ni candidatos con rango."}
    ident_version = identity_version(build, opts.identity)
    info["identity_version"] = ident_version
    has_pd = ot.has("pair_decisions", "pid_a", "pid_b", "band", "build_version") and bool(
        fetch_dicts("SELECT 1 AS x FROM pair_decisions WHERE build_version = %s LIMIT 1", [build]))
    source = "pair_decisions" if has_pd else "none"
    if not has_pd:
        info["note"] = "pair_decisions no tiene filas del build: solo vecinos de texto."
    total = min(int(limit), opts.total)
    skip_set = {pair_key(int(a), int(b)) for a, b in skip}
    stats = new_stats()
    used: set = set()
    out: list[dict] = []
    for i in range(0, len(cands), opts.chunk):
        if len(out) >= total:
            stats["candidates_after_total_cap"] += len(cands) - i
            stats["total_cap_hit"] = True
            break
        block = cands[i:i + opts.chunk]
        members = cluster_members([int(c["cluster_id"]) for c in block], ident_version)
        by_cluster: dict[int, dict] = {int(c["cluster_id"]): {**c, "idents": set(), "members": set()}
                                       for c in block}
        cluster_of: dict[int, int] = {}
        sellable_pids: list[int] = []
        for m in members:
            cc = by_cluster[int(m["cluster_id"])]
            cc["members"].add(int(m["product_id"]))
            if m["sellable"]:
                cc["idents"].add(int(m["ident"]))
                sellable_pids.append(int(m["product_id"]))
                cluster_of[int(m["product_id"])] = int(m["cluster_id"])
        top_rows = decision_pairs(ot, build, sellable_pids, ident_version, opts.strong_cos) if has_pd else []
        text_rows = (text_neighbours(ot, build, sellable_pids, ident_version, opts.text_min, opts.text_model)
                     if opts.text_k else [])
        for r in top_rows:
            r["cluster_id"] = cluster_of[int(r["me"])]
        for r in text_rows:
            r["cluster_id"] = cluster_of[int(r["me"])]
        nbr_rows = (nbr_neighbours(ot, build, sellable_pids, cluster_of,
                                   {cid: cc["idents"] for cid, cc in by_cluster.items()}, ident_version,
                                   opts.nbr_visual, opts.nbr_title)
                   if (opts.nbr_visual or opts.nbr_title) else [])
        keys = {pair_key(int(r["pid_a"]), int(r["pid_b"])) for r in top_rows}
        keys |= {pair_key(int(r["me"]), int(r["other"])) for r in text_rows}
        keys |= {pair_key(int(r["me"]), int(r["other"])) for r in nbr_rows}
        excluded = labeled_keys(keys, label_sources) | (keys & skip_set)
        say(f"verif: candidatos {i + 1}-{i + len(block)}: {len(top_rows)} pares de decisiones, "
            f"{len(text_rows)} vecinos de texto, {len(nbr_rows)} vecinos verif:nbr, {len(excluded)} etiquetados u "
            f"omitidos")
        out += select_verif_pairs([by_cluster[int(c["cluster_id"])] for c in block], top_rows, text_rows,
                                  VerifOptions(**{**info["options"], "total": total - len(out)}),
                                  nbr_rows=nbr_rows, exclude=excluded, used=used, stats=stats)
    info["stats"] = stats_json(stats)
    info["run_total"] = total
    return out[:total], source, info
