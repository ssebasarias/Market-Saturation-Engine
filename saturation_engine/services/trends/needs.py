"""Clasificación por reglas de las consultas relacionadas de Google Trends (``tr-v1``, D-622 propuesta).

Cada consulta relacionada («rising» o «top») cae en una clase:

- ``necesidad``: expresa un problema o una necesidad del comprador. Sub-clase ``problema`` (una condición o un uso:
  «para el dolor de espalda», «manchas», «cólicos», «pulgas»; el vocabulario de uso de ``concepto-v1``,
  :data:`~saturation_engine.services.winners_v2.concept_search.USE_WORDS` sin partes del cuerpo, más
  :data:`CONDITION_WORDS`), ``uso`` (una parte del cuerpo o un destinatario detrás de «para» / «contra»: «cojín para
  espalda», «cepillo para perro»; sin «para» es parte del nombre: «cepillo alisador de cabello») o ``pregunta``
  (quiere entender el producto: «cómo usar», «para qué sirve», «funciona», «beneficios», «opiniones»).
- ``precio``: «precio», «cuánto cuesta», «barato», «oferta».
- ``compra``: dónde comprarlo — tiendas y mercados («mercado libre», «falabella», «éxito», «temu»), «dónde comprar»,
  ciudades. Es una cuarta clase, fuera de las tres del brief: dice intención de compra y a quién compra el cliente.
- ``producto_marca``: todo lo demás (otra forma de llamar el producto, un modelo, una marca: «wavytalk», «cepillo
  secador»). Sin diccionario de marcas: una consulta ajena que se cuela en la lista (una celebridad) también cae aquí.

Orden de las reglas: precio > compra > necesidad (pregunta, problema, uso) > producto/marca; una consulta con precio y
tienda («precio mercado libre») cuenta como precio.

Las reglas trabajan sobre el texto plegado (minúsculas, sin tildes, ``ñ`` conservada).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping

from saturation_engine.services.winners_v2.concept_search import USE_WORDS, fold

CLASSES = ("necesidad", "producto_marca", "precio", "compra")

_PRICE_RE = re.compile(
    r"\b(precio|precios|cuanto (cuesta|vale|valen|cuestan)|valor|barat[oa]s?|economic[oa]s?|oferta|ofertas|descuento|"
    r"promocion|cop|pesos)\b")
_BUY_RE = re.compile(
    r"\b(donde (comprar|compro|venden|consigo|lo venden)|comprar|compra|venta|venden|tienda|tiendas|almacen|"
    r"domicilio|envio|mercado ?libre|mercadolibre|falabella|exito|alkosto|ktronix|homecenter|jumbo|olimpica|"
    r"amazon|temu|shein|aliexpress|alibaba|olx|dafiti|linio|d1|ara|isimo|farmatodo|cruz verde|la rebaja|"
    r"pepe ganga|miniso|flamingo|cerca de mi|bogota|medellin|cali|barranquilla|cartagena|"
    r"bucaramanga|pereira|manizales|cucuta|ibague|villavicencio|pasto|santa marta|monteria|neiva)\b")
_QUESTION_RE = re.compile(
    r"(^|\b)(como (se )?(usa|usar|utilizar|funciona|poner|colocar|quitar|eliminar|limpiar|hacer|curar|aliviar|"
    r"bajar|quemar|reducir|evitar|prevenir|tratar|combatir|desaparecer|blanquear|aclarar|dormir|instalar|cargar|"
    r"activar|elegir|saber)|para que (sirve|sirven|es|son)|que es|que son|funciona|sirve|beneficios|propiedades|"
    r"contraindicaciones|efectos( secundarios)?|opiniones|resenas|resena|vale la pena|es bueno|es buena|"
    r"es malo|es mala|es seguro|es segura|riesgos|dosis|instrucciones|tutorial|diferencia)\b")
#: Condiciones que el comprador quiere resolver (plegadas), además de las de ``USE_WORDS`` que no son partes del cuerpo
#: ni destinatarios: una sola aparece en la consulta y ya es una necesidad («manchas en la cara», «pulgas»).
CONDITION_WORDS = frozenset("""
adelgazar peso grasa abdominal barriga quemar quemador tonificar
dolor dolores inflamacion desinflamar hinchazon cansancio fatiga roncar ronca ronquidos insomnio
manchas mancha acne espinillas poros grasosa reseca resequedad arrugas ojeras papada flacidez estrias celulitis
cicatriz cicatrices quemadura quemaduras caida canas caspa frizz encrespado calvicie alopecia
halitosis sarro blanqueamiento sensibilidad caries olor olores sudor sudoracion hongos encarnadas callos juanetes
agrietados humedad moho plagas cucarachas zancudos mosquitos moscas ratones ratas hormigas pulgas garrapatas piojos
liendres chinches polillas comejen colicos gases estreñimiento estrenimiento diarrea reflujo gastritis acidez
hemorroides presion tension glucosa trigliceridos colesterol ansiedad estres depresion defensas gripa tos resfriado
alergia congestion sinusitis postura calambres varices circulacion retencion incontinencia menopausia
""".split()) | (USE_WORDS - frozenset("""
espalda cuello lumbar cervical rodilla rodillas tobillo tobillos postura embarazo embarazada embarazadas lactancia
acuario pecera mascota mascotas perro perros gato gatos
""".split()))
#: Destinatarios y partes del cuerpo: solo son necesidad detrás de «para» / «contra» («cojín para espalda»); sin eso
#: son parte del nombre del producto («cepillo alisador de cabello»).
TARGET_WORDS = frozenset("""
espalda cuello lumbar cervical rodilla rodillas tobillo tobillos muñeca hombro hombros pies pie piernas manos cara
rostro piel cabello pelo barba dientes encias uñas ojos labios abdomen cintura gluteos articulaciones musculos
embarazo embarazada embarazadas lactancia bebe bebes perro perros gato gatos mascota mascotas dormir
""".split())
_PARA_RE = re.compile(r"\b(para|contra)( el| la| los| las| mi| tu| su)? ([a-zñ]+)")
_WORD_RE = re.compile(r"[a-zñ0-9]+")


def classify(query: str | None) -> dict:
    """``{"class": …, "sub": …, "hits": [...]}`` de una consulta relacionada."""
    t = fold(query or "").strip()
    if not t:
        return {"class": "producto_marca", "sub": None, "hits": []}
    m = _PRICE_RE.search(t)
    if m:
        return {"class": "precio", "sub": None, "hits": [m.group(0)]}
    m = _BUY_RE.search(t)
    if m:
        return {"class": "compra", "sub": None, "hits": [m.group(0)]}
    m = _QUESTION_RE.search(t)
    if m:
        return {"class": "necesidad", "sub": "pregunta", "hits": [m.group(0).strip()]}
    hits = [w for w in _WORD_RE.findall(t) if w in CONDITION_WORDS]
    if hits:
        return {"class": "necesidad", "sub": "problema", "hits": hits}
    hits = [m.group(3) for m in _PARA_RE.finditer(t) if m.group(3) in TARGET_WORDS]
    if hits:
        return {"class": "necesidad", "sub": "uso", "hits": hits}
    return {"class": "producto_marca", "sub": None, "hits": []}


def classify_all(items: Iterable[Mapping]) -> list[dict]:
    """Copia de cada consulta relacionada con ``need`` = :func:`classify` de su texto."""
    out = []
    for it in items or ():
        c = classify(it.get("query"))
        out.append({**it, "need": c["class"], "need_sub": c["sub"], "need_hits": c["hits"]})
    return out


def needs_summary(rising: Iterable[Mapping], top: Iterable[Mapping] = ()) -> dict:
    """Conteo por clase de las consultas en ascenso y de las principales, y las necesidades en ascenso (texto)."""
    rising, top = list(rising or ()), list(top or ())
    return {
        "rising": dict(Counter(r.get("need") for r in rising if r.get("need"))),
        "top": dict(Counter(r.get("need") for r in top if r.get("need"))),
        "rising_needs": [r.get("query") for r in rising if r.get("need") == "necesidad"][:10],
        "top_needs": [r.get("query") for r in top if r.get("need") == "necesidad"][:10],
    }
