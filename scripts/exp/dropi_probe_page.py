"""Genera la página «Verificación en Dropi» (HTML autocontenido) con las sondas del 2026-09-28.

Los veredictos son del orquestador, leídos a mano de las sondas (docs/evidencia/sonda-dropi-28/lote*.json y
resumen-por-candidato.md); este script solo junta foto, proveedor, costo y demanda desde mse_dev.

Uso: PYTHONPATH=scripts/exp py scripts/exp/dropi_probe_page.py --out <scratchpad>/verificacion-dropi.html
"""
import argparse
import base64
import html
import io
import os

import psycopg
from PIL import Image

from dropi_probe_compare import env

IMG_DIR = ".playwright-mcp/img"

# (pid, nota) — únicos confirmados: nombre con 1 identidad en «Clásica» y ninguna otra identidad con el mismo
# producto entre los 20 más parecidos por foto.
CUIDADO = [
    (256322, "2 cuentas de Unmerco = 1 proveedor. El concepto «potenciador masculino» sí está concurrido (17 en IA)."),
    (2137858, "Solo VITAL MAGIC. «umex» por nombre solo trae Redumex (otro producto)."),
    (2222301, "Único sérum NAD+ en la búsqueda IA; el resto son sérums de niacinamida."),
    (1891878, "Una sola publicación con ese nombre; la foto no trae otra igual."),
    (2023726, "Único con esa marca; hay 2 sprays de magnesio parecidos (marketing globall, ADMA)."),
    (2098795, "Solo ADMA."),
    (2151741, "Solo PAMPERSSHOP."),
    (973647, "Solo Commpralo."),
    (1084719, "4 presentaciones, todas de Elite Dropshipping."),
    (2103724, "Solo DiazNaturals."),
    (2217542, "Otros venden guanábana en gotas o bitters, no en gomitas."),
    (1744080, "Marca propia de Mundo Tendencias / Serum 10."),
]
GADGETS = [
    (1944096, "Único filtro de acuario en la búsqueda IA (los demás son filtros de agua o licuadora)."),
    (932016, "Único con ese nombre; hay otros lectores (5 proveedores) de modelos distintos."),
    (1929226, "Solo Impulsa; los «4 en 1 retráctiles» de carro son otro producto."),
    (2054923, "Solo Versus shop; la foto no trae otro igual."),
    (1671237, "ALUCASA con 2 cuentas = 1 proveedor."),
    (1723556, "El «dispensador automático» de Pitawa es otro producto."),
    (1342992, "Solo Zococio (ojo: stock 1)."),
    (2004308, "Solo Impulsa; parecido: Iron Seal de GOLDBOX."),
    (618148, "Solo Tienda Caprishop's."),
    (2039946, "Una sola publicación."),
]
# Único el modelo o la marca, pero el tipo de producto está lleno de proveedores.
MODELO_UNICO = [
    (2032959, "ventilador de mano: 15 proveedores en IA"),
    (2095923, "reloj inteligente: 16 en IA"),
    (2089650, "lonchera: 20 en IA"),
    (535357, "set de cepillos de limpieza: 18 en IA"),
    (1920162, "cebo para cucarachas: 20 en IA"),
    (1085004, "magnesio + ashwagandha: al menos 6 proveedores con el mismo combo en IA (corregido 17:30)"),
]
# Héroes rescatados de la cola «posibles héroes escondidos» (D-555): 1 proveedor, concepto concurrido, uso único.
RESCATADOS = [
    (494596, "Spray para el inodoro antes de usarlo: en IA solo salen cepillos, limpiadores y protectores; nadie más vende este uso. El concepto «eliminador de olor» (13) lo enterraba."),
    (1829898, "Moldeador de brazos: en IA el único con ese uso es CREACIONES JQ; los demás chalecos son de torso. El concepto «chaleco moldeador» (7) lo enterraba."),
    (1924860, "Probable: 2.000 uds en inventario privado y la IA no trae otro amuleto de pájaro macuaco (tampoco trajo el propio: sin concluir)."),
]
# Corregidos por las etiquetas b10 (30 sep, H-595): el mismo artículo aparece en otra identidad (foto o IA).
CORREGIDOS = [
    (1920577, "cortador de cerámica: el mismo cortador en 3 proveedores más (Stockeado, Unimarket, JUSBUNNY)"),
    (1871450, "vaso snack dúo: el mismo vaso en Todo Novedad Centro"),
    (1562046, "esqueleto armable: el mismo modelo anatómico en CALISHOP"),
    (2208962, "tiras colorantes: las mismas hojas para ropa negra en otra caja (Savel)"),
    (2181660, "Colla Smile: variante del mismo polvo (Colla Gum de FOLICOIL)"),
]
# Falsos únicos: el sistema los daba con 1 proveedor y Dropi muestra el mismo producto en varios.
SATURADOS = [
    (1306883, 42, "proyector astronauta"), (1478125, 33, "mini shave"), (2135468, 29, "bolso manos libres"),
    (1867478, 28, "truly"), (1453186, 31, "tapete antideslizante"), (2050496, 24, "medias termicas"),
    (1919232, 21, "vacumterapia"), (2125196, 21, "ultrapods"), (313938, 14, "mata cucarachas"),
    (1862306, 13, "mini joyero"), (2146601, 9, "rainbow light"), (2130096, 7, "chao canas"),
    (2074881, 6, "ceelike"), (448688, 6, "barra magnética para cuchillos (IA)"), (1642464, 5, "love bombed"),
    (2098020, 5, "brasier reafirmante sin varilla (IA)"), (2196198, 5, "henna para cejas"),
    (2240702, 4, "extractor de golpes"), (2053992, 4, "shampoo en barra"),
]


def thumb(pid, size=360):
    path = os.path.join(IMG_DIR, f"{pid}.jpg")
    if not os.path.exists(path):
        return ""
    im = Image.open(path).convert("RGB")
    im.thumbnail((size, size))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=78)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def fetch(pids):
    e = env()
    conn = psycopg.connect(host=e.get("POSTGRES_HOST", "localhost"), port=e.get("POSTGRES_PORT", "5434"),
                           dbname=e.get("POSTGRES_DB", "mse_dev"), user=e.get("POSTGRES_USER"),
                           password=e.get("POSTGRES_PASSWORD"), options="-c default_transaction_read_only=on")
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT p.product_id, p.title, p.sale_price, p.category_primary,
                   coalesce(nullif(s.store_name, ''), s.name) AS proveedor,
                   (SELECT array[max(w.demand_units), max(w.demand_users)] FROM cluster_membership_v2 m
                      JOIN winners_v2 w ON w.cluster_id = m.cluster_id AND w.build_version = m.build_version
                     WHERE m.product_id = p.product_id AND m.build_version IN ('cv2.7', 'cv2.8')) AS demanda
            FROM products p LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id
            WHERE p.product_id = ANY(%s)
            """, (list(pids),))
        return {r[0]: r[1:] for r in cur.fetchall()}


def money(v):
    return "—" if v is None else "$" + f"{int(round(float(v))):,}".replace(",", ".")


def card(pid, note, data):
    title, cost, cat, sup, dem = data.get(pid, ("?", None, None, "?", None))
    img = thumb(pid)
    units, users = (dem or [None, None])
    dem_txt = (f"{int(units):,} uds en inventario privado ({int(users)} dropshipper{"s" if int(users) != 1 else ""})".replace(",", ".")
               if units else "sin inventario privado visto")
    return f"""
    <article class="card">
      <div class="ph">{f'<img src="{img}" alt="{html.escape(title)}" loading="lazy">' if img else ''}</div>
      <div class="body">
        <p class="cat">{html.escape(cat or 'Sin categoría')} · <span class="pid">#{pid}</span></p>
        <h3>{html.escape(title.strip().title() if title.isupper() else title.strip())}</h3>
        <dl>
          <div><dt>Proveedor</dt><dd>{html.escape(sup or '?')}</dd></div>
          <div><dt>Costo</dt><dd class="num">{money(cost)}</dd></div>
          <div><dt>Demanda</dt><dd>{html.escape(dem_txt)}</dd></div>
        </dl>
        <p class="note"><span class="chip ok">1 proveedor en Dropi</span> {html.escape(note)}</p>
      </div>
    </article>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    pids = [p for p, _ in CUIDADO + GADGETS + RESCATADOS] + [p for p, _ in MODELO_UNICO] + [p for p, _ in CORREGIDOS] + [p for p, *_ in SATURADOS]
    data = fetch(pids)
    tpl = open(os.path.join(os.path.dirname(__file__), "dropi_probe_page.tpl.html"), encoding="utf-8").read()

    def small(pid, right):
        title, cost, cat, sup, dem = data.get(pid, ("?", None, None, "?", None))
        img = thumb(pid, 160)
        return (f'<li><img src="{img}" alt=""><div><strong>{html.escape(title.strip()[:48])}</strong>'
                f'<span>{html.escape(sup or "?")} · {money(cost)}</span></div><em>{right}</em></li>')

    out = tpl.replace("{{CUIDADO}}", "".join(card(p, n, data) for p, n in CUIDADO))
    out = out.replace("{{RESCATADOS}}", "".join(card(p, n, data) for p, n in RESCATADOS))
    out = out.replace("{{GADGETS}}", "".join(card(p, n, data) for p, n in GADGETS))
    out = out.replace("{{CORREGIDOS}}", "".join(small(p, html.escape(n)) for p, n in CORREGIDOS))
    out = out.replace("{{MODELO}}", "".join(small(p, html.escape(n)) for p, n in MODELO_UNICO))
    out = out.replace("{{SATURADOS}}", "".join(
        small(p, f'<b class="num">{k}</b> proveedores<br><small>«{html.escape(q)}»</small>') for p, k, q in SATURADOS))
    open(a.out, "w", encoding="utf-8").write(out)
    print("ok", a.out, round(len(out) / 1024), "KB")


if __name__ == "__main__":
    main()
