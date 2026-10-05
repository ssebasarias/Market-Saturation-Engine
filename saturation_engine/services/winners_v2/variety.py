"""Tipo de producto ``tipo-v2``: líneas de variedad de un mismo proveedor e insumos B2B (agente-catalogo-2, 30 sep;
``docs/winners-v2.md`` §15.6).

Why. The orchestrator probed in Dropi (30 Sep) the head of the default view of ``cv2.8`` (``scope=todos``,
deliverable, catalogue types excluded by ``tipo-v1``): in Tecnología the head was **phone cases model by model**
(Productos Maw has one per Xiaomi or Samsung model, HAROLD the same, SANGOD and Ecom+ «case diseño …»); in Hogar vinyl
«Papel Estilo Vitral» (17 designs of Worldsport.co), tractor keychains (one per brand), placemats, pictures; in Belleza
books and printed t-shirts. Every listing is «unique» because its **model or design** is unique, but they are catalogue
lines of one supplier: ``tipo-v1`` marks a type group «de catálogo» only with ≥ 6 supplier identities or ≥ 30 models
(D-507), so a one-supplier line of 17 vinyls stays «héroe». In Herramientas the head was **spare parts and B2B
supplies** (a sprayer tank lid TU26, a 12 V solenoid valve, 50 m of plastic wicker, herbicides): unique, but not a
product a dropshipper sells to a consumer.

What ``tipo-v2`` adds on top of the stored ``tipo-v1`` (the type competition counts do not change):

1. **Variety families by vocabulary** (:func:`family_of`): phone cases for a device model, vinyls and decorative paper,
   keychains, placemats, pictures and prints, books, printed t-shirts and hoodies, notebooks, printed mugs. Each
   family is a readable type group («Fundas y carcasas de celular»).
2. **Supplier variety lines** (:func:`find_lines`): ≥ ``line_min_models`` listings of one supplier identity whose
   titles share a template and differ only in a *variety slot* (:func:`slot_template`): a device model, a design
   after «diseño / estampado / ref …», a character or team, a letter, a model code or design number. Colours and
   measures (capacity, size, watts, pack) are slots too, but a line needs ≥ ``line_min_variety`` fillers that are
   not only colours or measures: five colours of one product are the same product (the clustering's job), five
   capacities of an air fryer are models of one hero type, not a catalogue.
3. **B2B supplies** (:func:`insumo_of`): spare parts of a machine (a part noun with the machine or a model code),
   agrochemicals and veterinary drugs (keywords or a formulation code «200 SL», «40 WP»), bulk materials and
   packaging («x 50 metros», papel burbuja, bolsas de seguridad), electrical components (solenoide, contactor …). New
   ``type_kind`` ``insumo``: out of the default view (``exclude_catalog=1``), listed with ``type_kind=insumo``.
4. **Hero protection** (D-555, H-575: «un producto único con uso propio no puede caer en catálogo por parecido»): a
   title with a use word (:data:`concept_search.USE_WORDS`: cólicos, piernas hinchadas, acuario …) or a hero hook
   (térmico, magnético, rastreador, mágico, sensorial …) never enters a family or line; and a ``tipo-v1`` catalogue
   row returns to «héroe» when it carries a use word, or a product form (spray, parche, gomitas …) that ≤
   ``form_share_max`` of its type group has (DermaMag magnesium spray in the magnesium-capsules group).

Everything here is pure except the DB layer at the end (read-only; ``apply`` writes ``type_kind``, ``type_group``,
``type_version`` and ``type_breakdown`` of ``winners_v2`` and keeps the ``tipo-v1`` values in ``type_breakdown.v1``, so
the command is idempotent and reversible).
"""

from __future__ import annotations

import json
import re
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from .concept_search import USE_WORDS
from .type_competition import GENERIC_WORDS, KIND_CATALOG, KIND_HERO, fold

TYPE_VERSION_V2 = "tipo-v2"
TYPE_VERSION_V21 = "tipo-v2.1"
KIND_INSUMO = "insumo"
KIND_LABELS_V2 = {KIND_CATALOG: "de catálogo", KIND_HERO: "héroe", KIND_INSUMO: "insumo o repuesto"}

TYPE_V2: dict = {
    "version": TYPE_VERSION_V2,
    "line_min_models": 5,  # listings of one identity with the same template (distinct fillers)
    "line_min_variety": 3,  # distinct fillers that are not only colours or measures
    "cluster_share": 0.5,  # a cluster is in a family / line / insumo class when ≥ this share of its members are
    "form_share_max": 0.15,  # a product form carried by ≤ 15 % of its tipo-v1 group protects the row as «héroe»
    "form_group_min": 10,  # … in groups of ≥ 10 measured rows
    "group_base_family": 1_000_000,  # type_group ids of tipo-v2 (tipo-v1 ids are < 30,000 in cv2.8)
    "group_base_insumo": 1_100_000,
    "group_base_line": 2_000_000,
    "vehicle_parts": True,  # insumo «vehiculo»: parts that fit one motorcycle or car model
    "assortment_min": 8,  # supplier assortments of a fashion / jewelry / decor noun (0 = off)
    "agro_supplier_min": 10,  # agro-veterinary stores: ≥ 10 agro listings …
    "agro_supplier_share": 0.25,  # … and ≥ 25 % of the identity's listings (0 = off)
    "oficio": False,  # tipo-v2.1: insumo «oficio» (ferretería y herramientas de oficio) in the hardware categories
}
#: ``tipo-v2.1`` (agente-insumos-2, 5 oct, H-670): ``tipo-v2`` plus the insumo class ``oficio`` (:func:`oficio_of`).
TYPE_V21: dict = {**TYPE_V2, "version": TYPE_VERSION_V21, "oficio": True}
TYPE_CONFIGS = {TYPE_VERSION_V2: TYPE_V2, TYPE_VERSION_V21: TYPE_V21}

_TOKEN_RE = re.compile(r"[a-zñ0-9]+")


def tokens(title: str | None) -> list[str]:
    """Folded words of a title (``[a-z0-9]+``; «ñ» as «n»: diseño → diseno, guadaña → guadana)."""
    return _TOKEN_RE.findall(fold(title).replace("ñ", "n"))


def _set(text: str) -> frozenset[str]:
    return frozenset(text.split())


# ── lexicons (folded) ────────────────────────────────────────────────────────
#: Brands and model words of phones, tablets, laptops and earbuds: the slot of a case line, the device of a case.
#: «moto» is a motorcycle unless a Motorola model follows (:func:`has_device`).
DEVICE_BRANDS = _set("""
iphone ipad macbook airpods apple samsung galaxy xiaomi xioami xiomi redmi poco huawei honor oppo reno realme motorola
nokia zte tecno infinix vivo alcatel pixel oneplus xperia kindle
""")
DEVICE_WORDS = DEVICE_BRANDS | _set("""
note pro max plus lite ultra mini prime neo fe se edge nova mate spark camon pova hot blade touchbar air celular
celulares telefono smartphone tablet
""")
_MOTO_MODEL = re.compile(r"^(?:[gez]\d+[a-z]*|edge|one)$")


def has_device(ws: Sequence[str]) -> bool:
    """A phone, tablet, laptop or earbuds brand in the title («moto g60» is a Motorola; «moto» alone a motorcycle)."""
    if set(ws) & DEVICE_BRANDS:
        return True
    return any(w == "moto" and i + 1 < len(ws) and _MOTO_MODEL.match(ws[i + 1]) for i, w in enumerate(ws))


COLOR_WORDS = _set("""
negro negra negros negras blanco blanca blancos blancas rojo roja rojos azul azules verde verdes amarillo amarilla
rosado rosada rosa fucsia morado morada lila violeta gris beige cafe marron dorado dorada plateado plateada naranja
turquesa vinotinto vino tinto miel crema nude transparente multicolor coral menta aguamarina celeste
""")
#: Sizes: «s», «m», «l», «t» (talla) and the like are measures, not letters.
SIZE_WORDS = _set("xs s m l t xl xxl xxxl talla tallas")
#: Units after a number: the number is a measure (capacity, size, power, pack), not a model.
UNIT_WORDS = _set("""
ml l lt lts litro litros gr g grs gramos kg kilo kilos cm mm m mt mts metro metros w v amp ah mah gb tb pulgadas pulg
oz cc und unid unidad unidades cap caps capsulas tabletas pcs pzs piezas hojas x awg ft niveles puestos pares
colores servicios cajones puertas ruedas velocidades pisos personas
""")
#: Words that open a design slot: what follows them (until «para» / «con», at most 4 words) is the design.
DESIGN_MARKERS = _set("""
diseno disenos estampado estampada estampados estampadas motivo motivos personaje personajes print ref referencia
modelo modelos tema
""")
_SLOT_STOP = _set("para con en y")
_DESIGN_MAX = 4
#: Characters, franchises and football teams (a printed design).
CHARACTER_WORDS = _set("""
stitch spiderman batman superman avengers marvel disney frozen elsa mickey minnie barbie kitty kuromi cinnamoroll
sanrio pokemon pikachu mario sonic minecraft roblox bluey peppa goku naruto potter messi ronaldo cr7 millonarios
nacional junior hulk thor groot snoopy garfield simpsons esponja mcqueen capitan unicornio dinosaurio astronauta
""")
#: Conditions, symptoms and pests: what a product is **for** (a subset of :data:`concept_search.USE_WORDS` without
#: pets and body parts, which name audiences and garments too: «collar para perro», «buzo cuello alto»).
CONDITION_WORDS = frozenset(USE_WORDS - _set("""
acuario pecera mascota mascotas perro perros gato gatos espalda cuello lumbar cervical rodilla rodillas tobillo
tobillos estres
""")) | _set("acuario pecera lumbar cervical")
#: Body parts count as a use only after «para / de / alivia / dolor / soporte / masajeador …» and not before a garment
#: cut («cuello alto», «espalda abierta»).
BODY_WORDS = _set("espalda cuello rodilla rodillas tobillo tobillos hombro hombros pies pie piernas")
_BODY_BEFORE = _set("para de del alivia alivio dolor soporte masajeador masaje protector almohada")
_BODY_NOT_AFTER = _set("alto alta tortuga v redondo redonda mao cuadrado barco abierta abierto descubierta halter "
                       "bandeja camisero")
#: «anti…» words of a health use (not antideslizante, antifluido, antiadherente, antirrobo …).
ANTI_USE = _set("""
anticaspa anticaida antiedad antiarrugas anticelulitis antiestrias antiinflamatorio antiinflamatoria antiacne
antimanchas antihongos antipiojos antipulgas antimosquitos antironquidos antirreflujo antireflujo
antitranspirante antibacterial antiseptico
""")
#: Hero hooks: a title with one never enters a variety family or line (D-555).
HERO_HOOKS = _set("""
termico termica termicos termicas rastreador localizador gps airtag magico magica magicos magicas sensorial
sensoriales reutilizable reutilizables caligrafia didactico didactica montessori moldeador moldeadora compresion
corrector correctora ortopedico ortopedica masajeador masajeadora silencioso silenciosa borrable defensa
""")


def use_hooks(title: str | None) -> list[str]:
    """The use of a product in its title: a condition or pest, an «anti…» health word, or a body part after «para /
    de / dolor …» (D-555: «un producto único con uso propio no puede caer en catálogo por parecido»). Pure."""
    ws = tokens(title)
    out = []
    for i, w in enumerate(ws):
        if w in CONDITION_WORDS or w in ANTI_USE:
            out.append(w)
        elif w in BODY_WORDS:
            before = set(ws[max(0, i - 2):i])
            after = ws[i + 1] if i + 1 < len(ws) else None
            if before & _BODY_BEFORE and after not in _BODY_NOT_AFTER:
                out.append(w)
    return list(dict.fromkeys(out))


def has_hero_hook(title: str | None) -> list[str]:
    """Use words (:func:`use_hooks`) and hero hooks of a title: the reasons a listing is not a variety model. Pure."""
    hooks = [w for w in tokens(title) if w in HERO_HOOKS or (w.endswith("s") and w[:-1] in HERO_HOOKS)
             or (w.endswith("es") and w[:-2] in HERO_HOOKS)]
    return list(dict.fromkeys([*use_hooks(title), *hooks]))


# ── variety families by vocabulary ───────────────────────────────────────────
@dataclass(frozen=True)
class Family:
    key: str
    label: str
    index: int  # stable: type_group = group_base_family + index


FAMILIES = {f.key: f for f in (
    Family("fundas", "Fundas y carcasas de celular", 1),
    Family("vinilos", "Vinilos y papel decorativo", 2),
    Family("llaveros", "Llaveros", 3),
    Family("individuales", "Individuales y manteles", 4),
    Family("cuadros", "Cuadros y láminas decorativas", 5),
    Family("libros", "Libros", 6),
    Family("estampados", "Ropa estampada: camisetas, busos, medias, disfraces", 7),
    Family("cuadernos", "Cuadernos y agendas", 8),
    Family("mugs", "Mugs y tazas estampadas", 9),
    Family("fragancias", "Perfumes, colonias y splash", 10),
    Family("ropa_cama", "Ropa de cama y tendidos", 11),
    Family("peluches", "Peluches de juguete", 12),
    Family("bisuteria", "Bisutería y joyería", 13),
    Family("decoracion", "Decoración: floreros, centros de mesa, adornos", 14),
)}
_CASE_NOUNS = _set("funda fundas carcasa carcasas case cases forro forros estuche estuches protector protectores cover "
                   "bumper vidrio mica")
_CASE_DESIGN_NOUNS = _set("carcasa carcasas case cases")
#: A case noun of another object («Honor & Glory estuche + perfumero», «estuche para gafas»).
_CASE_NOT = _set("perfume perfumes perfumero colonia locion acquadigio gafas lentes maquillaje cosmetiquera lapiz "
                 "lapices cuchillo reloj")
_VINYL_FIRST = _set("vinilo vinilos")
_PAPER_NEXT = _set("tapiz colgadura estilo vitral vitra decorativo decorativa adhesivo contact")
_KEYCHAIN = _set("llavero llaveros")
#: A keychain that is a gadget (tracker, charger, tool, defence) is not a keychain design.
_KEYCHAIN_NOT = _set("rastreador localizador gps airtag bluetooth linterna cargador power powerbank multiherramienta "
                     "navaja alarma defensa recargable encendedor")
_PLACEMAT = _set("individual individuales mantel manteles")
_PICTURE = _set("cuadro cuadros lienzo lienzos poster posters afiche afiches")
_PICTURE_LAMINA = _set("lamina laminas")
_PICTURE_NOT = _set("bicicleta bici moto mando bateria medico clinico cera depilar depilacion depilatoria acetato "
                    "lateral")
_BOOK = _set("libro libros biblia novela")
_BOOK_NOT = _set("sombras sombra paleta tela silencioso colorear sonoro interactivo rompecabezas rompecabeza juguete "
                 "madera caja fuerte alcancia")
_SHIRT = _set("camiseta camisetas buso busos buzo buzos hoodie hoodies saco sacos sudadera sudaderas camibuso polo "
              "polos tshirt medias poncho ponchos gorra gorras body bodys pijama pijamas")
#: A print on a garment: the words of a design, a team or a costume.
_SHIRT_PRINT = _set("estampado estampada estampados estampadas diseno disenos print personalizada personalizado "
                    "personalizadas sublimada sublimado frase frases retro seleccion equipo club hincha halloween "
                    "disfraz")
#: Jewelry (a necklace, a bracelet, earrings, a pendant); «cadena» only in the Bisutería category (a motorcycle chain
#: is not jewelry).
_JEWELRY = _set("collar collares pulsera pulseras manilla manillas anillo anillos arete aretes topo topos dije dijes "
                "candonga candongas tobillera tobilleras brazalete brazaletes gargantilla choker colgante colgantes "
                "piercing")
_JEWELRY_NOT = _set("perro perros gato gatos mascota mascotas inteligente smart gps identificacion neon glow running "
                     "celular porta retarda retardante vibrador anal pene estimulacion")
_NOTEBOOK = _set("cuaderno cuadernos agenda agendas libreta libretas planner")
_NOTEBOOK_NOT = _set("tactica tactico imantada imantado magnetica")
_MUG = _set("mug mugs taza tazas pocillo pocillos")
#: Fragrances (the owner's «colonias»): a perfume, a splash or a body mist, not a pheromone or a car/room freshener.
_FRAGRANCE = _set("perfume perfumes colonia colonias splash mist fragancia fragancias parfum eau")
_FRAGRANCE_NOT = _set("feromona feromonas pheromone pheromona ambientador ambiental carro auto vehiculo mascota "
                      "mascotas perro gato perfumero perfumeros difusor hair cabello capilar density botella atomizador "
                      "recargable funda cojin")
#: Bed linen (the owner's «tendidos»).
_BEDDING = _set("sabana sabanas tendido tendidos edredon edredones cobija cobijas cubrelecho cubrelechos duvet cobertor "
                "plumon sleeping")
#: Toy plush (a heat pack, a breathing or a sleep plush is a product with its own use: hooks and these words).
_PLUSH = _set("peluche peluches")
_PLUSH_NOT = _set("respira respiracion dormir relajante calmante ruido proyector grabadora interactivo musical luz "
                  "calentador bolsa agua camina salta sonido mueve colorear apego mordedor convertible estres "
                  "palmaditas automatico automatica arrullador arrulla calma")
#: Decor pieces: a vase, a centrepiece, an ornament, artificial flowers (many interchangeable designs).
_DECOR_HEAD = _set("florero floreros jarron jarrones portavela portavelas adorno adornos escultura esculturas figura "
                   "figuras centro arreglo arreglos flor flores planta plantas jardin jardines")
_DECOR_WORDS = _set("decorativo decorativa decorativos decorativas decoracion artificial artificiales navideno "
                    "navidena navidenos navidenas")
#: Decor words on a product with a function (a lamp, a clock, an organizer, a mirror, a bin) do not make it decor.
_DECOR_NOT = _set("lampara lamparas luz luces reloj organizador organizadores espejo caneca papelera cesta canasta "
                  "perchero repisa estante soporte dispensador humidificador difusor ambientador proyector juego "
                  "juegos sonido musical bailarin")
_DECOR_CATEGORIES = frozenset({"Hogar", "Natural Home", "Navidad", "Otro"})
_STATIONERY = _set("cuaderno cuadernos block carpeta carpetas lamina acetato colores lapiz lapices boligrafo marcador "
                   "marcadores resaltador cartulina papel pliego regla borrador tijeras")


def _first_content(ws: Sequence[str], skip: frozenset[str] = frozenset(), n: int = 1) -> list[str]:
    out = []
    for w in ws:
        if len(w) < 2 or w in GENERIC_WORDS or any(ch.isdigit() for ch in w) or w in skip:
            continue
        out.append(w)
        if len(out) >= n:
            break
    return out


def family_of(title: str | None, category: str | None = None) -> str | None:
    """The variety family of a listing (a key of :data:`FAMILIES`) or None. A title with a use word or hero hook is
    never a family (:func:`has_hero_hook`). Pure."""
    ws = tokens(title)
    if not ws or has_hero_hook(title):
        return None
    wset = set(ws)
    first = _first_content(ws, skip=DEVICE_WORDS)
    head = first[0] if first else None
    # phone cases: a case noun among the first content words (not after «con»: «airpods … con estuche» are earbuds)
    # and a device; or «case / carcasa … diseño …»
    lead = _first_content(ws, skip=DEVICE_WORDS | _set("moto"), n=3)
    case_at = next((i for i, w in enumerate(ws) if w in _CASE_NOUNS), None)
    if (case_at is not None and set(lead) & _CASE_NOUNS and "con" not in ws[:case_at] and has_device(ws)
            and not (wset & _CASE_NOT)):
        return "fundas"
    if head in _CASE_DESIGN_NOUNS and wset & DESIGN_MARKERS:
        return "fundas"
    if head in _VINYL_FIRST or (head == "papel" and _next_after(ws, "papel") in _PAPER_NEXT):
        return "vinilos"
    if head == "decorativo" and wset & DESIGN_MARKERS:
        return "vinilos"
    if head in _KEYCHAIN and not (wset & _KEYCHAIN_NOT):
        return "llaveros"
    if head in _PLACEMAT:
        return "individuales"
    if (head in _PICTURE or (head in _PICTURE_LAMINA and wset & _set("decorativa decorativas"))) \
            and not (wset & _PICTURE_NOT):
        return "cuadros"
    if head in _BOOK and not (wset & _BOOK_NOT):
        return "libros"
    if category == "Libros" and head and not (wset & _BOOK_NOT) and not (wset & _STATIONERY):
        return "libros"
    if head in _SHIRT and (wset & _SHIRT_PRINT or wset & CHARACTER_WORDS):
        return "estampados"
    if head in _NOTEBOOK and not (wset & _NOTEBOOK_NOT):
        return "cuadernos"
    if head in _MUG and (wset & _SHIRT_PRINT or wset & CHARACTER_WORDS):
        return "mugs"
    if set(_first_content(ws, n=4)) & _FRAGRANCE and not (wset & _FRAGRANCE_NOT):
        return "fragancias"
    if head in _BEDDING or (head == "ropa" and _next_after(ws, "ropa") == "cama") \
            or (head == "juego" and "sabanas" in wset):
        return "ropa_cama"
    if head in _PLUSH and not (wset & _PLUSH_NOT):
        return "peluches"
    lead3 = set(_first_content(ws, n=3))
    if (lead3 & _JEWELRY or (category == "Bisutería" and "cadena" in lead3)) and not (wset & _JEWELRY_NOT):
        return "bisuteria"
    if not (wset & _DECOR_NOT) and (
            (head in _DECOR_HEAD and (wset & _DECOR_WORDS or head in _set("florero floreros jarron jarrones "
                                                                           "portavela portavelas adorno adornos")
                                      or (head == "centro" and "mesa" in wset)))
            or (category in _DECOR_CATEGORIES and wset & _DECOR_WORDS and head not in _set("kit set combo"))):
        return "decoracion"
    return None


def _next_after(ws: Sequence[str], word: str) -> str | None:
    for i, w in enumerate(ws[:-1]):
        if w == word:
            for x in ws[i + 1:]:
                if x not in ("de", "del", "la", "el"):
                    return x
    return None


# ── B2B supplies («insumo») ──────────────────────────────────────────────────
INSUMO_CLASSES = {k: (label, i) for i, (k, label) in enumerate((
    ("repuestos", "Repuestos de máquinas y herramientas"),
    ("agro", "Agroquímicos y productos veterinarios"),
    ("granel", "Materiales a granel y empaques"),
    ("electrico", "Componentes eléctricos y electrónicos"),
    ("vehiculo", "Repuestos de moto y carro por modelo"),
    ("oficio", "Ferretería y herramientas de oficio"),
), start=1)}
#: Motorcycle brands and models (strong tokens: a word of Spanish would be ambiguous: «best», «hero», «viva»).
MOTO_MODELS = _set("""
pulsar boxer nkd akt dominar bws xtz gixxer discover crypton xpulse ktm adxtg ybr apache hunk twister nmax fazer bajaj
yamaha suzuki kawasaki tvs kymco agility duke benelli zontes voge jialing auteco hibari rtx cfmoto dinamyk ayco
""")
#: Car brands (for the parts that only fit a model).
CAR_BRANDS = _set("""
chevrolet renault mazda toyota kia hyundai nissan ford volkswagen mitsubishi suzuki spark aveo twingo logan sandero
""")
#: Model tokens that are a motorcycle only with a number after them («dr 160», «fz 2.0», «mt 07», «ns 200»).
_MOTO_NUMBERED = _set("dr fz mt ns gn cb rx tt xr crf dt cf")
#: Parts that fit one vehicle model (not accessories a rider buys for any bike: lights, grips, helmets, gloves).
VEHICLE_PARTS = _set("""
guarda guardacadena guardabarro protector bomba farola stop filtro banda bandas pastilla pastillas gato manigueta
maniguetas sillin tanque mofle exosto carburador cadena pinon kit amortiguador amortiguadores rin tapa cubierta
carenaje tijera telescopio telescopios cilindro piston clutch embrague cable bobina cdi regulador estator bujia
velocimetro tablero switch chapa parrilla defensa slider sliders cupula acutrax barra lateral frontal piso disco base
bases balancin empaque reten rodamiento balinera buje plato relacion rueda rotula terminal radiador correa tensor
inyector sensor sincronizacion distribucion
""")
_PART_NOUNS = _set("""
tapa valvula inducido carbon carbones escobilla escobillas rodamiento rodamientos balinera balineras empaque empaques
empaquetadura bujia bujias carburador piston cilindro biela ciguenal bobina estator rotor embrague diafragma membrana
reten retenedor sello buje bujes polea pinon eje muela muelas yoyo cabezal cuchilla cuchillas punta puntas boquilla
boquillas arrancador espada cadena nylon guia tarjeta plaqueta disco discos broca brocas hoja hojas manguera kit
repuesto repuestos resistencia aro bateria
""")
#: Part nouns that are a spare part with a model code alone («valvula … H134», «piston … TU26»).
_PART_CODE_NOUNS = _set("valvula inducido carbon carbones escobilla escobillas bobina diafragma membrana reten "
                        "retenedor piston cilindro carburador balinera balineras rodamiento rodamientos")
_MACHINES = _set("""
fumigadora fumigador guadana guadanadora motosierra rotomartillo taladro pulidora esmeril esmeriladora compresor
motobomba hidrolavadora generador podadora cortacesped soldador soldadora berbiqui estacionaria lavadora nevera
multiherramienta cautin stihl husqvarna bosch dewalt makita shindaiwa greca licuadora oster freidora cafetera
""")
_MACHINE_PHRASES = (("corta", "baldosa"), ("cortadora", "baldosa"), ("planta", "electrica"), ("bomba", "agua"))
#: A spare part sold with its product («quita callos + 10 repuestos») is the product.
_PART_NOT = _set("callos callo depiladora afeitadora rasuradora aerografo camelback removedor rodillo quita")
_AGRO = _set("""
herbicida herbicidas fungicida fungicidas fertilizante fertilizantes abono abonos foliar enraizador coadyuvante
glifosato paraquat multiquat grinot npk nematicida acaricida garrapaticida ivermectina oxitetraciclina meloxicam
meloxic veterinario veterinaria vet colvet ganado endoparasiticida agricola agricolas cultivo cultivos
""")
#: Toy vet kits («maletín veterinario infantil») are toys.
_AGRO_NOT = _set("juguete juguetes infantil ninos nino nina ninas maleta maletin disfraz didactico")
_AGRO_PHRASES = (("triple", "15"), ("uso", "veterinario"), ("sulfato", "de", "cobre"), ("cal", "agricola"))
#: Formulation codes of agrochemicals after a number («MULTIQUAT 200 SL», «SERPICO 40 WP», «EVIL 1.8 EC»).
_FORMULATION = _set("sl sc wp ec wg sg cs ew od sp wdg zc se")
_BULK = _set("mimbre alambre resina estuco")
_PUTTY_B2B = _set("poliester catalizador galon galones cunete continental automotriz kg")
_BULK_PHRASES = (("papel", "burbuja"), ("bolsas", "seguridad"), ("bolsa", "seguridad"),
                 ("cinta", "embalaje"), ("tubo", "silicona"), ("silicona", "clavos"), ("adhesivos", "amarra"),
                 ("etiquetas", "termicas"), ("sobres", "seguridad"), ("vinipel", "industrial"))
_BULK_HEAD_PHRASES = (("relleno", "siliconado"),)
_BULK_LENGTH = _set("metros mts mt m")
_ELECTRIC = _set("solenoide contactor contactores breaker breakers breker brekers totalizador rele reles relay")
_ELECTRIC_PHRASES = (("tarjeta", "adaptadora"), ("bateria", "sellada"), ("sensor", "inductivo"), ("modulo", "rele"))
_CODE_RE = re.compile(r"^(?=.*[a-z])(?=.*[0-9])[a-z0-9]{3,8}$")


def _has_phrase(ws: Sequence[str], phrases: Iterable[tuple[str, ...]]) -> tuple[str, ...] | None:
    """The first phrase whose words appear in order (with ≤ 1 word between each) in ``ws``."""
    for ph in phrases:
        for i, w in enumerate(ws):
            if w != ph[0]:
                continue
            j, ok = i, True
            for nxt in ph[1:]:
                k = next((k for k in range(j + 1, min(j + 3, len(ws))) if ws[k] == nxt), None)
                if k is None:
                    ok = False
                    break
                j = k
            if ok:
                return ph
    return None


def _model_code(ws: Sequence[str]) -> str | None:
    """A model code: letters and digits in one token (TU26, 143RS, H134, GBH), not a measure (500ml, 12v, x100)."""
    for i, w in enumerate(ws):
        if _CODE_RE.match(w) and not _is_measure_token(w, ws[i + 1] if i + 1 < len(ws) else None):
            return w
    return None


def vehicle_model(ws: Sequence[str]) -> str | None:
    """A motorcycle or car model in the title: a brand/model word (Pulsar, NKD, Gixxer, Chevrolet …) or a short model
    code followed by a number («dr 160», «fz 2.0», «mt 07»). Pure."""
    for i, w in enumerate(ws):
        if w in MOTO_MODELS or w in CAR_BRANDS:
            return w
        if w in _MOTO_NUMBERED and i + 1 < len(ws) and ws[i + 1][:1].isdigit():
            return f"{w} {ws[i + 1]}"
        if re.fullmatch(r"(?:fz|mt|ns|dr|gn|cb|xr|crf|dt)\d{2,3}", w):
            return w
    return None


def insumo_of(title: str | None, category: str | None = None, *, vehicle: bool = True,
              oficio: bool = False) -> tuple[str, str] | None:
    """``(class, reason)`` of a B2B supply (a key of :data:`INSUMO_CLASSES`) or None. Pure.

    * ``repuestos``: a part noun first (tapa, válvula, inducido, pistón, carburador, cuchilla, yoyo …) with the machine
      it belongs to (fumigadora, guadaña, rotomartillo, corta baldosa …), or a model code for the parts that are only
      spare parts (válvula H134, pistón TU26). «Repuesto» alone is not enough: refills of a consumer product («quita
      callos + 10 repuestos») are the product.
    * ``agro``: agrochemicals and veterinary drugs by keyword or formulation code («200 SL», «40 WP»).
    * ``electrico``: solenoid valves, contactors, relays, adapter cards, sealed batteries, sensor testers.
    * ``granel``: wicker, wire, resin, putty, packaging (papel burbuja, bolsas de seguridad, etiquetas térmicas) and
      rolls sold by length («x 50 metros»).
    * ``vehiculo``: a part that fits one motorcycle or car model («guarda cadena NKD», «bomba trasera DR 160», «filtro
      aceite Twister 300»); accessories for any bike (lights, grips, helmets) are not.
    * ``oficio`` (``oficio=True``, tipo-v2.1): see :func:`oficio_of`."""
    ws = tokens(title)
    if not ws:
        return None
    wset = set(ws)
    heads = _first_content(ws, n=2)
    head = heads[0] if heads else None
    part = head if head in _PART_NOUNS else (heads[1] if len(heads) > 1 and head in _set("kit juego set par")
                                              and heads[1] in _PART_NOUNS else None)
    if part and not (wset & _PART_NOT):
        mach = wset & _MACHINES
        ph = _has_phrase(ws, _MACHINE_PHRASES)
        if mach or ph:
            return "repuestos", f"{part} + {sorted(mach)[0] if mach else ' '.join(ph)}"
        code = _model_code(ws)
        if code is None and part in _set("balinera balineras rodamiento rodamientos"):
            code = next((w for w in ws if w.isdigit() and len(w) >= 4), None)  # bearing references: 6203, 6004
        if code and part in _PART_CODE_NOUNS:
            return "repuestos", f"{part} + código {code}"
    veh = vehicle_model(ws) if vehicle else None
    if veh and (part in VEHICLE_PARTS or head in VEHICLE_PARTS):
        return "vehiculo", f"{part or head} + {veh}"
    agro = wset & _AGRO
    if agro and not (wset & _AGRO_NOT):
        return "agro", sorted(agro)[0]
    ph = _has_phrase(ws, _AGRO_PHRASES)
    if ph:
        return "agro", " ".join(ph)
    for i, w in enumerate(ws[1:], start=1):
        if w in _FORMULATION and ws[i - 1].isdigit():
            return "agro", f"{ws[i - 1]} {w}"
    el = wset & _ELECTRIC
    if el:
        return "electrico", sorted(el)[0]
    ph = _has_phrase(ws, _ELECTRIC_PHRASES)
    if ph:
        return "electrico", " ".join(ph)
    if head == "masilla" and wset & _PUTTY_B2B:
        return "granel", "masilla"
    if head in _BULK or (wset & _BULK and head in _set("rollo bulto")):
        return "granel", head if head in _BULK else sorted(wset & _BULK)[0]
    ph = _has_phrase(ws, _BULK_PHRASES)
    if ph:
        return "granel", " ".join(ph)
    if head == "relleno" and _has_phrase(ws, _BULK_HEAD_PHRASES):
        return "granel", "relleno siliconado"
    # «x 50 metros», «x100m»: a length sold by the roll (ropes, wicker, mesh, cable)
    for i, w in enumerate(ws[:-1]):
        if w == "x" and ws[i + 1].isdigit() and int(ws[i + 1]) >= 25 and i + 2 < len(ws) and ws[i + 2] in _BULK_LENGTH:
            return "granel", f"x {ws[i + 1]} {ws[i + 2]}"
    return oficio_of(title, category) if oficio else None


# ── «oficio»: hardware-store and trade items (tipo-v2.1) ─────────────────────
#: Categories where the trade vocabulary applies (folded): «pala», «disco», «cinta», «rodillo» or «sellador» mean
#: something else in Belleza, Cocina or Sex Shop (the first measure without this gate hit 144 beauty rows).
OFICIO_CATEGORIES = frozenset({"herramientas", "ferreteria y cacharro", "ferreteria"})
#: First content noun of a trade item: field tools, abrasives, welding, paints and sealants, fasteners, measuring and
#: marking, machine accessories (plate, tank, bell, chain bar of a brush cutter or cutting machine), site consumables.
#: Hand-tool sets (alicates, llaves, destornilladores, copas, raches, brocas) are NOT here: they are sold to the home
#: handyman by ad («kit de herramientas 46 piezas»), the owner voted «sí» on drills and laser levels (30 Sep).
OFICIO_HEADS = _set("""
disco discos lija lijas piedra piedras muela muelas serrucho serruchos segueta seguetas
pala palas pico picos azadon azadones machete machetes rastrillo rastrillos carretilla carretillas balde baldes hacha
hachas barreton mazo mazos almadana llana llanas espatula espatulas brocha brochas rodillo rodillos
cautin cautines soldadura electrodo electrodos careta caretas remachadora remachadoras
aerosol lubricante lubricantes silicona sellador masilla estuco pintura thinner desengrasante antioxidante grasa
esmalte pegacor fragua vinipel espuma teja buril
tornillo tornillos clavo clavos puntilla puntillas tuerca tuercas arandela arandelas chazo chazos abrazadera
abrazaderas amarre amarres angulos perfil acople acoples grapa grapas remache remaches cinta cintas
flexometro tiralinea tiralineas escuadra plomada cincel cortafrio
sonda fumigadora fumigadoras guadana guadanadora
placa tanque transmision campana carcasa cubierta arnes cabo espada rodachin sifon rejilla cazuela cuchilla
cuchillas
""")
#: A consumer product with a hook that sells by ad: cordless, rechargeable, laser, smart, solar, portable gadgets
#: and DIY for the home. Never «oficio» (the hero protection of ``tipo-v2`` applies on top: :func:`has_hero_hook`).
OFICIO_PROTECT = _set("""
inalambrico inalambrica inalambricos inalambricas recargable recargables bateria baterias laser digital inteligente
smart usb solar led bluetooth wifi portatil vacio hogar casa bricolaje diy pared reparador reparadora reparar arreglar
goteras impermeabilizante epoxica pegamento moto motos butil destapa caneria cadena flex
""")
#: Agro-forestry machines and their accessories: the cordless / battery word is the machine's, not a gadget's.
OFICIO_MACHINES = _set("guadana guadanadora fumigadora motosierra")


def oficio_protected(title: str | None) -> bool:
    """A title that is a consumer gadget or has a hero hook: never «oficio» (the agro-forestry machines keep their
    battery word: :data:`OFICIO_MACHINES`). Pure."""
    ws = tokens(title)
    if has_hero_hook(title):
        return True
    head = (_first_content(ws, n=1) or [None])[0]
    return bool(set(ws) & OFICIO_PROTECT) and head not in OFICIO_MACHINES


def oficio_of(title: str | None, category: str | None = None) -> tuple[str, str] | None:
    """``("oficio", reason)`` for a hardware-store or trade item (field tool, abrasive, welding, sealant, fastener,
    measuring tool, machine accessory) in a hardware category, else None. Pure. A protected title
    (:func:`oficio_protected`) is never «oficio»."""
    if fold(category) not in OFICIO_CATEGORIES:
        return None
    ws = tokens(title)
    if not ws or oficio_protected(title):
        return None
    head = (_first_content(ws, n=1) or [None])[0]
    if head in OFICIO_HEADS:
        return "oficio", f"herramienta o material de oficio: {head}"
    return None


#: An identity whose catalogue is ≥ ``agro_supplier_share`` agrochemicals / vet drugs (with ≥ ``agro_supplier_min`` of
#: them) is an agro-veterinary store: its listings with a dose or a pack («x10 tabletas», «x 50ml»), vitamins or pest
#: killers are supplies too (Zupertools: «Sobre maíz vitamínico x10 tabletas», «Beltur multivitamínico»), not its
#: tools, padlocks or hardware.
_AGRO_ITEM_WORDS = _set("vitaminico vitaminica vitaminas multivitaminico vitaminado tabletas ovulos inyectable "
                        "sobre sobres bolo frasco dosis mata matarriera cebo hormiguicida raticida")
_AGRO_DOSE_RE = re.compile(r"^(?:x\d+|\d+(?:ml|gr|g|kg|cc|mg|ui|lt|l))$")
_AGRO_ITEM_NOT = _set("""
motosierra guadana guadanadora fumigadora candado llave malla pala machete bomba taladro pulidora manguera tijera
tijeras serrucho martillo alicate destornillador bota botas guante guantes
""")


def agro_supplier_item(title: str | None) -> str | None:
    """The reason a listing of an agro-veterinary store is a supply (a dose, a pack, a vitamin, a pest killer), or
    None. Pure."""
    ws = tokens(title)
    if not ws or set(ws) & _AGRO_ITEM_NOT:
        return None
    hit = set(ws) & _AGRO_ITEM_WORDS
    if hit:
        return sorted(hit)[0]
    for i, w in enumerate(ws):
        if _AGRO_DOSE_RE.match(w) or (w == "x" and i + 1 < len(ws) and ws[i + 1].isdigit()):
            return "dosis"
    return None


def agro_suppliers(identities: Sequence[int], insumos: Sequence[tuple[str, str] | None], *, min_items: int = 10,
                   min_share: float = 0.25) -> set[int]:
    """Identities whose listings are ≥ ``min_share`` agro supplies, with ≥ ``min_items`` of them. Pure."""
    tot: Counter = Counter()
    agro: Counter = Counter()
    for ident, ins in zip(identities, insumos):
        tot[int(ident)] += 1
        if ins and ins[0] == "agro":
            agro[int(ident)] += 1
    return {i for i, n in agro.items() if n >= min_items and n / tot[i] >= min_share}


# ── variety slots and templates (supplier lines) ─────────────────────────────
SLOT = "#"
#: Filler kinds: a line needs fillers that are not only colours or measures.
F_DEVICE, F_DESIGN, F_CHAR, F_LETTER, F_CODE, F_COLOR, F_MEASURE = (
    "device", "design", "character", "letter", "code", "color", "measure")
VARIETY_FILLERS = (F_DEVICE, F_DESIGN, F_CHAR, F_LETTER, F_CODE)


def _is_measure_token(w: str, nxt: str | None) -> bool:
    """A number with a unit («500ml», «12v», «x100», «2x1», «3», «ml» next) is a measure, not a model."""
    if re.fullmatch(r"x?\d+([.,]\d+)?", w):
        return nxt in UNIT_WORDS if nxt is not None else False
    m = re.fullmatch(r"x?\d+([.,]\d+)?([a-z]+)", w)
    if m:
        return m.group(2) in UNIT_WORDS
    return bool(re.fullmatch(r"\d+x\d+", w) or re.fullmatch(r"x\d+", w))


#: Footwear nouns that end a design slot too.
_SANDAL_SHOE = _set("sandalia sandalias zapato zapatos tenis bota botas baleta baletas mocasin mocasines")
#: Inch sizes of pipes and fittings («1/2», «1,1/4», «3/4"») are measures: rewritten before tokenizing.
_FRACTION_RE = re.compile(r"(?:\d+[.,])?\d+\s*/\s*\d+\s*\"?")


def slot_template(title: str | None) -> tuple[tuple[str, ...], tuple[tuple[str, str], ...]]:
    """``(template, fillers)``: the title with its variety slots collapsed to ``#`` and the ``(kind, word)`` fillers.

    Slots: device words, words after a design marker (until «para» / «con», at most 4), characters and teams, single
    letters, model codes and design numbers, colours, sizes and measures (a measure keeps its unit in the template:
    «freidora # litros»; inch fractions are measures). Pure."""
    ws = tokens(_FRACTION_RE.sub(" 0pulg ", fold(title)))
    out: list[str] = []
    fill: list[tuple[str, str]] = []
    in_design = 0
    for i, w in enumerate(ws):
        nxt = ws[i + 1] if i + 1 < len(ws) else None
        kind = None
        if in_design and w not in _SLOT_STOP and w not in ASSORTMENT_NOUNS and w not in _SANDAL_SHOE:
            kind = F_DESIGN
            in_design -= 1
        else:
            in_design = 0
            if w in DESIGN_MARKERS:
                out.append(w)
                in_design = _DESIGN_MAX
                continue
            if any(ch.isdigit() for ch in w):
                kind = F_MEASURE if _is_measure_token(w, nxt) else F_CODE
            elif w in DEVICE_WORDS:
                kind = F_DEVICE
            elif w in CHARACTER_WORDS:
                kind = F_CHAR
            elif w in COLOR_WORDS:
                kind = F_COLOR
            elif w in SIZE_WORDS:
                kind = F_MEASURE
            elif len(w) == 1 and w not in ("x", "y", "e", "o", "a"):
                kind = F_LETTER
        if kind is None:
            out.append(w)
            continue
        fill.append((kind, w))
        if not out or out[-1] != SLOT:
            out.append(SLOT)
    return tuple(out), tuple(fill)


def filler_key(fillers: Sequence[tuple[str, str]]) -> tuple[str, bool]:
    """``(key, is_variety)``: the fillers as one string and whether any of them is a model, design, character, letter
    or code (not only colours or measures). Pure."""
    return " ".join(w for _, w in fillers), any(k in VARIETY_FILLERS for k, _ in fillers)


def _content_words(template: Sequence[str]) -> list[str]:
    return [w for w in template if w != SLOT and len(w) >= 3 and w not in GENERIC_WORDS and w not in DESIGN_MARKERS]


def _template_ok(template: Sequence[str]) -> bool:
    """A usable template has a slot and ≥ 2 content words (≥ 3 letters, not generic, not a design marker): «reloj
    skmei #», «camiseta oversize #», «individuales diseño #» are lines of one product type; «proyector #» or «drone #»
    (one noun and a model) would put every model of a hero type in one line."""
    return SLOT in template and len(_content_words(template)) >= 2


@dataclass
class Line:
    identity: int
    template: tuple[str, ...]
    rows: list[int] = field(default_factory=list)
    fillers: list[str] = field(default_factory=list)  # distinct filler keys, in row order
    variety: int = 0  # distinct fillers that are models / designs / characters / letters / codes

    @property
    def label(self) -> str:
        return " ".join("…" if w == SLOT else w for w in self.template)


def find_lines(identities: Sequence[int], titles: Sequence[str | None], *, min_models: int = 5, min_variety: int = 3,
               blocked: Sequence[bool] | None = None) -> tuple[list[int], list[Line]]:
    """Supplier variety lines: per identity, the listings with the same :func:`slot_template` and ≥ ``min_models``
    distinct fillers, ≥ ``min_variety`` of them with a varying model, design, character, letter or code (filler words
    shared by every member, like the «fs01» of «guayos fs01 celeste / fucsia», do not count). ``blocked`` rows (a hero
    hook, an insumo) never join a line. Returns ``(line index per row or -1, lines)``; lines in a deterministic order
    (identity, template). Pure."""
    groups: dict[tuple[int, tuple[str, ...]], list[tuple[int, tuple[tuple[str, str], ...]]]] = defaultdict(list)
    for r, (ident, title) in enumerate(zip(identities, titles)):
        if blocked is not None and blocked[r]:
            continue
        tpl, fill = slot_template(title)
        if not _template_ok(tpl):
            continue
        groups[(int(ident), tpl)].append((r, fill))
    line_of = [-1] * len(titles)
    lines: list[Line] = []
    for (ident, tpl) in sorted(groups, key=lambda k: (k[0], k[1])):
        members = groups[(ident, tpl)]
        if len(members) < min_models:
            continue
        keys = [filler_key(f)[0] for _, f in members]
        distinct = dict.fromkeys(keys)
        if len(distinct) < min_models:
            continue
        common = set.intersection(*(set(w for _, w in f) for _, f in members))
        var = {k for k, (_, f) in zip(keys, members) if any(kind in VARIETY_FILLERS and w not in common
                                                            for kind, w in f)}
        if len(var) < min_variety:
            continue
        ln = Line(identity=ident, template=tpl, rows=[r for r, _ in members], fillers=list(distinct),
                  variety=len(var))
        for r in ln.rows:
            line_of[r] = len(lines)
        lines.append(ln)
    return line_of, lines


#: Nouns of fashion, jewelry, decor and character toys: a supplier with ≥ ``assortment_min`` listings that open with one
#: of them sells a catalogue of it (Erika's 47 busos, 33 school aprons by character; 20 silver studs by design).
ASSORTMENT_NOUNS = _set("""
camiseta camisetas buso busos buzo buzos hoodie hoodies sudadera sudaderas delantal delantales pijama pijamas vestido
vestidos blusa blusas gorra gorras topo topos arete aretes dije dijes pulsera pulseras anillo anillos bolso bolsos
billetera billeteras morral morrales sandalia sandalias tenis zapato zapatos jean jeans falda faldas enterizo enterizos
conjunto conjuntos chaqueta chaquetas camisa camisas reloj relojes perfume perfumes peluche peluches lienzo lienzos
cuadro cuadros vinilo vinilos llavero llaveros agenda agendas cuaderno cuadernos taza tazas mug mugs
cojin cojines sabana sabanas cobija cobijas medias florero floreros jarron jarrones portarretrato portarretratos
adorno adornos lego legos
""")


def find_assortments(identities: Sequence[int], titles: Sequence[str | None], *, min_models: int = 8,
                     blocked: Sequence[bool] | None = None, skip: Sequence[bool] | None = None,
                     start: int = 0) -> tuple[list[int], list[Line]]:
    """Supplier assortments: per identity, the listings whose head noun is the same :data:`ASSORTMENT_NOUNS` word,
    when ≥ ``min_models`` distinct titles share it. ``blocked`` rows (a hero hook) never join; ``skip`` rows (already
    in a line) are left out. Line indexes start at ``start``. Pure."""
    groups: dict[tuple[int, str], list[int]] = defaultdict(list)
    for r, (ident, title) in enumerate(zip(identities, titles)):
        if (blocked is not None and blocked[r]) or (skip is not None and skip[r]):
            continue
        head = _first_content(tokens(title))
        if head and head[0] in ASSORTMENT_NOUNS:
            groups[(int(ident), head[0])].append(r)
    line_of = [-1] * len(titles)
    lines: list[Line] = []
    for key in sorted(groups):
        rows = groups[key]
        distinct = dict.fromkeys(" ".join(tokens(titles[r])) for r in rows)
        if len(distinct) < min_models:
            continue
        ln = Line(identity=key[0], template=(key[1], SLOT), rows=rows, fillers=list(distinct), variety=len(distinct))
        for r in rows:
            line_of[r] = start + len(lines)
        lines.append(ln)
    return line_of, lines


# ── «forma distinta» protection of tipo-v1 catalogue rows ────────────────────
#: Product forms of consumables: a row whose form few rows of its tipo-v1 group share is its own product (DermaMag
#: spray among magnesium capsules).
FORM_WORDS = _set("spray parche parches rollon gotas gomita gomitas efervescente efervescentes")
#: The «forma distinta» protection applies to consumables of these categories, and never to a combo («+», kit).
FORM_CATEGORIES = frozenset({"Salud", "Bienestar", "Belleza", "Natural Home", "Salud y Bienestar"})
_COMBO_WORDS = _set("combo combos kit kits pack")


def form_words(title: str | None) -> list[str]:
    ws = tokens(title)
    out = [w for w in ws if w in FORM_WORDS]
    if "roll" in ws:
        out.append("rollon")
    return list(dict.fromkeys(out))


def rare_forms(title: str | None, group_titles: Sequence[str | None], *, share_max: float, min_group: int) -> list[str]:
    """The product forms of ``title`` that ≤ ``share_max`` of its group's titles carry (groups of ≥ ``min_group``; not
    for a combo: «gafa + spray» is a freebie). Pure."""
    mine = form_words(title)
    if not mine or len(group_titles) < min_group or "+" in (title or "") or set(tokens(title)) & _COMBO_WORDS:
        return []
    cnt = Counter(w for t in group_titles for w in set(form_words(t)))
    n = len(group_titles)
    return [w for w in mine if cnt.get(w, 0) / n <= share_max]


# ── per-cluster decision ─────────────────────────────────────────────────────
@dataclass
class Decision:
    kind: str | None  # catalog / insumo / hero / None (keep tipo-v1)
    rule: str  # family / line / insumo / hero_use / hero_form / v1 / none
    group_id: int | None = None
    group_label: str | None = None
    detail: dict = field(default_factory=dict)


def decide_cluster(member_rows: Sequence[int], *, title: str | None, category: str | None,
                   families: Sequence[str | None], insumos: Sequence[tuple[str, str] | None],
                   line_of: Sequence[int], lines: Sequence[Line], v1_kind: str | None,
                   v1_group_titles: Sequence[str | None] | None, cfg: Mapping = TYPE_V2,
                   supplier_names: Mapping[int, str] | None = None) -> Decision:
    """The ``tipo-v2`` kind of one PRODUCT cluster from its sellable members (rows of the universe) and its canonical
    title. Order: insumo, variety family, supplier line, «uso / forma distinta» protection of a ``tipo-v1``
    catalogue row, else ``tipo-v1``. A class holds when ≥ ``cluster_share`` of the members have it (a cluster without
    members is judged by its title). Pure."""
    share = float(cfg["cluster_share"])
    n = len(member_rows)

    def majority(values: Sequence) -> object | None:
        vals = [v for v in values if v is not None]
        if not vals:
            return None
        top, cnt = Counter(vals).most_common(1)[0]
        return top if cnt / max(n, 1) >= share else None

    hooks = has_hero_hook(title)
    # 1. insumo
    veh = bool(cfg.get("vehicle_parts", True))
    ins = majority([insumos[r][0] if insumos[r] else None for r in member_rows]) if n else (
        (insumo_of(title, category, vehicle=veh) or (None,))[0])
    if ins == "oficio" and oficio_protected(title):
        ins = None  # the cluster's own title is a consumer gadget: the members' vote does not override it (H-671)
    if ins:
        why = next((insumos[r][1] for r in member_rows if insumos[r] and insumos[r][0] == ins), None) if n else \
            (insumo_of(title, category, vehicle=veh) or (None, None))[1]
        label, idx = INSUMO_CLASSES[ins]
        return Decision(KIND_INSUMO, "insumo", int(cfg["group_base_insumo"]) + idx, label,
                        {"class": ins, "reason": why})
    if not hooks:
        # 2. variety family
        fam = majority([families[r] for r in member_rows]) if n else family_of(title, category)
        if fam:
            f = FAMILIES[fam]
            return Decision(KIND_CATALOG, "family", int(cfg["group_base_family"]) + f.index, f.label, {"family": fam})
        # 3. supplier line
        ln = majority([line_of[r] if line_of[r] >= 0 else None for r in member_rows]) if n else None
        if ln is not None:
            line = lines[int(ln)]
            who = (supplier_names or {}).get(line.identity)
            label = f"Línea de variedad: {line.label}" + (f" ({who})" if who else "")
            return Decision(KIND_CATALOG, "line", int(cfg["group_base_line"]) + int(ln), label,
                            {"line": int(ln), "template": line.label, "identity": line.identity,
                             "models": len(line.fillers), "variety": line.variety,
                             "examples": line.fillers[:8]})
    # 4. «uso / forma distinta»: a tipo-v1 catalogue row with its own use or a rare form returns to «héroe»
    if v1_kind == KIND_CATALOG:
        use = use_hooks(title)
        if use:
            return Decision(KIND_HERO, "hero_use", detail={"use": use})
        forms = rare_forms(title, v1_group_titles or [], share_max=float(cfg["form_share_max"]),
                           min_group=int(cfg["form_group_min"])) if category in FORM_CATEGORIES else []
        if forms:
            return Decision(KIND_HERO, "hero_form", detail={"forms": forms})
    return Decision(None, "v1" if v1_kind else "none", detail={"hooks": hooks} if hooks else {})


# ── DB ───────────────────────────────────────────────────────────────────────
def _rows(sql: str, params: list | None = None) -> list[tuple]:
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


@dataclass
class V2Run:
    build: str
    cfg: dict
    decisions: dict[int, Decision]  # cluster_id → decision (winners of the build)
    v1: dict[int, tuple[str | None, int | None, str | None]]  # cluster_id → stored tipo-v1 (kind, group, version)
    lines: list[Line]
    info: dict
    timing: dict


def _v1_values(tb: Mapping | None, kind: str | None, group: int | None, version: str | None):
    """The tipo-v1 (kind, group, version) of a row: from ``type_breakdown.v1`` when a tipo-v2 run already wrote the row
    (idempotency), else the current columns. ``tb`` may be the raw JSON text (a raw cursor returns jsonb as text)."""
    if isinstance(tb, str):
        try:
            tb = json.loads(tb)
        except ValueError:
            tb = None
    if isinstance(tb, Mapping) and isinstance(tb.get("v1"), Mapping):
        v1 = tb["v1"]
        return v1.get("kind"), v1.get("group"), v1.get("version")
    return kind, group, version


def measure(build: str, cfg: Mapping = TYPE_V2, *, identity_version: str | None = "auto",
            progress: Callable[[str], None] | None = None) -> V2Run:
    """Read-only: the universe of the build (sellable members of its PRODUCT clusters, identities), the families,
    insumo classes and supplier lines of every listing, and the decision of every winner of the build."""
    from . import type_competition as tc

    say = progress or (lambda m: None)
    t0 = time.monotonic()
    ver = tc.default_identity_version(build) if identity_version == "auto" else identity_version
    uni = tc.load_universe(build, ver)
    n = len(uni.pids)
    cat_of = dict(_rows("SELECT cluster_id, category_primary FROM clusters_v2 WHERE build_version = %s "
                        "AND level = 'PRODUCT'", [build]))
    cats = [cat_of.get(int(c)) for c in uni.clusters.tolist()]
    say(f"universe: {n:,} sellable listings, {uni.group_info['identities']:,} identities ({ver or 'accounts'})")
    t1 = time.monotonic()
    families = [family_of(t, c) for t, c in zip(uni.titles, cats)]
    veh = bool(cfg.get("vehicle_parts", True))
    ofi = bool(cfg.get("oficio", False))
    insumos = [insumo_of(t, c, vehicle=veh, oficio=ofi) for t, c in zip(uni.titles, cats)]
    agro_ids = agro_suppliers(uni.identities.tolist(), insumos, min_items=int(cfg.get("agro_supplier_min", 10)),
                              min_share=float(cfg.get("agro_supplier_share", 0.25))) \
        if cfg.get("agro_supplier_min") else set()
    for r, ident in enumerate(uni.identities.tolist()):
        if insumos[r] is None and int(ident) in agro_ids:
            why = agro_supplier_item(uni.titles[r])
            if why:
                insumos[r] = ("agro", f"proveedor agro-veterinario: {why}")
    blocked = [bool(has_hero_hook(t)) or ins is not None for t, ins in zip(uni.titles, insumos)]
    line_of, lines = find_lines(uni.identities.tolist(), uni.titles, min_models=int(cfg["line_min_models"]),
                                min_variety=int(cfg["line_min_variety"]), blocked=blocked)
    if int(cfg.get("assortment_min", 0)):
        # a listing of a variety family is already catalogue: the assortment only adds the others
        skip = [x >= 0 or f is not None for x, f in zip(line_of, families)]
        a_of, a_lines = find_assortments(uni.identities.tolist(), uni.titles, min_models=int(cfg["assortment_min"]),
                                         blocked=blocked, skip=skip, start=len(lines))
        line_of = [x if x >= 0 else y for x, y in zip(line_of, a_of)]
        lines = lines + a_lines
    say(f"families {sum(1 for f in families if f):,}, insumo {sum(1 for i in insumos if i):,}, "
        f"lines {len(lines):,} with {sum(1 for x in line_of if x >= 0):,} listings ({time.monotonic() - t1:.0f} s)")
    # members of each cluster (rows of the universe)
    rows_of: dict[int, list[int]] = defaultdict(list)
    for r, c in enumerate(uni.clusters.tolist()):
        rows_of[int(c)].append(r)
    # winners of the build with their stored tipo-v1 and canonical title
    win = _rows("""SELECT w.cluster_id, c.canonical_title, c.category_primary, w.type_kind, w.type_group,
                          w.type_version, w.type_breakdown
                   FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
                   WHERE w.build_version = %s""", [build])
    v1: dict[int, tuple] = {}
    for cid, _t, _c, kind, group, version, tb in win:
        v1[int(cid)] = _v1_values(tb, kind, group, version)
    # tipo-v1 group titles (for the «forma distinta» protection): canonical titles of the measured rows per group
    group_titles: dict[int, list[str]] = defaultdict(list)
    for cid, title, _c, *_ in win:
        k, g, _v = v1[int(cid)]
        if g is not None and k is not None:
            group_titles[int(g)].append(title)
    idents = {lines[i].identity for i in range(len(lines))}
    names = {}
    if idents:
        # an identity of sg-v2 is its root account: named after its store (what Dropi shows), else the person
        names = dict(_rows("SELECT supplier_id, COALESCE(NULLIF(store_name, ''), name) FROM suppliers "
                           "WHERE supplier_id = ANY(%s)", [sorted(idents)]))
    t2 = time.monotonic()
    decisions: dict[int, Decision] = {}
    for cid, title, cat, *_ in win:
        k, g, _v = v1[int(cid)]
        decisions[int(cid)] = decide_cluster(
            rows_of.get(int(cid), []), title=title, category=cat, families=families, insumos=insumos,
            line_of=line_of, lines=lines, v1_kind=k, v1_group_titles=group_titles.get(int(g)) if g is not None
            else None, cfg=cfg, supplier_names=names)
    info = {"identity_version": ver, "universe": uni.group_info, "winners": len(win), "agro_suppliers": len(agro_ids),
            "listings_family": sum(1 for f in families if f), "listings_insumo": sum(1 for i in insumos if i),
            "lines": len(lines), "listings_in_lines": sum(1 for x in line_of if x >= 0)}
    return V2Run(build=build, cfg=dict(cfg), decisions=decisions, v1=v1, lines=lines, info=info,
                 timing={"load_s": round(t1 - t0, 1), "classify_s": round(t2 - t1, 1),
                         "decide_s": round(time.monotonic() - t2, 1)})


def final_kind(dec: Decision, v1_kind: str | None) -> str | None:
    return dec.kind if dec.kind is not None else v1_kind


def summarize(run: V2Run, *, gate: Mapping[int, bool] | None = None) -> dict:
    """Transitions tipo-v1 → tipo-v2 (all winners and deliverables), rules, and the biggest new groups."""
    trans: Counter = Counter()
    trans_d: Counter = Counter()
    rules: Counter = Counter()
    groups: Counter = Counter()
    for cid, dec in run.decisions.items():
        k1 = run.v1[cid][0]
        k2 = final_kind(dec, k1)
        key = f"{k1 or 'sin medir'} → {k2 or 'sin medir'}"
        trans[key] += 1
        rules[dec.rule] += 1
        if gate is not None and gate.get(cid):
            trans_d[key] += 1
        if dec.group_label and dec.kind in (KIND_CATALOG, KIND_INSUMO):
            groups[(dec.kind, dec.group_label)] += 1
    return {"version": run.cfg["version"], "info": run.info, "timing_s": run.timing,
            "transitions": dict(trans.most_common()), "transitions_deliverable": dict(trans_d.most_common()),
            "rules": dict(rules.most_common()),
            "top_groups": [{"kind": k, "label": lab, "winners": v} for (k, lab), v in groups.most_common(40)]}


def apply(run: V2Run, *, batch_size: int = 2000) -> dict:
    """Write ``type_kind``, ``type_group``, ``type_version`` and ``type_breakdown`` of the build's winners. The tipo-v1
    values are kept in ``type_breakdown.v1`` (the next run starts from them: idempotent). Rows neither measured by
    tipo-v1 nor classified by tipo-v2 are left untouched."""
    from django.db import transaction

    from saturation_engine.models import WinnerV2

    fields = ["type_kind", "type_group", "type_version", "type_breakdown"]
    written = unchanged = 0
    with transaction.atomic():
        objs = list(WinnerV2.objects.filter(build_version=run.build).only("id", "cluster_id", *fields))
        dirty = []
        for w in objs:
            dec = run.decisions.get(w.cluster_id)
            k1, g1, ver1 = run.v1.get(w.cluster_id, (None, None, None))
            if dec is None or (ver1 is None and dec.kind is None):
                unchanged += 1
                continue
            tb = dict(w.type_breakdown) if isinstance(w.type_breakdown, dict) else {}
            if "v1" not in tb:
                tb["v1"] = {"kind": k1, "group": g1, "version": ver1, "group_info": tb.get("group")}
            v1_group_info = tb["v1"].get("group_info")
            if dec.kind in (KIND_CATALOG, KIND_INSUMO) and dec.group_id is not None:
                w.type_kind, w.type_group = dec.kind, dec.group_id
                tb["group"] = {"id": dec.group_id, "noun": None, "label": dec.group_label, "kind": dec.kind,
                               "models": None, "identities": None, "mpi": None, "medoid_cluster_id": None,
                               "source": dec.rule}
            elif dec.kind == KIND_HERO:
                w.type_kind, w.type_group = KIND_HERO, g1
                tb["group"] = {**(v1_group_info or {}), "kind": KIND_HERO} if v1_group_info else None
            else:
                w.type_kind, w.type_group = k1, g1
                tb["group"] = v1_group_info
            tb["v2"] = {"version": run.cfg["version"], "rule": dec.rule, "kind": w.type_kind,
                        "changed": w.type_kind != k1, **dec.detail}
            w.type_breakdown = tb
            w.type_version = run.cfg["version"]
            dirty.append(w)
            written += 1
        WinnerV2.objects.bulk_update(dirty, fields, batch_size=batch_size)
    return {"written": written, "untouched": unchanged}


def undo(build: str, *, batch_size: int = 2000) -> dict:
    """Restore the tipo-v1 values kept in ``type_breakdown.v1`` (rows only classified by tipo-v2 go back to NULL)."""
    from django.db import transaction

    from saturation_engine.models import WinnerV2

    fields = ["type_kind", "type_group", "type_version", "type_breakdown", "type_suppliers", "type_listings",
              "type_level"]
    restored = 0
    with transaction.atomic():
        objs = list(WinnerV2.objects.filter(build_version=build, type_breakdown__has_key="v1").only("id", *fields))
        for w in objs:
            tb = dict(w.type_breakdown)
            v1 = tb.pop("v1") or {}
            tb.pop("v2", None)
            if v1.get("version") is None:
                for f in fields:
                    setattr(w, f, None)
            else:
                tb["group"] = v1.get("group_info")
                w.type_kind, w.type_group, w.type_version = v1.get("kind"), v1.get("group"), v1.get("version")
                w.type_breakdown = tb
            restored += 1
        WinnerV2.objects.bulk_update(objs, fields, batch_size=batch_size)
    return {"restored": restored}
