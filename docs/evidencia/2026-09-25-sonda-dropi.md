# Evidencia · Sonda de búsqueda en Dropi con sesión real (MCP de Playwright) — 2026-09-25

- Sesión: navegador Edge del MCP de Playwright con login + 2FA hechos por el orquestador a las 08:19 (autorización
  del dueño de ese día; capturas en `raw_data/mcp-screenshots/`, no versionadas). Cuenta admin de DropTools (id 2).
- Método: navegación directa a `https://app.dropi.co/dashboard/search?search=<consulta>&search_type=simple`
  (misma petición `POST /api/products/v4/index` con `keywords`), espera de 6.5–8.5 s por consulta, extracción de las
  tarjetas visibles (título y proveedor) con `page.evaluate`. Una petición por consulta; ritmo humano.
- Consultas: títulos de los 12 primeros candidatos VERIFIED del build publicado `cv2.3` (todos con `n_suppliers = 1`
  y `n_listings = 1`, `p_low = 1.00`), en forma amplia (sin adjetivos) y estricta.

## Resultados (08:58)

| consulta | tarjetas | proveedores distintos | títulos devueltos |
|---|---:|---:|---|
| `control remoto smart tv curvo` (estricta) | 1 | 1 | Control Remoto Smart Tv Curvo (NATECH TIENDA ONLINE) |
| `control remoto smart tv` (amplia) | 4 | 1 | Control Remoto Smart Tv · … 4k 24199 Netflix · … Liso · … Curvo |
| `pin uñas` | 1 | 1 | Pin Unas |
| `cable auxiliar 3.5` | 1 | 1 | Cable Auxiliar 3.5mm Movisun Zca1 |
| `removedor de uñas` | 2 | 1 | Removedor De Unas Magico · Super Removedor De Unas |
| `billetera cuero castell` | 0 | 0 | — |
| `malla pajarito` | 0 | 0 | — |
| `zapato ortopedico versalles` | 0 | 0 | — |
| `esfero encauchetado` | 0 | 0 | — |

Nota: en esta corrida el nombre del proveedor se extrajo vacío en 7 de 8 consultas (la tarjeta lo pone en la
línea siguiente a «Provider:»); el conteo de proveedores se tomó del título+proveedor visibles y en las consultas
con varias tarjetas se verificó a mano en la captura. Se corrige el extractor en la siguiente sonda.

## Lectura

1. **La búsqueda «simple» de Dropi es por frase casi exacta y devuelve muy pocas tarjetas** (0–4): no sirve como
   censo de un concepto («todos los controles remotos para TV») y por tanto no puede sustituir al catálogo completo
   para medir saturación. Cuatro de las nueve consultas devolvieron 0 aunque el listado existía en mayo/junio: el
   listado fue retirado o el buscador no lo indexa; con el catálogo completo de hoy se podrá distinguir.
2. **Para los candidatos consultados, la sonda coincide con S = 1** (un solo proveedor con el mismo título), pero
   eso es lo esperable: son productos con un único listado en nuestra muestra de 26k, y la muestra cubre ≈ 11 % del
   catálogo real (≈ 239,000 productos, H-230). El «ganador» n.º 3 (control remoto) es un producto genérico y de
   bajo valor: `p_low = 1.00` con π ≈ 0.11 no dice nada sobre saturación real. Ver H-214.
3. La verificación externa útil no es la búsqueda por título sino el **censo del catálogo** (pasada `deep` en curso)
   más el emparejamiento visual: con el catálogo completo, «≤ 2 proveedores» se mide directamente.

## Comandos

- Sonda: `mcp__playwright__browser_run_code_unsafe` con `page.goto(...search?search=<q>&search_type=simple)` y
  extracción de tarjetas (`Provider:` → tarjeta que contiene «Precio proveedor»).
- Candidatos consultados: `SELECT … FROM winners_v2 w JOIN clusters_v2 c … WHERE w.build_version='cv2.3' AND
  w.is_candidate AND w.verification_status='VERIFIED' ORDER BY w.rank LIMIT 12` sobre `mse_dev`.
