---
name: mse-bitacora
description: Úsala cada vez que vayas a escribir en la bitácora de MSE (docs/bitacora) - reservar un rango de IDs, redactar un hallazgo H-NNN o una decisión D-NNN, añadir filas a la cronología, actualizar estado-actual.md, crear un archivo de evidencia con fuente, revisar duplicados tras una fusión con merge=union, o revisar la bitácora en busca de contradicciones y decisiones sin evidencia.
---

# Escribir y revisar la bitácora

Norma: [`docs/bitacora/README.md`](../../../docs/bitacora/README.md) (convenciones, rangos, §5 reglas de evidencia).
Esta skill es el procedimiento.

## 1. Antes del primer ID

1. Pida un rango libre al orquestador (o al dueño): la fila **libres** de la tabla del README dice qué queda; mire
   también las últimas filas de la cronología por reservas aún no fusionadas.
2. Añada su fila a la tabla (`<actor> †` = asignado después de D-012) y haga un commit solo con eso
   (`docs(<ámbito>): rango H-xxx…H-yyy / D-xxx…D-yyy para <actor>`).
3. En `hallazgos.md` y `decisiones.md`, abra su bloque con un comentario marcador, como hicieron los demás:
   `<!-- <actor>: H-xxx … H-yyy (<tema>). Evidencia: docs/evidencia/AAAA-MM-DD-<tema>.md -->`

## 2. Hallazgo (`hallazgos.md`)

```markdown
## H-NNN · AAAA-MM-DD · [Ámbito] Frase que diga el hecho medido, no la opinión
- Qué se midió y cuánto (cifra con unidad, hora y BD).
- Cómo se midió (comando, consulta o archivo).
- Consecuencia operativa (qué cambia para quien venga después).
- Evidencia: [archivo](../evidencia/…) §N.
```

Un hallazgo es un **hecho** (bug, causa raíz, número medido). Si no lo pudo medir, dígalo en el propio hallazgo.
Añádalo al final del archivo (con `merge=union` el orden importa poco; la búsqueda es por ID).

## 3. Decisión (`decisiones.md`, estilo ADR)

```markdown
## D-NNN · AAAA-MM-DD · Título que diga qué se decide
- **Contexto:** H-… y evidencia que la motivan.
- **Opciones:** (si hubo) y por qué se descartan.
- **Decisión:** qué se hace, con los valores exactos (flags, umbrales, nombres).
- **Evidencia:** archivo y tests.
- **Estado:** propuesta | vigente | superada por D-… | revertida.
```

- Un agente escribe **propuestas**. Las adopta el orquestador en una decisión suya que las cite («Se adoptan
  D-230…D-235», D-185). Cambie el estado de la propuesta solo si es suya; si no, lo dice la decisión que adopta.
- Una decisión que supera a otra lo dice en su contexto (D-180 supera D-008) y la antigua recibe la nota «superada».

## 4. Cronología (`cronologia.md`)

- Una fila por hito: `| AAAA-MM-DD HH:MM | actor | qué pasó, con cifras | [evidencia](../evidencia/…) |`.
- Hora real de `date` (UTC−5). No estime horas (las filas de la noche del 24 iban ≈ 1 h 45 min adelantadas, README §1.8).
- Añada al final; no reordene ni reescriba filas ajenas.

## 5. `estado-actual.md`

Foto del sistema que **sobreescribe el orquestador** (no es de unión: en un conflicto gana `desarrollo`). Un agente
no lo toca salvo encargo. Si está desfasado (el 2026-09-25 a las 21:50 seguía diciendo 09:35; lo reescribió a las 22:05 tras la revisión de las 22:00), dígalo en su informe;
el estado operativo para la sesión siguiente va en [`.claude/HANDOFF.md`](../../HANDOFF.md) (skill `mse-handoff`).

## 6. Evidencia

- `docs/evidencia/AAAA-MM-DD-<tema>.md` con: actor, rama y commit, BD, **comandos exactos**, tablas generadas por
  script (o «escrito a mano»), lo que no se midió y por qué, y las filas de cronología que produjo.
- Datos crudos en `docs/evidencia/<tema>/`; los logs de `raw_data/logs/` no se versionan: copie lo que cite
  (como `docs/evidencia/refresco/tiempos.txt`).
- Nunca credenciales, correos, teléfonos completos ni datos personales de terceros (los informes de proveedores
  enmascaran los teléfonos a 4 dígitos; H-213 cita listados por `product_id` sin copiar los datos).

## 7. Después de una fusión (`merge=union`)

`cronologia.md`, `decisiones.md` y `hallazgos.md` se fusionan por unión (`.gitattributes`): no hay conflictos, pero
se duplican líneas idénticas y pueden partirse tablas (H-146). `docs/bitacora/README.md` y `estado-actual.md` **no**
son de unión: en un conflicto gana la versión de `desarrollo` (D-187 (2)); por eso los rangos se anotan en
`desarrollo` (lo hace el orquestador) y una rama que añadió su fila la cede al fusionar. Tras cada fusión:

```bash
py .claude/skills/mse-bitacora/scripts/bitacora_lint.py --extra docs/runbook-v2.md docs/architecture-v2.md
```

Revisa: (1) IDs duplicados (H-003 es conocido y no se renumera), (2) filas repetidas de la cronología, (3) IDs citados
sin encabezado (el 2026-09-25: H-230, del agente-scraper-profundo, nunca escrito; H-300), (4) enlaces relativos
rotos, (5) propuestas que ninguna decisión vigente cita. La salida es una lista de tareas para leer, no un veredicto:
p. ej. una propuesta puede estar adoptada con otras palabras.

## 8. Revisión de fondo (revisor de bitácora, D-186 (5))

Además de la revisión mecánica, busque y anote en `docs/evidencia/revisiones-bitacora/AAAA-MM-DD-HHMM.md`:

- **Contradicciones:** dos cifras distintas para lo mismo (p. ej. conteos a horas distintas sin decir la hora), un
  documento de fase que recomienda lo contrario de lo adoptado (H-147).
- **Decisiones sin evidencia:** una decisión vigente cuyo contexto no cita un hallazgo o un archivo.
- **Cosas ya intentadas:** propuestas nuevas que repiten algo denegado o descartado (orden estable del scraper,
  `UPDATE` masivo, acelerar la pasada, propagación kNN de conceptos finos H-022/H-273, prompt v1 del juez).
- **Estado desfasado:** `estado-actual.md`, runbook o arquitectura que no reflejan lo fusionado.
Cada nota: qué, dónde (archivo:línea), por qué importa, propuesta. El revisor no corrige la bitácora ajena.

## 9. Qué está verificado

`bitacora_lint.py` ejecutado sobre `desarrollo@b8d7d02` + esta rama (22:20): 1 ID duplicado conocido (H-003), 0 filas
repetidas, 0 IDs sin encabezado dentro de la bitácora (H-230 solo se cita ya en
`docs/evidencia/2026-09-25-sonda-dropi.md`, fuera del alcance del script; H-300), 6 enlaces rotos en el README de la
bitácora (evidencias de agentes aún sin escribir o sin fusionar: informe del día, scraper-deep, research 05, auditoría 2,
ingeniería, `ps3`) y 14 propuestas sin cita de una vigente (D-080…D-087, D-140…D-143, D-146, D-163) que hay que leer
antes de concluir nada. Una versión anterior del script (21:58) daba falsos positivos con los extremos de los rangos y
con enlaces dentro de código en línea; corregido.
