# `.claude/` — cómo retomar market-saturation-engine con Claude Code

Esta carpeta guarda el **conocimiento operativo** del proyecto en el formato que Claude Code carga solo: skills
(procedimientos con comandos verificados), agentes (briefs base por rol) y el traspaso entre sesiones. La **memoria
del proyecto** sigue siendo la bitácora ([`docs/bitacora/`](../docs/bitacora/README.md)): allí están los porqués
(decisiones `D-NNN`), los hechos medidos (hallazgos `H-NNN`), la cronología y las cifras con su evidencia
([`docs/evidencia/`](../docs/evidencia/)). Aquí no se copian cifras salvo tiempos medidos, siempre con su fuente (D-270).

## Orden de lectura para una sesión nueva

1. [`HANDOFF.md`](HANDOFF.md): procesos vivos, builds, ramas, pendientes del dueño y primeros pasos.
2. Skill [`mse-contexto`](skills/mse-contexto/SKILL.md): orden de lectura de la bitácora, rangos de IDs, ramas,
   reglas de evidencia, mapa de rutas, entorno y lo que no hay que hacer.
3. [`docs/bitacora/README.md`](../docs/bitacora/README.md) → `estado-actual.md` → últimas filas de `cronologia.md` →
   decisiones vigentes del tema → hallazgos y evidencia que citan.
4. La skill de la tarea.

## Skills (`skills/<nombre>/SKILL.md`)

Claude Code las ofrece solas cuando la descripción encaja con la tarea; también se piden por nombre.

| Skill | Cuándo |
|---|---|
| [`mse-contexto`](skills/mse-contexto/SKILL.md) | al empezar o retomar; dónde está cada cosa; qué no hacer |
| [`mse-scraper-dropi`](skills/mse-scraper-dropi/SKILL.md) | pasada `deep` del catálogo de Dropi (DropTools), reanudar, sondas, loader, límites 429/400, repetidos, sondas de búsqueda con sesión real |
| [`mse-refresco`](skills/mse-refresco/SKILL.md) | cadena completa hasta un build `cv2.N` publicado, con flags vigentes, tiempos medidos y qué vigilar |
| [`mse-etiquetado`](skills/mse-etiquetado/SKILL.md) | lotes de pares, anotadores en paralelo, importación, control de calidad, acuerdo |
| [`mse-calibracion`](skills/mse-calibracion/SKILL.md) | precisión por regla, CV y reentreno del scorer, bandas, builds de laboratorio sin circularidad |
| [`mse-bitacora`](skills/mse-bitacora/SKILL.md) | escribir hallazgos, decisiones, cronología y evidencia; revisar tras fusiones |
| [`mse-handoff`](skills/mse-handoff/SKILL.md) | cerrar una sesión y abrir la siguiente; plantilla de `HANDOFF.md` |

Herramientas versionadas junto a las skills (D-271; sin credenciales ni rutas de una sesión):

| Script | Qué hace |
|---|---|
| `skills/mse-contexto/scripts/sql_ro.py` | SQL de solo lectura contra `mse_dev` por TCP (lee el `.env`) |
| `skills/mse-refresco/scripts/foto-bd.sql`, `pendientes-corte.sql`, `resumen-build.sql` | foto de la BD, espera del corte T, resumen de un build frente a otro |
| `skills/mse-refresco/scripts/run_step.sh`, `memwatch.ps1` | tiempos y picos de memoria de cada paso |
| `skills/mse-etiquetado/scripts/contact_sheet.py`, `merge_parts.py`, `spotcheck_sheets.py` | hojas de contacto, unión y validación de partes, control de calidad |
| `skills/mse-etiquetado/brief-anotador.md` | brief base del anotador |
| `skills/mse-bitacora/scripts/bitacora_lint.py` | IDs duplicados, filas repetidas, IDs sin encabezado, enlaces rotos, propuestas sin adoptar |
| `skills/mse-handoff/plantilla-HANDOFF.md` | plantilla del traspaso |

## Agentes (`agents/<rol>.md`)

Briefs base de los roles que funcionaron el 2026-09-25. El orquestador los completa (rama, worktree, rango de IDs
**pedido y anotado en la tabla del README de la bitácora antes del primer ID**, objetivo concreto) y los lanza.

| Agente | Modelo sugerido | Rol |
|---|---|---|
| [`orquestador`](agents/orquestador.md) | `inherit` (sesión principal) | plan, recursos, agentes, fusiones, adopción de propuestas, control de calidad, traspaso |
| [`anotador-pares`](agents/anotador-pares.md) | `opus` | etiquetar 50–75 pares por instancia, en paralelo |
| [`agente-calibracion`](agents/agente-calibracion.md) | `opus` | reglas, scorer, bandas, builds de laboratorio |
| [`agente-refresco`](agents/agente-refresco.md) | `opus` | cadena completa y build `cv2.N` |
| [`agente-scraper`](agents/agente-scraper.md) | `opus` | operar y mejorar el modo `deep` (repo DropTools) |
| [`agente-investigacion`](agents/agente-investigacion.md) | `opus` | revisión bibliográfica con citas en `docs/research/` |
| [`revisor-bitacora`](agents/revisor-bitacora.md) | `sonnet` | contradicciones, duplicados, decisiones sin evidencia, cosas ya intentadas |
| [`agente-hotfix`](agents/agente-hotfix.md) | `opus` | arreglo acotado de un defecto que bloquea el pipeline (patrón agente-cdn) |

## Reglas de esta carpeta

- **Nada de credenciales, correos, teléfonos ni datos personales.** Las credenciales de Dropi viven solo en DropTools
  (D-003).
- **Comandos verificados:** cada skill termina con qué se comprobó (y cuándo) y qué quedó **no verificado hoy**.
  Quien cambie un flag vigente (una decisión nueva) actualiza la skill en la misma rama.
- Las rutas absolutas apuntan al checkout principal (`C:/Users/guerr/Documents/market-saturation-engine`): los
  scripts de `.claude/` existen allí cuando esta carpeta está fusionada en `desarrollo`.
- `HANDOFF.md` se **sobreescribe** en cada cierre (D-272); el resto evoluciona por ramas como el código.
- La carpeta no define permisos (`settings.json`): las reglas de permiso son decisión del dueño (ver `HANDOFF.md` §6).
