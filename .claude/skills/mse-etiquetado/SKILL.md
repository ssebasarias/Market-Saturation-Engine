---
name: mse-etiquetado
description: Úsala para producir etiquetas de pares de listados (SAME / VARIANT / DIFFERENT / UNSURE) con criterio de dropshipper en MSE - exportar un lote de las colas de revisión, repartirlo entre anotadores en paralelo con el protocolo, unir y validar sus CSV, importarlos como fuente CLAUDE, hacer el control de calidad del orquestador y escribir el informe de acuerdo. También para saber cómo entran esas etiquetas en builds, scorer y ganadores.
---

# Etiquetado de pares (fuente `CLAUDE`)

Documentos que mandan: [`docs/etiquetas-claude.md`](../../../docs/etiquetas-claude.md) (flujo, formatos,
precedencia) y [`protocolo-anotador.md`](../../../docs/evidencia/etiquetas-claude/protocolo-anotador.md) (criterio).
Decisiones: D-181 (adopta D-190…D-194: fuente `CLAUDE`, HUMAN > CLAUDE, lotes sin señales, criterio de retirada),
D-182 (programa de anotación y control de calidad), D-215 (capacidad: consumible → VARIANT, bien duradero →
DIFFERENT). Hechos: 900 etiquetas CLAUDE (lotes `b01`, `b02` sobre `cv2.3`; `b03` sobre `cv2.5`), 0 HUMAN a las
22:15 del 2026-09-25 (SQL).

Pregunta del anotador: **¿un cliente que compra A recibe el mismo artículo que si compra B?** Las fotos mandan, el
título desempata; combo ≠ componente; fotos genéricas → UNSURE; el anotador **no ve** `signals`, `context`, veredictos
del juez ni `p_same` (D-193).

## 1. Exportar un lote (desde el checkout principal)

```bash
cd C:/Users/guerr/Documents/market-saturation-engine
py scripts/export_review_pairs.py --batch-id b04 --queues winners,gray --per-queue 150 --seed 4 --build cv2.5
```

- Las rutas de `image_paths` son **absolutas**: exporte desde el checkout donde se va a etiquetar (no desde un
  worktree que se borrará). Fotos a `raw_data/label_cache/` (512 px); fallos en `manifest.md`.
- Por defecto: build publicado (`--build`), excluye pares con etiqueta HUMAN o CLAUDE y los de otros lotes.
- Colas: `winners` (vecinos fuera de cada candidato y pares internos: lo que más mueve la lista, D-113), `gray`
  (visual [0.80, 0.95)), `random` (la única que estima tasas sin sesgo, D-115). Prioridad D-182 (5): `winners` e
  `intra`, luego `gray`; `random` solo para tasas. Plan de la noche (D-186 (4)): lotes `b03+` sobre la cola `winners`
  de `cv2.5`; `ps3` con ≥ 1,000 etiquetas.
- Antecedentes: `b01` = `--queues winners,random,gray --per-queue 100 --seed 1` (300 pares, 1,215 fotos, 29 con 403);
  `b02` = `--queues winners,gray --per-queue 150 --seed 2`; `b03` = `--queues winners,gray --per-queue 150 --seed 3
  --build cv2.5` (6 anotadores de 50). Use una semilla nueva por lote y el build publicado vigente.

## 2. Anotar en paralelo

- Reparta el lote en partes de **50–75 pares** y lance un subagente `anotador-pares` por parte (4 en `b01`, 6 en `b02`;
  subagentes Opus bajo el protocolo del orquestador). Brief base: [`brief-anotador.md`](brief-anotador.md) (rellene
  `<LOTE>`, `<N>`, el rango de índices y la carpeta de trabajo).
- Cada anotador trabaja **solo** en su subcarpeta del scratchpad y escribe
  `docs/evidencia/etiquetas-claude/batches/<LOTE>/labels-part<N>.csv`
  (`pair_id,pid_a,pid_b,label,confidence,reason`; razón ≤ 120 caracteres, sin comas).
- Hojas de contacto (todas las fotos de A arriba y de B abajo), abiertas con Read:
  ```bash
  py .claude/skills/mse-etiquetado/scripts/contact_sheet.py \
      --pairs docs/evidencia/etiquetas-claude/batches/b04/pairs.json --from 0 --to 9 --out <carpeta de trabajo>/hojas
  ```
- `labeled_by` queda `claude-fable-5.1` (D-182 (3)): el criterio es del orquestador y la evidencia dice qué modelo
  anotó. Si la sesión que orquesta es otro modelo, decídalo en una decisión nueva y use `--labeled-by`.

## 3. Unir, validar e importar

```bash
py .claude/skills/mse-etiquetado/scripts/merge_parts.py --batch-dir docs/evidencia/etiquetas-claude/batches/b04
py scripts/import_claude_labels.py docs/evidencia/etiquetas-claude/batches/b04/labels.csv \
    --batch-dir docs/evidencia/etiquetas-claude/batches/b04 --dry-run
py scripts/import_claude_labels.py docs/evidencia/etiquetas-claude/batches/b04/labels.csv \
    --batch-dir docs/evidencia/etiquetas-claude/batches/b04
```

`merge_parts.py` falla (código 1) si hay cabeceras distintas, etiquetas o confianzas inválidas, `pair_id` repetidos o
ajenos, o pares sin etiqueta; escribe en el orden de `pairs.json`. La importación es idempotente
(`update_or_create` por par, fuente y `labeled_by`); `--strict` no escribe nada si hay un rechazo.

## 4. Control de calidad del orquestador (D-182 (4))

```bash
py .claude/skills/mse-etiquetado/scripts/spotcheck_sheets.py \
    --batch-dir docs/evidencia/etiquetas-claude/batches/b04 --out raw_data/spotcheck-b04 --pos 10 --neg 10
```

Decida cada par **mirando las hojas antes de abrir `meta.json`** (ahí están las etiquetas del anotador), luego compare.
Acuerdo binario (positivo = SAME/VARIANT) < 90 % ⇒ re-anotar el lote. `b01`: 20/20 (semilla 7). Anote el resultado
en la evidencia del lote.

## 5. Informe de acuerdo y evidencia

```bash
py scripts/label_agreement_report.py --out docs/evidencia/etiquetas-claude/acuerdo-b04.md
py scripts/label_agreement_report.py --build cv2.5 --scorer-version ps2 --out docs/evidencia/etiquetas-claude/acuerdo-cv2.5-b04.md
```

- Por defecto compara con `ps1` (entrenado sin etiquetas CLAUDE) y aparta los pares que decidió la propia etiqueta
  (`band_source` HUMAN/CLAUDE; H-221). Con `--scorer-version ps2` el texto sigue citando los umbrales de `psb-v1`
  (H-278): léalo con `psb-v2` (0.50 / 0.005) en mente.
- Evidencia por lote (como `b01`/`b02` en `docs/evidencia/2026-09-25-etiquetas-claude.md`): comando de exportación,
  anotadores (modelo, cuántos, pares por parte), conteo por etiqueta y confianza, acuerdo por cola, control de calidad
  y anomalías de los anotadores (cuentas duplicadas de proveedor H-212, ruido de datos H-213). Fila en la cronología.

## 6. Cómo entran en el sistema

- **Clustering** (siguiente build): SAME/VARIANT ⇒ arista aceptada (`band_source = 'CLAUDE'`), DIFFERENT ⇒ veto;
  HUMAN gana si existen las dos; UNSURE no decide ni tapa a la otra fuente (D-191).
- **Ganadores:** un SAME con otro proveedor puede llevar un candidato a ≥ 3 identidades (`REJECTED`).
- **Scorer:** `train_pair_scorer` las usa como `pos_human`/`neg_human` (`--human-weight`, D-211) → skill
  `mse-calibracion`. Medir el scorer o un build contra las mismas etiquetas es circular (H-221, D-213).
- **Cola humana:** los pares CLAUDE siguen en `/v2/revision` con `claude_label` (D-192). Retirada: si con ≥ 50 pares
  re-etiquetados por humanos el acuerdo binario baja de 90 % o κ de 0.8, se quita `"CLAUDE"` de
  `TRUSTED_LABEL_SOURCES` (`services/labels_common.py`) y se reconstruye (D-194). Aún sin medir: 0 etiquetas humanas.

## 7. Qué está verificado

| Qué | Estado |
|---|---|
| `--help` de `export_review_pairs.py`, `import_claude_labels.py`, `label_agreement_report.py` | verificado (21:55) |
| `import_claude_labels.py … b02 --dry-run` | ejecutado 22:00: 300 aceptadas, 0 rechazadas, «sin cambios 300» |
| `merge_parts.py` sobre `b02` (salida a un archivo aparte) | ejecutado: 300 filas, idéntico al `labels.csv` guardado |
| `contact_sheet.py` (2 pares de `b02`) y `spotcheck_sheets.py` (4 pares de `b01`) | ejecutados; hojas revisadas con Read |
| Exportación de un lote nuevo | **no verificada hoy** por el agente-skills (la ejecutó el orquestador para `b01`/`b02`) |
