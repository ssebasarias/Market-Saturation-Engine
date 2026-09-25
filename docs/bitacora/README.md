# Bitácora de desarrollo — market-saturation-engine

Esta carpeta es la memoria del proyecto. Cualquier sesión (humana o agente) debe
leerla **antes** de tocar código, y actualizarla **después** de cada decisión o
hito. Objetivo: que no se repitan decisiones ya tomadas y que el contexto
sobreviva entre sesiones.

| Archivo | Qué contiene |
|---|---|
| [cronologia.md](cronologia.md) | Línea de tiempo: qué se hizo, cuándo, por quién (agente/rol), con enlace a la evidencia. |
| [decisiones.md](decisiones.md) | Registro de decisiones (estilo ADR): contexto, opciones, decisión, evidencia, estado (vigente / revertida). |
| [estado-actual.md](estado-actual.md) | Foto del estado del sistema: qué funciona, qué no, qué está a medias. Se sobreescribe. |
| [hallazgos.md](hallazgos.md) | Hallazgos técnicos (bugs, causas raíz, números medidos) que sustentan las decisiones. |

Convenciones:
- Fechas en formato `YYYY-MM-DD HH:MM` (hora local de la máquina).
- Toda afirmación de "funciona" debe apuntar a evidencia en `docs/evidencia/`
  (salida de tests, métricas, capturas, consultas SQL).
- Toda decisión tiene un ID `D-NNN`; todo hallazgo un ID `H-NNN`.
- Rama de trabajo: `desarrollo`. `main` solo recibe lo que el dueño apruebe.
