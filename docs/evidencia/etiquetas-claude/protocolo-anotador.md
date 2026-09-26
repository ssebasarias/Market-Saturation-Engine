# Protocolo de etiquetado de pares (anotador Claude, criterio de dropshipper)

Objetivo: decidir si dos listados de Dropi (de proveedores distintos) venden el MISMO producto, de modo que
contar proveedores por producto sea correcto. La pregunta operativa es: «si un dropshipper vende el listado A,
¿el listado B es un competidor directo con el mismo producto?».

## Etiquetas

- **SAME**: mismo producto físico (mismo diseño/modelo/forma/función), aunque cambie la marca de foto, el
  fondo, el texto del título, el precio o el idioma. Kits idénticos también son SAME.
- **VARIANT**: mismo producto en otra variante comercial que un comprador consideraría intercambiable:
  otro color, otra talla, otro pack de unidades (x1 vs x2) del mismo artículo, u otra **cantidad de un consumible**
  (30 ml vs 60 ml, 450 g vs 1 kg de la misma fórmula). Para contar proveedores, VARIANT cuenta como el mismo producto.
- **DIFFERENT**: productos distintos aunque compartan categoría, concepto o estilo de foto: otro modelo
  (reloj digital vs analógico), otro **tamaño de un bien duradero que cambia el uso** (olla 3 L vs 10 L, regleta
  60 cm vs 120 cm), combo vs
  componente suelto (set de 5 herramientas vs una herramienta), producto genérico vs específico (funda para
  iPhone 12 vs para Samsung), accesorio vs producto principal.
- **UNSURE**: las fotos no permiten decidir (imagen genérica, placeholder, foto borrosa) o el título contradice
  la foto y no hay más contexto.

## Reglas de decisión

1. **Las fotos mandan.** Compara forma, proporciones, detalles (botones, costuras, patrones, textos impresos,
   accesorios incluidos). Dos fotos del mismo render/estudio con el mismo ángulo son casi siempre SAME.
2. **El título ayuda a desempatar.** Medidas, capacidad, modelo, número de piezas, compatibilidad. Si las fotos
   parecen iguales pero el título indica una diferencia material de un bien duradero (olla 5 L vs 10 L; set de 12
   piezas vs 24), es DIFFERENT, salvo que sea una variante comercial (color/talla/pack) o la cantidad de un
   consumible (ml, g, unidades) → VARIANT (D-215; mismo criterio que `docs/etiquetas-claude.md`).
3. **Combo vs componente** es DIFFERENT (el título con «combo», «kit», «set», «+», «x2» frente a un solo
   artículo), salvo que ambos sean el mismo combo.
4. **Fotos genéricas** (logo del proveedor, «PRIVADO», imagen de catálogo compartida por muchos productos
   distintos) → UNSURE, no DIFFERENT.
5. **Mismo proveedor** no debería aparecer (la cola los excluye); si aparece, etiqueta igual pero anótalo.
6. **Confianza**: `alta` (fotos claramente iguales o claramente distintas), `media` (misma familia, diferencia
   basada en un detalle o en el título), `baja` (dudas razonables; considera UNSURE).

## Formato de salida (CSV, una fila por par)

`pair_id,pid_a,pid_b,label,confidence,reason`

- `label` ∈ {SAME, VARIANT, DIFFERENT, UNSURE}; `confidence` ∈ {alta, media, baja}.
- `reason`: ≤ 120 caracteres, en español, sin comas (usa punto y coma), qué detalle decidió: p. ej.
  «misma forma y botones; título B añade x2 unidades» → VARIANT.

## Errores típicos a evitar

- Confundir «misma categoría/estilo» con «mismo producto» (dos lámparas de luna de tamaños distintos).
- Etiquetar SAME por un título casi idéntico cuando las fotos muestran modelos distintos.
- Etiquetar DIFFERENT por el fondo de la foto o el color cuando el artículo es el mismo (→ VARIANT/SAME).
- Decidir con una sola foto cuando hay galería: mira todas las que haya.

## Convención D-370 (2026-09-26): original frente a réplica con la misma foto = DIFFERENT
Misma foto y caja, precio 4× o más y una pista de original/réplica (título «original», «1.1», «réplica»; proveedor «originales») → DIFFERENT, confianza media (baja si la única pista es el precio), razón «original vs réplica». Sin pista de réplica ni de paquete, misma foto = SAME aunque el precio difiera.
