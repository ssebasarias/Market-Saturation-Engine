# 04 · Estadística de saturación y criterio de "producto ganador"

> Revisión de literatura y práctica (septiembre 2026). Idioma: español; títulos de papers en su idioma original.
> Toda cita proviene de una página consultada o de un resultado de búsqueda; lo que no pude confirmar en la fuente se marca **(no verificado)**.
> Las cifras de las tablas "ejemplo" las calculé yo con los modelos descritos (pseudo-código incluido); no provienen de los papers.

## Notación

| Símbolo | Significado |
|---|---|
| `L` | listados totales del catálogo de Dropi (desconocido) |
| `n` | listados scrapeados; `π = n/L` fracción de muestreo |
| `S_c` | proveedores distintos **reales** que venden el concepto `c` en todo el catálogo |
| `k_c` | proveedores distintos del concepto `c` presentes en la muestra |
| `K̃_c` | proveedores que el pipeline **reporta** en el clúster (con errores de sobre/sub-fusión) |
| `f_i` | nº de conceptos observados con exactamente `i` proveedores (o `i` listados) en la muestra |
| Regla del dueño | ganador ⇔ `S_c ≤ 2`; saturado ⇔ `S_c ≥ 3` |

Contexto del repo: el seed tiene 3,000 productos; `droptools_db` tiene 25,958 productos y 3,574 proveedores (H-004). En el seed, `total_competitors` = 161 clústeres con 1, 57 con 2, 25 con 3… (H-002) y 2,317 de 3,000 productos quedaron fuera de todo clúster (H-003). Ese perfil (muchos `f_1`, pocos `f_2`) es exactamente la huella de **submuestreo + sub-fusión**.

---

## Resumen ejecutivo (recomendaciones ordenadas por impacto)

1. **Una muestra aleatoria no puede certificar un ganador; solo puede descartarlo.** Con `π ≈ 0.12`, un concepto visto con 1 proveedor tiene apenas 31–49 % de probabilidad posterior de tener realmente ≤ 2 (tabla §2.2). Un concepto con 10 proveedores reales, si aparece en la muestra, *parece* ganador el 86 % de las veces. → Diseño en **dos fases**: scrape amplio para *descubrir* candidatos + **sonda dirigida** (búsqueda en Dropi) para *certificarlos*.
2. **Asimetría fundamental:** observar `k ≥ 3` proveedores distintos prueba saturación (salvo sobre-fusión). La etiqueta incierta es "ganador", y la inflan dos errores que apuntan en la misma dirección: submuestreo y sub-fusión (fragmentación del concepto).
3. **Sustituir la regla binaria por `p_c = P(S_c ≤ 2 | datos)`**, calculada con un modelo binomial de adelgazamiento + prior Gamma-Poisson (Binomial Negativa) ajustado por empirical Bayes, idealmente con las sondas como "verdad".
4. **Publicar ganadores controlando la FDR bayesiana:** ordenar por `p_c` y tomar el mayor conjunto cuyo promedio de `(1 − p_c)` sea ≤ 10 %.
5. **Ordenar por cota conservadora** (cota superior creíble del 90 % de `S_c`, principio "sort by lower bound" de Evan Miller), no por el conteo puntual.
6. **Sondas de validación**: muestra estratificada de ~150–250 conceptos (sobre-muestreando candidatos a ganador), 2 consultas por concepto para estimar el *recall* de la búsqueda con Lincoln–Petersen/Chapman, y corrección de sesgo con *prediction-powered inference*.
7. **Medir la completitud del scrape** con la cobertura de Good–Turing (versión Chao–Shen) y detenerlo cuando `Ĉ ≥ 0.90`; reportar el nº de conceptos del catálogo con Chao1/Chao2 e IC log-normal.
8. **Estimar `L`** primero con el total que devuelva la API (si existe); si no, con captura–recaptura sobre `product_id` entre dos scrapes independientes (no requiere clustering, así que no hereda sus errores).
9. **Diseño muestral**: páginas aleatorias (o sistemáticas con arranque aleatorio) **estratificadas por categoría**; las primeras páginas de "más vendidos" se tratan como estrato censal aparte, nunca como muestra representativa.
10. **Propagar el error de clustering**: modelo `K̃ = Binom(K, ρ) + Poisson(λ)`, con `ρ` (recall) y `λ` (tasa de intrusos) estimados con B-cubed **a nivel proveedor**; Monte Carlo para obtener la confianza de cada bandera.
11. **Prueba de estabilidad**: un ganador solo se publica si se mantiene con umbrales de similitud `τ ± δ` y no tiene un clúster vecino a distancia `< δ` (sospecha de fragmento).
12. **Complementar el conteo** (Hill q=0) con: nº efectivo de proveedores `1/HHI` (Hill q=2) ponderado por stock vendido, brecha entre los dos precios mayoristas más bajos, velocidad de stock y tasa de entrada de nuevos proveedores.
13. **El umbral ≤ 2 tiene respaldo empírico**: Bresnahan & Reiss (1991) hallan que casi toda la variación en conducta competitiva ocurre con la entrada de la 2ª o 3ª firma; Baye, Morgan & Scholten (2004) miden que la brecha entre los dos precios más bajos cae de 23 % con 2 vendedores a 3.5 % con 17.
14. **Filtrar no-productos** ("envío prioritario", H-005) antes de contar: generan falsos saturados y contaminan clústeres.

---

## 1. Estimar lo no visto (conceptos del catálogo y proveedores por concepto)

### 1.1 Hallazgos

**Good–Turing y cobertura.** Good (1953), con ideas de Turing, mostró que la frecuencia muestral `r/N` es mala estimación cuando `r` es pequeño y que la probabilidad total de las especies *no vistas* se estima con los *singletons*: `P̂(no visto) ≈ f_1/n`. La **cobertura muestral** es su complemento, `Ĉ = 1 − f_1/n`. Chao & Jost (2012, *Ecology*) adoptan un estimador mejorado (Chao & Shen 2010) con menor error cuadrático:

```
Ĉ_n     = 1 − (f1/n) · [ (n−1)·f1 / ((n−1)·f1 + 2·f2) ]            (Chao–Jost ec. 4a)
Ĉ_{n+m} = 1 − (f1/n) · [ (n−1)·f1 / ((n−1)·f1 + 2·f2) ]^(m+1)      (ec. 9a, extrapolación)
```

Proponen usar la cobertura como **regla de parada** (cuando la muestra alcanza un valor predeterminado de cobertura, se detiene el muestreo) y citan como guía que los estimadores son razonables si `Ĉ ≥ 50 %` (Chao & Lee 1992). La deficiencia de cobertura tras `m` unidades extra decae ≈ `exp(−2·m·f2/(n·f1))`.

**Chao1 (abundancia).** Chao (1984, *Scand. J. Statist.* 11:265–270) derivó una **cota inferior** del nº de clases. Forma usada por Chao & Jost (ec. 8):

```
f̂0 = ((n−1)/n) · f1² / (2·f2)            si f2 > 0
f̂0 = ((n−1)/n) · f1·(f1−1) / (2·(f2+1))  si f2 = 0          Ŝ_Chao1 = S_obs + f̂0
```

**Chao2 (incidencia, `T` unidades muestrales, p.ej. páginas).** Chao & Colwell (2017, *SORT*) la revisan: con `Q1` = conceptos presentes en exactamente 1 unidad y `Q2` en exactamente 2,

```
Ŝ_Chao2 = S_obs + ((T−1)/T) · Q1² / (2·Q2)          (Q2 > 0)
Ŝ_Chao2 = S_obs + ((T−1)/T) · Q1·(Q1−1) / 2         (Q2 = 0)
var ≈ Q2·[ ½·A·(Q1/Q2)² + A²·(Q1/Q2)³ + ¼·A²·(Q1/Q2)⁴ ],   A = (T−1)/T
IC95 log-normal: [S_obs + D/R , S_obs + D·R],  D = Ŝ − S_obs,  R = exp{1.96·sqrt(ln(1 + var/D²))}
```

El IC log-normal garantiza que la cota inferior nunca quede por debajo de `S_obs`. **Supuestos**: población cerrada durante el muestreo; unidades independientes; el estimador es casi insesgado solo si las especies *raras* tienen probabilidades de detección parecidas; con heterogeneidad fuerte es una cota inferior. El mismo artículo da el esfuerzo adicional para alcanzar una fracción `g` de la riqueza estimada:

```
m_g ≈ ln[ 1 − (T/(T−1)) · (2·Q2/Q1²) · (g·Ŝ − S_obs) ] / ln[ 1 − 2·Q2/((T−1)·Q1 + 2·Q2) ]
```

**ACE** (Chao & Lee 1992, *JASA*): separa especies "raras" (≤ 10 individuos) y corrige por cobertura: `Ŝ_ACE = S_abund + S_rare/C_ace + (F1/C_ace)·γ̂²`, con `C_ace = 1 − F1/N_rare`. **Jackknife** (Burnham & Overton 1979, *Ecology*): combinaciones lineales de frecuencias de captura derivadas del jackknife generalizado; el de primer orden es `S_obs + f1·(T−1)/T`. Útiles como chequeo de robustez.

**Predicción de nuevos conceptos si ampliamos el scrape.** Good & Toulmin (1956): nuevos conceptos esperados al añadir `t·n` listados, `U_GT(t) = −Σ_i (−t)^i · f_i`, fiable solo para `t ≤ 1`. Efron & Thisted (1976) lo estabilizan (pesos `h_i = (−t)^{i+1}·P(X ≥ i)`, `X ~ Bin(k, 1/(1+t))`). Orlitsky, Suresh & Wu (2016, *PNAS*) prueban que un Good–Toulmin *suavizado* (truncación aleatoria) extrapola de forma óptima hasta `t ∝ log n`. Chao & Jost recomiendan extrapolar como máximo **hasta duplicar** la muestra cuando se quiere cuantificar diferencias.

**Captura–recaptura con dos scrapes.** Lincoln–Petersen `N̂ = n1·n2/m`; la versión de Chapman evita la divergencia con `m` pequeño: `N̂ = (n1+1)(n2+1)/(m+1) − 1`, `Var = (n1+1)(n2+1)(n1−m)(n2−m) / ((m+1)²(m+2))` (documentación del paquete `recapr`). Supuestos: población cerrada, misma probabilidad de captura para todos, independencia entre ocasiones, marcas (IDs) sin error. En la web, Lawrence & Giles (1998, *Science*) estimaron el tamaño de la web indexable con el solapamiento entre buscadores y advirtieron que la dependencia positiva entre motores infla el solapamiento → cota inferior. Lu & Li (2010, *Information Retrieval*) señalan que las consultas aleatorias **no** producen documentos aleatorios y que los métodos tradicionales subestiman el tamaño; Lu (2010, *Data & Knowledge Engineering*) describe el "ranking bias" de fuentes que devuelven solo top-k.

### 1.2 Aplicación a nuestro pipeline

Hay tres cantidades distintas y cada una tiene su herramienta:

| Cantidad | Herramienta | Por qué |
|---|---|---|
| `L` (listados en Dropi) | total de la API si existe; si no, Chapman sobre `product_id` de dos scrapes con órdenes/páginas independientes | IDs exactos ⇒ sin error de enlace |
| nº de conceptos del catálogo | Chao1 con "individuos" = pares (proveedor, concepto); o Chao2 con páginas como unidades | Chao2 es robusto a que un proveedor suba variantes consecutivas |
| proveedores por concepto `S_c` | **no** Chao1 por concepto (con `k ≤ 3` no hay `f1/f2` útiles) → modelo jerárquico de §2 | Se "presta fuerza" entre conceptos |

```python
def completitud(conteos):               # conteos = nº de proveedores distintos por concepto en la muestra
    n  = sum(conteos)
    f  = Counter(conteos)               # f[i] = nº de conceptos con i proveedores
    f1, f2 = f[1], f[2]
    C  = 1 - (f1/n) * ((n-1)*f1 / ((n-1)*f1 + 2*f2))
    f0 = ((n-1)/n) * (f1*f1/(2*f2) if f2 > 0 else f1*(f1-1)/2)
    nuevos_si_duplico = sum((-1)**(i+1) * fi for i, fi in f.items())       # U_GT(t=1)
    return dict(cobertura=C, conceptos_estimados=len(conteos) + f0, nuevos_si_duplico=nuevos_si_duplico)
# Regla: seguir scrapeando mientras cobertura < 0.90 o nuevos_si_duplico / len(conteos) > 5 %.
```

---

## 2. Ranking con incertidumbre

### 2.1 Hallazgos

- **N binomial desconocido.** Estimar `S` a partir de `k ~ Bin(S, π)` es el clásico problema del "binomial N"; Raftery (1988, *Biometrika*) propone un enfoque bayesiano jerárquico que da intervalos, predicción y decisiones, no solo un punto.
- **Empirical Bayes.** La fórmula de Robbins `E{θ|x} = (x+1)·f(x+1)/f(x)` estima el efecto de cada unidad usando la distribución de *todas*; con prior Gamma la marginal Poisson es Binomial Negativa (Efron & Hastie, *Computer Age Statistical Inference*, cap. 6, que además trata el "missing species problem"). Efron (2010, *Large-Scale Inference*) desarrolla la **FDR local**; Stephens (2017, *Biostatistics*) el enfoque `ashr` con prior unimodal.
- **Ordenar por cota, no por media.** Evan Miller (2009) recomienda ordenar por la cota inferior del intervalo de Wilson (1927): `(p̂ + z²/2n − z·sqrt((p̂(1−p̂) + z²/4n)/n)) / (1 + z²/n)`, para que ítems con pocas observaciones no superen a ítems bien medidos; en otro artículo aplica la misma idea con la cota de un intervalo creíble bayesiano aproximado.
- **Múltiples pruebas.** Benjamini & Hochberg (1995) controlan la proporción esperada de falsos descubrimientos; en versión bayesiana, `lfdr_c = 1 − p_c` y la FDR de un conjunto es el promedio de sus `lfdr`.

### 2.2 Modelo propuesto y lo que implica

Capa de muestreo: cada proveedor del concepto aparece en la muestra con probabilidad `π_c` (si tiene `m` listados del concepto: `1 − (1−π)^m`). Prior: `S_c = 1 + Y`, `Y ~ BinNeg(r, μ)` (mezcla Gamma-Poisson). Con prior Poisson(λ) puro, el adelgazamiento da `U = S − k ~ Poisson(λ(1−π))` **independiente de `k`**; al mezclar λ ~ Gamma(α, β) se obtiene `U | k ~ BinNeg` con media `(α + k)(1−π)/(β + π)`: **cuanto menor `π`, más proveedores ocultos se esperan por cada uno visto**.

Ejemplo (cálculo propio; prior `r = 1, μ = 2.5`):

| `π` | `k=1`: P(S≤2) · E[S] | `k=2`: P(S≤2) · E[S] |
|---|---|---|
| 0.03 (3k de 100k) | 0.23 · 5.5 | 0.03 · 8.8 |
| 0.115 (3k de 26k) | 0.31 · 4.4 | 0.05 · 7.2 |
| 0.50 | 0.71 · 2.1 | 0.27 · 3.7 |
| 0.90 (sonda casi censal) | 0.99 · 1.2 | 0.80 · 2.2 |

Con un prior más concentrado (`r = 0.5, μ = 1.5`) la columna `k=1` sube a 0.39 / 0.49 / 0.84 / 0.99, pero la conclusión no cambia. Visto desde el otro lado: con `π = 0.115`, un concepto con `S = 10` que aparece en la muestra muestra `k ≤ 2` el 86 % de las veces. Prueba frecuentista equivalente (H0: `S ≥ 3`, peor caso `S = 3`): con `k = 1` y `π = 0.115`, `p = P(k ≤ 1 | S=3) = 0.96`; ni siquiera con `π = 0.9` y `k = 2` se rechaza (`p = 0.27`). **Solo una enumeración casi completa del concepto certifica "≤ 2".**

### 2.3 Aplicación a nuestro pipeline

```python
def posterior_ganador(k, pi, r, mu, Smax=400):
    w = [nbinom_pmf(S - 1, r, mu) * binom_pmf(k, S, pi) for S in range(1, Smax)]
    Z = sum(w)
    p_gan = (w[0] + w[1]) / Z                                  # S ∈ {1, 2}
    U90   = cuantil_discreto(range(1, Smax), [x / Z for x in w], 0.90)
    return p_gan, U90

# Empirical Bayes: (r, mu) por máxima verosimilitud sobre los k observados, condicionando en k ≥ 1:
#   P(k | k≥1) = Σ_S prior(S)·Bin(k|S,π) / (1 − Σ_S prior(S)·(1−π)^S)
# Con π pequeño la prior está mal identificada → re-ajustarla con los S "verdaderos" de las sondas (§5),
# ponderados por 1/π_estrato.

def seleccionar_ganadores(conceptos, alfa=0.10):              # FDR bayesiana
    elegidos, suma_lfdr = [], 0.0
    for c in sorted(conceptos, key=lambda c: -c.p_gan):
        if (suma_lfdr + 1 - c.p_gan) / (len(elegidos) + 1) > alfa:
            break
        elegidos.append(c); suma_lfdr += 1 - c.p_gan
    return elegidos          # ranking visible: U90 ascendente, luego demanda descendente
```

---

## 3. Diseño muestral del scrape

### 3.1 Hallazgos

- **Horvitz–Thompson (1952, *JASA*)**: estimador insesgado de un total con probabilidades de inclusión desiguales, `T̂ = Σ y_i/π_i`. Es la corrección cuando la inclusión depende del tamaño: un concepto con `L_c` listados entra con `π_c = 1 − (1−π)^{L_c}` (muestreo sesgado por tamaño).
- **Muestreo adaptativo por conglomerados** (Thompson 1990, *JASA*): cuando una unidad cumple una condición se añade su vecindario, y existen estimadores insesgados de diseño (vía Rao-Blackwell). Es el marco formal de la "bola de nieve" vía búsqueda.
- **Muestrear a través de un buscador está sesgado**: Bar-Yossef & Gurevich (2008, *JACM*) obtienen muestras del índice de un buscador desde su interfaz pública con consultas aleatorias y *rejection sampling* con pesos. Thirumuruganathan, Zhang & Das (2012) describen la "barrera top-k" de bases web que solo devuelven los k primeros según un ranking propietario; Liu et al. (2014) estiman agregados (COUNT) en bases web **dinámicas** con presupuestos de consultas.
- **Sesgo de "más vendidos"**: Chen, Mislove & Wilson (2016, WWW) comparan sus best-sellers de Amazon con 2,158 productos aleatorios: los best-sellers muestran muchos más vendedores. Un scrape de las primeras páginas ordenadas por ventas sobre-representa conceptos saturados.

### 3.2 ¿Cuántos listados para estimar `S_c` con ±1 al 90 %?

Con `Ŝ = k/π`, `Var(Ŝ) = S(1−π)/π`. Exigir `1.645·sqrt(S(1−π)/π) ≤ 1` da:

```
π ≥ 2.706·S / (1 + 2.706·S)   →   S=1: 0.73 · S=2: 0.84 · S=3: 0.89 · S=5: 0.93 · S=10: 0.96
```

Es decir, **para el conteo por concepto hace falta un censo del concepto**, no una muestra del catálogo. El scrape aleatorio sirve para (a) descubrir conceptos, (b) estimar cantidades globales (cobertura, nº de conceptos, prior de §2) y (c) priorizar sondas.

### 3.3 Aplicación a nuestro pipeline

1. **Marco**: usar un orden estable (por id o fecha de creación); registrar `total` y tamaño de página si la API los expone (**no verificado** que Dropi lo haga).
2. **Estratos** = categorías, con asignación de Neyman (más páginas donde la varianza de `k` es mayor). Dentro de cada estrato, páginas **sistemáticas con arranque aleatorio** (cubre todo el rango temporal si el orden es por fecha).
3. **Estrato censal "top ventas"**: primeras P páginas de "más vendidos" completas y analizadas aparte (ahí está la demanda, pero no es representativo).
4. **Ventana corta y timestamps**: el catálogo cambia durante el scrape (Liu et al. 2014); deduplicar por `product_id` y registrar `last_seen_at`.
5. **Parada**: cobertura de §1 ≥ 0.90 en cada estrato.
6. **Segunda fase adaptativa**: para cada candidato, búsqueda dirigida (§5); pesos HT para cualquier estimación agregada que mezcle ambas fases.

---

## 4. Métricas de saturación y competencia

### 4.1 Economía y e-commerce

- **HHI** (DOJ): suma de las cuotas de mercado al cuadrado (en puntos porcentuales); 1,000–1,800 = moderadamente concentrado, > 1,800 = altamente concentrado (umbral bajado de 2,500 a 1,800 en las Merger Guidelines de 2023, según el análisis del CRS). Con cuotas iguales `HHI = 10,000/N`: 2 proveedores = 5,000; 5 ≈ 2,000. El criterio "≤ 2" es mucho más estricto que el antimonopolio, porque la pregunta es otra (espacio para un dropshipper nuevo), no poder de mercado.
- **Número efectivo de competidores**: `1/HHI` (cuotas en fracción) es el número de Hill de orden 2; el conteo simple es Hill de orden 0. Chao et al. (2014, *Ecological Monographs*) dan rarefacción/extrapolación e IC bootstrap para todos los órdenes, lo que permite reportar ambos con la maquinaria de §1.
- **Número de firmas y conducta**: Bresnahan & Reiss (1991, *JPE*): en mercados con ≤ 5 incumbentes, casi toda la variación en conducta competitiva ocurre con la entrada de la segunda o tercera firma; con 3–5 firmas, la siguiente apenas la cambia. Es el mejor argumento teórico para el umbral ≤ 2.
- **Dispersión de precios**: Baye, Morgan & Scholten (2004, *J. Industrial Economics*), 4 millones de precios diarios de más de 1,000 productos: la brecha entre los dos precios más bajos promedia 23 % con 2 firmas y 3.5 % con 17.
- **Marketplaces**: Chen et al. (2016) documentan que el 82 % de las ventas de Amazon pasa por la Buy Box, y que el precio más bajo y la Buy Box son más volátiles en productos con vendedores algorítmicos.

### 4.2 Herramientas de la industria

| Herramienta | Señales que declara | Nota |
|---|---|---|
| Minea | "saturation score" objetivo 70–85; evitar > 90 si los anuncios llevan > 30 días; markup ≥ 3×; cuántos vendedores están activos | Los rangos "0–5 / 8–15 / >25 anunciantes" aparecieron solo en un snippet de búsqueda y **no** están en las páginas consultadas → **no verificado** |
| PiPiADS | impresiones, likes/comentarios/shares, días del anuncio, fecha | sin umbrales numéricos publicados |
| Dropispy | filtros por reacciones; pestaña "Shops" (tiendas que venden el producto) | sin umbrales |
| Sell The Trend (NEXUS) | cuántas tiendas venden el producto, volumen y crecimiento de pedidos, margen, "saturation score" | metodología del score no pública |
| Dropdata (sobre Dropi) | ventas 7 días; tendencia 14–30 días ascendente; proveedores "pocos y creciendo" vs "cientos estancados"; margen ≥ 2.5×; stock que rota | guía de terceros, no de Dropi |
| Dropi | "más de 200 mil vendedores" (blog de Dropi); catálogo de ">160,000 productos" | la cifra de 160k viene de un snippet → **no verificado** |

Implicación: las herramientas miden sobre todo **competencia de dropshippers** (anuncios, tiendas). El nº de proveedores es una variable *de oferta* que sirve de proxy: con 200k+ vendedores en Dropi, un concepto con 1 proveedor puede estar igualmente saturado de anunciantes.

### 4.3 Señales calculables con nuestros datos

| Señal | Fuente en el esquema | Fórmula |
|---|---|---|
| Conteo de proveedores (Hill q=0) | clúster + `supplier` | §2 (`p_gan`, `U90`) |
| Proveedores efectivos (Hill q=2) | Δ`stock_qty` por proveedor | `1/Σ s_j²`, `s_j` = unidades vendidas por j / total del concepto |
| Velocidad de venta | snapshots de `stock_qty` | suma de caídas de stock por día (ignorar subidas = reposición) |
| Brecha de precios | `sale_price` por proveedor | `(p(2) − p(1))/p(1)` y coeficiente de variación |
| Margen | `suggested_price`, `sale_price`, `profit_margin` | `suggested/sale` |
| Tasa de entrada | `created_at` del primer listado de cada proveedor en el concepto | proveedores nuevos / 30 días |
| Catálogo del proveedor | nº de productos por `supplier` | generalista vs especialista |

**Aplicación**: `oportunidad_c = p_gan_c × P(demanda_c) × margen_c`, con `P(demanda)` basada en la velocidad de stock y `p_gan` de §2/§6; mostrar `1/HHI` y la tasa de entrada como contexto ("pocos y creciendo" = alerta temprana de saturación).

---

## 5. Validación contra la búsqueda de Dropi (sonda de verdad)

### 5.1 Hallazgos

- **Re-emparejamiento en submuestra**: Ding & Fienberg (1994, *Survey Methodology*) corrigen la estimación de sistemas duales estimando las tasas de error de enlace en una submuestra re-emparejada de alta calidad y reinyectándolas en el estimador; Di Consiglio & Tuoto (2015, *J. Official Statistics*) relajan sus condiciones.
- **Prediction-powered inference** (Angelopoulos et al. 2023, *Science*): intervalos válidos combinando muchas predicciones de un modelo con pocas etiquetas de oro, sin supuestos sobre el modelo; mejores predicciones dan intervalos más estrechos. Para una media: `θ̂_PP = media_todos(f̂) − media_sonda(f̂ − y)`.
- **Recall de la búsqueda**: Lawrence & Giles (1998) y Lu (2010) muestran que el solapamiento entre consultas dependientes subestima el total; la barrera top-k obliga a paginar o reformular.

### 5.2 Diseño de la sonda

1. **Muestreo de conceptos** estratificado por `k` observado (1, 2, 3–5, ≥ 6) × categoría, sobre-muestreando `k ≤ 2`. Tamaño: para estimar la precisión de la bandera "ganador" con ±0.10 al 90 %, `n ≈ 2.706·0.25/0.01 ≈ 68` por estrato (±0.05 → 271). Total razonable: 150–250 sondas.
2. **Consultas**: dos consultas independientes por concepto (A: palabras clave del título normalizado; B: nombre canónico generado por el LLM con otra formulación). Paginar hasta que los resultados dejen de ser relevantes.
3. **Etiquetado**: cada resultado se marca "mismo producto / no" (árbitro LLM + auditoría humana de ~20 %). Resultado: conjuntos de proveedores `T_c^A`, `T_c^B`.
4. **Recall de la sonda** por Chapman con `n1 = |T^A|`, `n2 = |T^B|`, `m = |T^A ∩ T^B|`; agrupar entre conceptos para estabilizar (`r̂_A = Σm / Σn2`). Si ambas consultas comparten palabras, el resultado es cota inferior.
5. **Métricas del pipeline** (a nivel proveedor, restringidas a lo que sí scrapeamos para separar errores):
   - precisión `P_c = |K̃_c ∩ T_c| / |K̃_c|` (sobre-fusión);
   - recall de clustering `R_c = |K̃_c ∩ T_c| / |T_c ∩ muestra|` (sub-fusión);
   - pérdida por muestreo `|T_c \ muestra| / |T_c|` (debería rondar `1 − π`);
   - matriz de confusión de la bandera ganador (pipeline vs sonda), ponderada por `1/π_estrato`.
6. **Calibración**: regresión Binomial Negativa `|T_c| ~ log K̃_c + tamaño_clúster + similitud_media_intra + categoría`, o calibración isotónica de `p_gan`; aplicar a todos los conceptos y reportar agregados (p.ej. % de ganadores del catálogo) con PPI.

```python
for c in muestra_sondas:
    TA = proveedores_mismo_producto(buscar(q_titulo(c)))
    TB = proveedores_mismo_producto(buscar(q_canonico(c)))
    T  = TA | TB
    registrar(c, P=len(c.prov & T) / len(c.prov),
                 R=len(c.prov & T) / max(1, len(T & proveedores_en_muestra)),
                 chapman=(len(TA) + 1) * (len(TB) + 1) / (len(TA & TB) + 1) - 1)
modelo = ajustar_binneg(verdad=len(T), features=features(c))                # corrección de sesgo
pct_ganadores = ppi_media(pred_todos=[modelo.p_gan(c) for c in todos],
                          pred_sonda=[modelo.p_gan(c) for c in sondas],
                          y_sonda=[len(T_c) <= 2 for c in sondas])
```

---

## 6. Sensibilidad del "ganador" al error de clustering

### 6.1 Hallazgos

- **B-cubed** (Bagga & Baldwin 1998): precisión y recall por ítem, promediados. Para el ítem `i` con clúster predicho `C(i)` y clase real `L(i)`: `P_i = |C(i)∩L(i)|/|C(i)|`, `R_i = |C(i)∩L(i)|/|L(i)|`. Amigó et al. (2009, *Information Retrieval*) muestran que es la única familia de métricas analizada que satisface todas sus restricciones formales.
- **Los errores de enlace sesgan la captura–recaptura**: falsos positivos (unir registros de individuos distintos) y falsos negativos (no unir los del mismo) sesgan Petersen (Dasylva, Goussanou & Nambeu 2024); Tancredi & Liseo (2011, *Annals of Applied Statistics*) propagan conjuntamente la incertidumbre del enlace y del tamaño poblacional en un modelo bayesiano jerárquico.
- **Errores de identidad de especie**: Yen & Chiu (2020) muestran que reducen la exactitud de `S_obs`, singletons y doubletons, y corrigen estimando la tasa de error y ajustando esas frecuencias antes de aplicar los estimadores.
- **Estabilidad**: von Luxburg (2010) revisa la elección de parámetros de clustering por estabilidad de la solución.

### 6.2 Modelo de error

Sea `K` el nº real de proveedores del concepto dentro de la muestra.

```
K̃ = Binom(K, ρ) + Poisson(λ)
ρ = recall de proveedor (sub-fusión)     → desinfla el conteo → FALSOS GANADORES
λ = intrusos esperados (sobre-fusión)    → infla el conteo    → ganadores perdidos
```

La sub-fusión es peor de lo que parece: los proveedores perdidos no desaparecen, **forman fragmentos** de 1–2 proveedores que a su vez parecen ganadores. Por eso H-003 (2,317 productos sin clúster) es una fábrica de falsos ganadores.

Estimación: `ρ̂` = recall B-cubed medio y `λ̂ ≈ K̃·(1 − P̄_B³)` por tamaño de clúster, ambos **a nivel proveedor** (colapsar los listados de un mismo proveedor en un solo ítem, porque la regla cuenta proveedores). Fuentes: pares anotados del módulo de evaluación del repo (`sample_eval_pairs`, `eval_annotation_io`) y las sondas de §5.

### 6.3 Aplicación: confianza por bandera (Monte Carlo)

```python
def confianza_ganador(K_tilde, pi, prior, ev, N=4000):
    hits = 0
    for _ in range(N):
        rho = beta(ev.tp_prov + 1, ev.fn_prov + 1)                  # incertidumbre del recall
        lam = gamma(ev.intrusos + 0.5, 1 / (ev.clusters + 1e-9))     # incertidumbre de intrusos
        K   = muestrear_K_dado_Ktilde(K_tilde, rho, lam, prior)      # invertir Binom(K,ρ)+Poisson(λ) por Bayes
        S   = K + muestrear_ocultos(prior, k=K, pi=pi)               # capa de muestreo (§2)
        hits += (S <= 2)
    return hits / N

def ganador_estable(c):
    return all(es_ganador(c, umbral) for umbral in (tau - delta, tau, tau + delta)) \
           and distancia_al_cluster_vecino(c) >= delta               # si no: posible fragmento → sonda
```

Bandera final = `confianza_ganador ≥ 0.9` **y** `ganador_estable`; todo lo demás pasa a la cola de sondas ordenada por `P(demanda) × confianza`.

---

## Limitaciones y afirmaciones no verificadas

- No verifiqué qué campos expone la API de Dropi (total de resultados, ventas, orden estable); las recomendaciones de §3 son condicionales.
- Umbrales de anunciantes de Minea (0–5 / 8–15 / >25) y catálogo de 160k de Dropi: **no verificados**.
- Chapman (1951), Ding & Fienberg (1994) y Chao & Shen (2010) no se leyeron en original; se citan a través de fuentes secundarias consultadas (documentación de `recapr`, Di Consiglio & Tuoto 2015, Chao & Jost 2012).
- Los ejemplos numéricos de §2.2 y §3.2 son cálculos propios con priors ilustrativos; deben re-ajustarse con los datos de las sondas.

---

## Bibliografía

| Título | Autores | Año | URL |
|---|---|---|---|
| The Population Frequencies of Species and the Estimation of Population Parameters | I. J. Good | 1953 | https://academic.oup.com/biomet/article-abstract/40/3-4/237/195998 |
| The Number of New Species, and the Increase in Population Coverage, when a Sample is Increased | I. J. Good, G. H. Toulmin | 1956 | https://academic.oup.com/biomet/article-abstract/43/1-2/45/334874 |
| Estimating the number of unseen species: How many words did Shakespeare know? | B. Efron, R. Thisted | 1976 | https://academic.oup.com/biomet/article-abstract/63/3/435/270845 |
| Nonparametric estimation of the number of classes in a population (Scand. J. Statist. 11:265–270) | A. Chao | 1984 | https://sites.google.com/view/chao-lab-website/publication |
| Estimating the Number of Classes via Sample Coverage | A. Chao, S.-M. Lee | 1992 | https://www.tandfonline.com/doi/abs/10.1080/01621459.1992.10475194 |
| Robust Estimation of Population Size When Capture Probabilities Vary Among Animals | K. P. Burnham, W. S. Overton | 1979 | https://esajournals.onlinelibrary.wiley.com/doi/10.2307/1936861 |
| Coverage-based rarefaction and extrapolation: standardizing samples by completeness rather than size | A. Chao, L. Jost | 2012 | https://esajournals.onlinelibrary.wiley.com/doi/abs/10.1890/11-1952.1 |
| Rarefaction and extrapolation with Hill numbers: a framework for sampling and estimation in species diversity studies | A. Chao, N. J. Gotelli, T. C. Hsieh, E. L. Sander, K. H. Ma, R. K. Colwell, A. M. Ellison | 2014 | https://esajournals.onlinelibrary.wiley.com/doi/10.1890/13-0133.1 |
| Thirty years of progeny from Chao's inequality: Estimating and comparing richness with incidence data and incomplete sampling | A. Chao, R. K. Colwell | 2017 | https://www.idescat.cat/sort/sort411/41.1.1.chao-colwell.pdf |
| Optimal prediction of the number of unseen species | A. Orlitsky, A. T. Suresh, Y. Wu | 2016 | https://www.pnas.org/doi/10.1073/pnas.1607774113 |
| Estimating the number of unseen species: A bird in the hand is worth log n in the bush (preprint) | A. Orlitsky, A. T. Suresh, Y. Wu | 2015 | https://arxiv.org/abs/1511.07428 |
| Unseen species problem (fórmulas GT / ET / SGT) | Wikipedia | — | https://en.wikipedia.org/wiki/Unseen_species_problem |
| Inference for the binomial N parameter: A hierarchical Bayes approach | A. E. Raftery | 1988 | https://academic.oup.com/biomet/article-abstract/75/2/223/292877 |
| Computer Age Statistical Inference, cap. 6 "Empirical Bayes" (borrador) | B. Efron, T. Hastie | 2014 (libro 2016) | https://efron.ckirby.su.domains/other/CASI_Chap6_Nov2014.pdf |
| Large-Scale Inference: Empirical Bayes Methods for Estimation, Testing, and Prediction | B. Efron | 2010 | https://www.cambridge.org/core/books/abs/largescale-inference/contents/7E866460BD3DD85A266ACD167727500E |
| False discovery rates: a new deal | M. Stephens | 2017 | https://academic.oup.com/biostatistics/article/18/2/275/2557030 |
| Controlling the False Discovery Rate: A Practical and Powerful Approach to Multiple Testing | Y. Benjamini, Y. Hochberg | 1995 | https://rss.onlinelibrary.wiley.com/doi/10.1111/j.2517-6161.1995.tb02031.x |
| Probable Inference, the Law of Succession, and Statistical Inference | E. B. Wilson | 1927 | https://www.tandfonline.com/doi/abs/10.1080/01621459.1927.10502953 |
| How Not To Sort By Average Rating | E. Miller | 2009 | https://www.evanmiller.org/how-not-to-sort-by-average-rating.html |
| Ranking Items With Star Ratings: An Approximate Bayesian Approach | E. Miller | s.f. | https://www.evanmiller.org/ranking-items-with-star-ratings.html |
| A Generalization of Sampling Without Replacement From a Finite Universe | D. G. Horvitz, D. J. Thompson | 1952 | https://www.tandfonline.com/doi/abs/10.1080/01621459.1952.10483446 |
| Adaptive Cluster Sampling | S. K. Thompson | 1990 | https://www.tandfonline.com/doi/abs/10.1080/01621459.1990.10474975 |
| Searching the World Wide Web | S. Lawrence, C. L. Giles | 1998 | https://pubmed.ncbi.nlm.nih.gov/9525866/ |
| Random sampling from a search engine's index | Z. Bar-Yossef, M. Gurevich | 2008 | https://research.google.com/pubs/archive/35211.pdf |
| Estimating deep web data source size by capture–recapture method | J. Lu, D. Li | 2010 | https://link.springer.com/article/10.1007/s10791-009-9107-y |
| Ranking bias in deep web size estimation using capture recapture method | J. Lu | 2010 | https://www.sciencedirect.com/science/article/abs/pii/S0169023X10000479 |
| Digging Deeper into Deep Web Databases by Breaking Through the Top-k Barrier | S. Thirumuruganathan, N. Zhang, G. Das | 2012 | https://arxiv.org/abs/1208.3876 |
| Aggregate Estimation Over Dynamic Hidden Web Databases | W. Liu, S. Thirumuruganathan, N. Zhang, G. Das | 2014 | https://arxiv.org/abs/1403.2763 |
| Chapman Estimator (documentación del paquete `recapr`) | — | — | https://search.r-project.org/CRAN/refmans/recapr/html/NChapman.html |
| Entry and Competition in Concentrated Markets | T. F. Bresnahan, P. C. Reiss | 1991 | https://www.journals.uchicago.edu/doi/abs/10.1086/261786 |
| Price Dispersion in the Small and in the Large: Evidence from an Internet Price Comparison Site | M. R. Baye, J. Morgan, P. Scholten | 2004 | https://onlinelibrary.wiley.com/doi/abs/10.1111/j.0022-1821.2004.00236.x |
| An Empirical Analysis of Algorithmic Pricing on Amazon Marketplace | L. Chen, A. Mislove, C. Wilson | 2016 | https://mislove.org/publications/Amazon-WWW.pdf |
| Herfindahl-Hirschman Index | U.S. Department of Justice | — | https://www.justice.gov/atr/herfindahl-hirschman-index |
| The 2023 Merger Guidelines: Analysis and Issues for Congress | Congressional Research Service | 2023 | https://www.congress.gov/crs-product/LSB11138 |
| Algorithms for Scoring Coreference Chains | A. Bagga, B. Baldwin | 1998 | https://www.semanticscholar.org/paper/Algorithms-for-Scoring-Coreference-Chains-Bagga-Baldwin/4b512f10838e05f5b2eee94bfbd20f3d9c4ecb9b |
| A comparison of extrinsic clustering evaluation metrics based on formal constraints | E. Amigó, J. Gonzalo, J. Artiles, F. Verdejo | 2009 | https://dl.acm.org/doi/abs/10.1007/s10791-009-9106-z |
| Coverage Evaluation on Probabilistically Linked Data (cita a Ding & Fienberg 1994) | L. Di Consiglio, T. Tuoto | 2015 | https://journals.sagepub.com/doi/10.1515/jos-2015-0025 |
| Models of linkage error for capture-recapture estimation without clerical reviews | A. Dasylva, A. Goussanou, C.-O. Nambeu | 2024 | https://arxiv.org/abs/2403.11438 |
| A hierarchical Bayesian approach to record linkage and population size problems | A. Tancredi, B. Liseo | 2011 | https://arxiv.org/abs/1011.2649 |
| Richness estimation with species identity error | J.-H. Yen, C.-H. Chiu | 2020 | https://arxiv.org/abs/2012.07485 |
| Clustering Stability: An Overview | U. von Luxburg | 2010 | https://www.nowpublishers.com/article/Details/MAL-008 |
| Prediction-powered inference | A. N. Angelopoulos, S. Bates, C. Fannjiang, M. I. Jordan, T. Zrnic | 2023 | https://www.science.org/doi/10.1126/science.adi6000 |
| Find dropshipping products / Winning dropshipping products | Minea | 2026 | https://www.minea.com/dropshipping-winning-products/find-dropshipping-products |
| Dropshipping product research (NEXUS) | Sell The Trend | 2026 | https://www.sellthetrend.com/dropshipping-product-research |
| Best winning dropshipping products & ad spy tool | PiPiADS | 2026 | https://www.pipiads.com/dropshipping-business |
| How to use Dropispy for your product search | Dropispy | s.f. | https://dropispy.com/how-to-use-dropispy-for-your-product-search/ |
| Productos ganadores en Dropi: guía definitiva | Dropdata | s.f. | https://www.dropdata.app/blog/productos-ganadores-dropi-guia-definitiva |
| Las mejores plataformas de dropshipping en Colombia | Dropi (blog) | 2026 | https://dropi.co/blog/las-mejores-plataformas-de-dropshipping-en-colombia/ |
