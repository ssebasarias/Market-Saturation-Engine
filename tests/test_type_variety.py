"""tipo-v2 (agente-catalogo-2): variety families, supplier variety lines, B2B supplies and the hero protection.

Pure functions of ``services/winners_v2/variety.py`` (no DB) plus ``apply`` / ``undo`` on a tiny build (DB).
"""

from __future__ import annotations

import pytest

from saturation_engine.services.winners_v2 import variety as v

# ── fixed hero cases (D-555, the owner's memory): never catalogue, never insumo ──
HERO_CASES = [
    (1941117, "Bolsa Agua Térmica Para Colicos Peluche", "Belleza"),
    (1891878, "Faja para Piernas hinchadas Vitality", "Salud"),
    (2023726, "DermaMag Magnesium Spray", "Salud"),
    (1944096, "Filtro Eléctrico Silencioso para Acuario", "Mascotas"),
    (1829898, "CHALECO MOLDEADOR DE BRAZOS 3 EN 1", "Ropa Deportiva"),
    (494596, "Eliminador Olor baño Peti Poop-Unidad ⚡", "Otro"),
]


@pytest.mark.parametrize("pid,title,cat", HERO_CASES)
def test_fixed_hero_cases_are_never_variety_or_insumo(pid, title, cat):
    assert v.family_of(title, cat) is None
    assert v.insumo_of(title, cat) is None
    dec = v.decide_cluster([], title=title, category=cat, families=[], insumos=[], line_of=[], lines=[],
                           v1_kind="hero", v1_group_titles=None)
    assert v.final_kind(dec, "hero") == "hero"


def test_dermamag_returns_to_hero_from_a_tipo_v1_catalogue_group():
    # tipo-v1 put DermaMag in the magnesium-capsules group («de catálogo»): its form (spray) is rare there
    group = ["magnesium complex 8 en 1 toplux", "magnesio 5 en 1 natural health", "citrato de magnesio x 60 caps"] * 5
    dec = v.decide_cluster([], title="dermamag magnesium spray", category="Salud", families=[], insumos=[],
                           line_of=[], lines=[], v1_kind="catalog", v1_group_titles=group)
    assert dec.kind == "hero" and dec.rule == "hero_form" and dec.detail["forms"] == ["spray"]
    # not in a group where sprays are common, and not outside the consumable categories
    assert v.decide_cluster([], title="dermamag magnesium spray", category="Salud", families=[], insumos=[],
                            line_of=[], lines=[], v1_kind="catalog",
                            v1_group_titles=["magnesio spray"] * 15).kind is None
    assert v.decide_cluster([], title="limpiador de interiores en spray", category="Vehículos", families=[],
                            insumos=[], line_of=[], lines=[], v1_kind="catalog", v1_group_titles=group).kind is None


def test_use_words_return_a_catalogue_row_to_hero_but_not_garment_cuts():
    for title in ("almohada cervical ergonomica", "parche para cuello alivia dolor", "masajeador de rodilla",
                  "gomitas adios varices", "corrector de postura inteligente"):
        assert v.use_hooks(title), title
        dec = v.decide_cluster([], title=title, category="Salud", families=[], insumos=[], line_of=[], lines=[],
                               v1_kind="catalog", v1_group_titles=None)
        assert dec.kind == "hero" and dec.rule == "hero_use", title
    for title in ("buzo cuello alto real madrid", "body espalda abierta manga corta", "collar para perro",
                  "sandalia de niña muñeca rosada", "squishy antiestres forma de queso"):
        assert not v.use_hooks(title), title


@pytest.mark.parametrize("title,family", [
    ("Carcasa Xiaomi Redmi Note 9s/Pro/Pro Max", "fundas"),
    ("HUAWEI Y9 PRIME FUNDA ESTUCHE FORRO KR G", "fundas"),
    ("XIOAMI MI 11 LITE FUNDA ESTUCHE FORRO KG", "fundas"),
    ("moto g60 funda estuche forro kr g", "fundas"),
    ("Case con correa Diseño FLORES-CARITAS", "fundas"),
    ("Papel Estilo Vitra Arboles WF-16429", "vinilos"),
    ("Decorativo V Diseño Pingüinos", "vinilos"),
    ("Llavero Tractor Massey Ferguson 7499", "llaveros"),
    ("Individuales Diseño Nature", "individuales"),
    ("CUADRO NAVIDEÑO 01", "cuadros"),
    ("libro habitos atomicos james clear", "libros"),
    ("camiseta estampada fotografia 15", "estampados"),
    ("buso america de cali retro", "estampados"),
    ("agenda anime kuromi diario multicolor", "cuadernos"),
    ("perfume inspirado en bulgary omnia coral", "fragancias"),
    ("tendido unifaz cama doble 1.40x1.90", "ropa_cama"),
    ("peluche zoro one piece 40 cm", "peluches"),
    ("topo elefante plata 925", "bisuteria"),
])
def test_variety_families(title, family):
    assert v.family_of(title) == family


@pytest.mark.parametrize("title,cat", [
    ("airpods pro 2 con estuche diseño", None),  # earbuds with a case
    ("silicona protector uv3 carro moto 300ml", None),  # «moto» is a motorcycle here
    ("honor glory estuche + acquadigio + perfumero", None),  # a perfume set
    ("llavero rastreador gps bluetooth", None), ("llavero cargador", None),  # gadgets
    ("libro de sombras iman of noble", None),  # an eyeshadow palette
    ("libro caja fuerte dif medidas", None),  # a book safe
    ("paquete lienzos x100 para cera depilar", None),  # depilation strips
    ("ds labs splash density hair 60ml", None),  # a hair product
    ("peluche choco bear con palmaditas automáticas", None),  # a soothing plush
    ("peluche capibara camina salta sonido", None),
    ("brazalete running premium porta celular", None), ("anillo retarda con estimulación anal", None),
    ("CAMISETA CONTROL ABDOMEN", None), ("cuaderno mágico de caligrafía reutilizable", None),
    ("el poder de dejar ir", "Libros"),
])
def test_not_a_variety_family(title, cat):
    if cat == "Libros":  # a book without the word «libro» is a book in the Libros category
        assert v.family_of(title, cat) == "libros"
        assert v.family_of(title) is None
    else:
        assert v.family_of(title, cat) is None, title


@pytest.mark.parametrize("title,klass", [
    ("TAPA TANQUE FUMIGADORA TU26", "repuestos"),
    ('Valvula Solenoide Abierta 12v 1/2" H134', "repuestos"),
    ("inducido para rotomartillo bosch gbh 2-2", "repuestos"),
    ("kit yoyo para guadaña + 6 mts de nylon", "repuestos"),
    ("balinera pti 6203 pti dtj", "repuestos"),
    ("tapa oster all drive nueva con visor", "repuestos"),
    ("MULTIQUAT 200 SL HERBICIDA FATECO", "agro"),
    ("evil 1.8 ec insecticida avgust", "agro"),
    ("oxitetraciclina 50mg colvet", "agro"),
    ("MIMBRE PLASTICO X 50 METROS Y 500GRAMOS", "granel"),
    ("bolsa de seguridad 30x40cm blancas lisas", "granel"),
    ("masilla poliester 1/4 + catalizador", "granel"),
    ("valvula solenoide cerrada 110v 1/2", "electrico"),
    ("tarjeta adaptadora jeyi m 2 pcie x4", "electrico"),
    ("bateria sellada de 7 amp 12v para alarma", "electrico"),
    ("guarda cadena nkd", "vehiculo"),
    ("bomba trasera plana dr 160", "vehiculo"),
    ("filtro aceite honda twister 300", "vehiculo"),
])
def test_insumo_classes(title, klass):
    got = v.insumo_of(title)
    assert got is not None and got[0] == klass, (title, got)


@pytest.mark.parametrize("title", [
    "quita callos + 10 repuestos rosado",  # refills of a consumer gadget
    "max killer insecticida",  # a home insecticide
    "calostro bovino",  # a supplement
    "maleta set veterinaria 2 en 1",  # a toy
    "promo almohada relleno siliconado 68x48",  # a pillow
    "masilla reparadora",  # a consumer wall filler
    "cuña bomba aire para abrir puerta carro", "sonda pasacables pesca de cables",  # tools
    "probador de sensores de inductancia xa5",  # a tool
    "BOXER DE CONTROL ABDOMINAL",  # underwear, not a Bajaj Boxer
    "direccionales led sekim moto zxd95",  # an accessory, no model
    "Filtro Eléctrico Silencioso para Acuario",
])
def test_not_insumo(title):
    assert v.insumo_of(title) is None, title


def test_slot_template_masks_models_designs_and_measures():
    tpl, fill = v.slot_template("Estuche 360 Para Oppo Reno 6 Lite")
    assert tpl == ("estuche", "#", "para", "#")
    assert {k for k, _ in fill} == {"code", "device"}
    tpl, fill = v.slot_template("Individuales Diseño Silueta de Rosa")
    assert tpl == ("individuales", "diseno", "#")
    assert v.slot_template("referencia queen sandalia plana")[0] == ("referencia", "#", "sandalia", "plana")
    # measures keep their unit; inch fractions are measures
    assert v.slot_template("freidora de aire 5 litros")[0] == ("freidora", "de", "aire", "#", "litros")
    assert all(k == "measure" for k, _ in v.slot_template("llave bola pcp 1,1/2 lisa")[1])


def test_find_lines_needs_variety_fillers_and_two_content_words():
    ids = [7] * 6 + [8] * 6 + [9] * 5 + [10] * 5
    titles = [f"letra led {c} cálida decorativa" for c in "lnfbdk"]
    titles += [f"termo acero {c}" for c in ("rojo", "azul", "verde", "negro", "blanco", "gris")]  # colours only
    titles += [f"proyector {m}" for m in ("hy300", "a10", "t6", "yg300", "q2")]  # one noun + a model
    titles += [f"freidora de aire {n} litros" for n in (3, 4, 5, 6, 8)]  # capacities
    line_of, lines = v.find_lines(ids, titles, min_models=5, min_variety=3)
    assert len(lines) == 1 and lines[0].identity == 7 and lines[0].label == "letra led … calida decorativa"
    assert line_of[:6] == [0] * 6 and set(line_of[6:]) == {-1}
    # a shared code does not count as variety («guayos fs01 celeste / fucsia …» are colours of one model)
    _, lines = v.find_lines([1] * 5, [f"guayos sintetica fs01 {c}" for c in ("celeste", "fucsia", "naranja", "negro",
                                                                          "blanco")])
    assert lines == []
    # a hero hook blocks the row
    t = [f"chaleco moldeador ref {x}" for x in ("a1", "b2", "c3", "d4", "e5")]
    assert v.find_lines([1] * 5, t, blocked=[bool(v.has_hero_hook(x)) for x in t])[1] == []


def test_find_assortments_by_supplier_noun():
    titles = [f"topo {d} plata 925" for d in ("estrella", "luna", "corazon", "angel", "trebol", "gato", "sol", "flor")]
    titles += ["topo x"] * 3  # duplicates count once
    line_of, lines = v.find_assortments([5] * len(titles), titles, min_models=8)
    assert len(lines) == 1 and lines[0].template == ("topo", "#") and line_of[0] == 0
    assert v.find_assortments([5] * 7, titles[:7], min_models=8)[1] == []


def test_decide_cluster_majority_and_order():
    lines = [v.Line(identity=1, template=("decorativo", "#", "diseno", "#"), rows=[0, 1], fillers=["a", "b"],
                    variety=2)]
    fam = ["fundas", None, None]
    ins = [None, None, ("repuestos", "tapa + fumigadora")]
    # insumo first
    d = v.decide_cluster([2], title="tapa tanque fumigadora tu26", category="Herramientas", families=fam,
                         insumos=ins, line_of=[0, 0, -1], lines=lines, v1_kind="hero", v1_group_titles=None)
    assert d.kind == "insumo" and d.group_id == v.TYPE_V2["group_base_insumo"] + 1
    # family, with its readable group
    d = v.decide_cluster([0], title="carcasa xiaomi redmi note 9s", category="Tecnologia", families=fam,
                         insumos=ins, line_of=[0, 0, -1], lines=lines, v1_kind="hero", v1_group_titles=None)
    assert d.kind == "catalog" and d.group_label == "Fundas y carcasas de celular"
    # a line when half of the members are in it
    d = v.decide_cluster([1, 2], title="decorativo v diseño rex", category="Hogar", families=[None, None, None],
                         insumos=[None, None, None], line_of=[0, 0, -1], lines=lines, v1_kind="hero",
                         v1_group_titles=None, supplier_names={1: "DANIEL"})
    assert d.kind == "catalog" and d.rule == "line" and d.group_label.endswith("(DANIEL)")
    # otherwise tipo-v1
    d = v.decide_cluster([2], title="cuña bomba aire", category="Herramientas", families=[None] * 3,
                         insumos=[None] * 3, line_of=[-1] * 3, lines=lines, v1_kind="hero", v1_group_titles=None)
    assert d.kind is None and v.final_kind(d, "hero") == "hero"


# ── command on a tiny build (DB) ─────────────────────────────────────────────
V2_BUILD = "tipo-v2-test"


@pytest.fixture
def v2_build(db):
    from decimal import Decimal

    from saturation_engine.models import ClusterMembershipV2, ClusterV2, Product, WinnerV2
    from saturation_engine.models.warehouse import Supplier

    for s, name in ((1, "Productos Maw"), (2, "Agrostock"), (3, "Tienda"), (4, "Otra")):
        Supplier.objects.create(supplier_id=s, name=name)
    rows = [(301 + i, 1, f"Carcasa 360 Samsung A{10 + i}") for i in range(5)]  # a case line (and a family)
    rows += [(310 + i, 3, f"Letra led {c} cálida decorativa") for i, c in enumerate("bcdfg")]  # a supplier line
    rows += [(320, 2, "Tapa tanque fumigadora TU26"),  # insumo
             (321, 4, "Faja para piernas hinchadas Vitality"),  # hero with its use
             (322, 4, "Cuña bomba aire para abrir puerta carro")]  # hero
    clusters = {}
    for pid, sup, title in rows:
        p = Product.objects.create(product_id=pid, supplier_id=sup, title=title, title_core=title.lower(),
                                   is_active=True, listing_kind="PRODUCT", hygiene_version="h1",
                                   sale_price=Decimal(20000), suggested_price=Decimal(50000), raw_data={})
        c = ClusterV2.objects.create(level=ClusterV2.LEVEL_PRODUCT, canonical_title=title.lower(),
                                     representative_product=p, n_listings=1, n_suppliers=1, build_version=V2_BUILD)
        ClusterMembershipV2.objects.create(product=p, cluster=c, level=ClusterV2.LEVEL_PRODUCT,
                                           join_method="SINGLETON", build_version=V2_BUILD)
        clusters[pid] = c
        # tipo-v1 already written: every row «héroe» in its own group (a one-supplier line is not a v1 catalogue)
        WinnerV2.objects.create(cluster=c, n_suppliers=1, build_version=V2_BUILD, sat_view_m=1, gate_passed=True,
                                explorer_version="sat-v1", type_version="tipo-v1", type_kind="hero",
                                type_group=pid, type_suppliers=1, type_level="low",
                                type_breakdown={"noun": title.split()[0].lower(), "group": {"id": pid, "kind": "hero",
                                                                                           "label": title.lower()}})
    return clusters


def _kinds():
    from saturation_engine.models import WinnerV2

    return {w.cluster.representative_product_id: (w.type_kind, w.type_group, w.type_version)
            for w in WinnerV2.objects.filter(build_version=V2_BUILD).select_related("cluster")}


def test_command_tipo_v2_is_idempotent_and_reversible(v2_build):
    from django.core.management import call_command

    from saturation_engine.models import WinnerV2

    before = _kinds()
    call_command("score_type_competition", "--build", V2_BUILD, "--type-version", "tipo-v2", "--dry-run",
                 "--identity-version", "none")
    assert _kinds() == before  # dry run writes nothing
    call_command("score_type_competition", "--build", V2_BUILD, "--type-version", "tipo-v2",
                 "--identity-version", "none")
    k = _kinds()
    fam = v.TYPE_V2["group_base_family"] + v.FAMILIES["fundas"].index
    assert all(k[301 + i] == ("catalog", fam, "tipo-v2") for i in range(5))
    assert k[310][0] == "catalog" and k[310][1] >= v.TYPE_V2["group_base_line"]
    assert k[320] == ("insumo", v.TYPE_V2["group_base_insumo"] + 1, "tipo-v2")
    assert k[321][0] == "hero" and k[322][0] == "hero" and k[321][1] == 321  # heroes keep their tipo-v1 group
    w = WinnerV2.objects.get(cluster=v2_build[310])
    assert w.type_breakdown["group"]["label"].startswith("Línea de variedad: letra led") and \
        w.type_breakdown["group"]["label"].endswith("(Tienda)")
    assert w.type_breakdown["v1"]["kind"] == "hero" and w.type_breakdown["v2"]["rule"] == "line"
    assert WinnerV2.objects.get(cluster=v2_build[301]).type_breakdown["group"]["label"] == \
        "Fundas y carcasas de celular"
    assert w.type_suppliers == 1 and w.type_level == "low"  # the tipo-v1 counts do not change
    # idempotent: a second run starts from the stored tipo-v1 values (the report says the same transitions), gives
    # the same columns and keeps the original tipo-v1 values
    run = v.measure(V2_BUILD, v.TYPE_V2, identity_version=None)
    assert run.v1[v2_build[310].pk][0] == "hero" and v.summarize(run)["transitions"]["hero → catalog"] == 10
    call_command("score_type_competition", "--build", V2_BUILD, "--type-version", "tipo-v2",
                 "--identity-version", "none")
    assert _kinds() == k
    assert WinnerV2.objects.get(cluster=v2_build[310]).type_breakdown["v1"]["kind"] == "hero"
    # undo restores tipo-v1
    call_command("score_type_competition", "--build", V2_BUILD, "--type-version", "tipo-v2", "--undo")
    assert _kinds() == before
    assert "v1" not in WinnerV2.objects.get(cluster=v2_build[310]).type_breakdown


@pytest.mark.parametrize("title,cat,family", [
    ("jarrón decorativo minimalista rosa", "Hogar", "decoracion"),
    ("centro de mesa decorativo circular", "Hogar", "decoracion"),
    ("fruta manzana decorativa de cerámica", "Hogar", "decoracion"),
    ("proyector navideño multi figuras", "Navidad", None),  # a gadget
    ("juego spot it navideño con lata", "Navidad", None),  # a game
    ("lampara decorativa de mesa", "Hogar", None), ("reloj de pared decorativo", "Hogar", None),
    ("organizador decorativo de maquillaje", "Hogar", None),
])
def test_decor_family(title, cat, family):
    assert v.family_of(title, cat) == family


def test_agro_supplier_items():
    ins = [("agro", "herbicida")] * 12 + [None] * 20
    assert v.agro_suppliers([1] * 32, ins) == {1}  # 12 of 32 = 37 %
    assert v.agro_suppliers([1] * 60, ins + [None] * 28) == set()  # 12 of 60 = 20 %
    for title in ("sobre maiz vitaminico x10 tabletas", "caja enrovet 50mg x10 tabletas", "beltur multivitaminico "
                  "complejo b", "matarriera mata hormigas", "colivet inyectable"):
        assert v.agro_supplier_item(title), title
    for title in ("motosierra 2t 72cc espada 30", "candado intemperie negro thor", "llave lvpl pared fija cromada"):
        assert v.agro_supplier_item(title) is None, title


# ── tipo-v2.1: insumo «oficio» (agente-insumos-2, H-670) ─────────────────────
@pytest.mark.parametrize("title,cat,why", [
    ("sonda pasacables pesca de cables", "Herramientas", "sonda"),
    ("aerosol limpiador electrónico removedor", "Herramientas", "aerosol"),
    ("pala redonda 4 sin cabo bellota", "Herramientas", "pala"),
    ("balde recolector de 18 litros herragro", "Herramientas", "balde"),
    ("x2 disco lija", "Herramientas", "disco"),
    ("cautin tipo lapiz de 60w naranja", "Herramientas", "cautin"),
    ("careta esmerilar policarbonato total", "Herramientas", "careta"),
    ("placa base de maquina de corte", "Herramientas", "placa"),
    ("tiralíneas plástico con gis 15 m 50 ft", "Herramientas", "tiralineas"),
    ("guadaña accesorios una batería cyber", "Herramientas", "guadana"),  # the battery word is the machine's
    ("flexometro 5m truper", "Ferretería y Cacharro", "flexometro"),
])
def test_oficio_is_ferreteria_and_trade_items(title, cat, why):
    r = v.oficio_of(title, cat)
    assert r is not None and r[0] == "oficio" and r[1].endswith(why)
    assert v.insumo_of(title, cat, oficio=True)[0] in ("oficio", "repuestos", "granel", "agro", "electrico", "vehiculo")
    assert v.insumo_of(title, cat) is None or v.insumo_of(title, cat)[0] != "oficio"  # off without the flag


@pytest.mark.parametrize("title,cat", [
    ("taladro inalambrico 18v dewalt", "Herramientas"), ("combo de taladro y pulidora dewalt", "Herramientas"),
    ("kit herramientas 46 piezas", "Herramientas"), ("nivel laser 16 lineas 360", "Herramientas"),
    ("reparador de bisagras", "Herramientas"), ("juego de destornilladores 24 en 1", "Herramientas"),
    ("cinta para goteras", "Herramientas"), ("cinta sellador flex", "Herramientas"),
    ("sellador impermeabilizante magico", "Herramientas"), ("kit pintura pared hogar", "Herramientas"),
    ("mini sellador al vacío portátil", "Herramientas"), ("lampara solar led", "Herramientas"),
    ("destapa cañerías sonda", "Herramientas"), ("linterna recargable", "Herramientas"),
    # the same nouns in another category are not hardware
    ("pala para pizza de acero", "Cocina"), ("disco de maquillaje", "Belleza"), ("cinta para el pelo", "Moda"),
    ("rodillo masajeador facial", "Belleza"), ("lima de uñas", "Belleza"), (None, "Herramientas"),
])
def test_oficio_protects_heroes_and_other_categories(title, cat):
    assert v.oficio_of(title, cat) is None
    assert v.insumo_of(title, cat, oficio=True) is None


def test_oficio_decide_cluster_and_versions():
    assert v.TYPE_V21["version"] == "tipo-v2.1" and v.TYPE_V21["oficio"] and not v.TYPE_V2["oficio"]
    assert v.TYPE_CONFIGS["tipo-v2.1"] is v.TYPE_V21 and v.INSUMO_CLASSES["oficio"][1] == 6
    ins = [("oficio", "x")] * 3
    kw = dict(title="pala redonda bellota", category="Herramientas", families=[None] * 3, insumos=ins,
              line_of=[-1] * 3, lines=[], v1_kind="hero", v1_group_titles=None)
    d = v.decide_cluster([0, 1, 2], cfg=v.TYPE_V21, **kw)
    assert d.kind == "insumo" and d.group_id == v.TYPE_V2["group_base_insumo"] + 6 and d.detail["class"] == "oficio"
    # the members' vote does not override a title that is a consumer gadget
    kw["title"] = "pala solar led para jardin"
    assert v.decide_cluster([0, 1, 2], cfg=v.TYPE_V21, **kw).kind is None
