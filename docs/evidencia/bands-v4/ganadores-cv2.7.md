# Candidatos y entregables con `bands-v4` frente a `bands-v3` en `cv2.7` (modelo de ganadores repetido)

- Generado: 2026-09-27 23:41 por `py scripts/analysis/bands_v4_winners.py report --build cv2.7` sobre las fotos de solo lectura de `raw_data/bands-v4/cv2.7/` (pares del modelo: 2026-09-27T22:49:54).
- Modelo: `wv2.4` con π 0.6897, `q_gray_logit_shift` 1.73, `p_same` de `ps2` (el guardado en `pair_decisions`), etiquetas de confianza de hoy superpuestas ({'CLAUDE': 2501}), 609 pares juzgados para `q`. Candidato = elegible y `p_low` ≥ 0.8; entregable = candidato que pasa la puerta de `ranking-v2m`.
- Prior ajustado a cada partición entera: `bands-v3` {'form': '1 + NegBin(r, mu)', 'method': 'mle', 'n_obs': 110866, 'r': 0.137396, 'mu': 0.443368, 'mean_S': 1.443368, 'var_S': 1.874093, 'loglik': -79204.6763, 'fit_params': {'rho': 0.8800000000000001, 'lam': 0.0347509606191258, 'pi': 0.6897, 'smax': 192, 'converged': True, 'counts_source': 'build (estrato con embedding visual)'}} · `bands-v4` {'form': '1 + NegBin(r, mu)', 'method': 'mle', 'n_obs': 122566, 'r': 0.157133, 'mu': 0.286879, 'mean_S': 1.286879, 'var_S': 0.810635, 'loglik': -66782.0419, 'fit_params': {'rho': 0.8800000000000001, 'lam': 0.021634874271820894, 'pi': 0.6897, 'smax': 161, 'converged': True, 'counts_source': 'build (estrato con embedding visual)'}}.
- Clústeres puntuados (k ≤ 2 tocados por el cambio): `bands-v3` 18,431, `bands-v4` 32,348. Los demás clústeres con k ≤ 2 tienen la misma composición y ningún par que cambie en las dos particiones.

| bandas | clústeres puntuados | elegibles | candidatos | entregables | p_low medio de los candidatos |
|---|---:|---:|---:|---:|---:|
| bands-v3 | 18,431 | 18,355 | 280 | 144 | 0.915 |
| bands-v4 | 32,348 | 32,171 | 1,226 | 612 | 0.888 |

**Diferencia neta: +946 candidatos y +468 entregables** (sobre 49,802 / 22,710 de `cv2.7`).

| bandas | candidatos en clústeres iguales en las dos | candidatos en clústeres que cambian | entregables (iguales) | entregables (cambian) |
|---|---:|---:|---:|---:|
| bands-v3 | 225 | 55 | 121 | 23 |
| bands-v4 | 426 | 800 | 221 | 391 |

Control: en los 18,431 clústeres puntuados, la repetición con `bands-v3` coincide con `winners_v2` de `cv2.7` (candidato sí/no) en 18,430 (100.0%); las diferencias vienen de las etiquetas importadas después (b06–b08), de los productos que cambiaron y de los 147 nodos que la partición repetida no casa.

Motivos de exclusión de la puerta (candidatos no entregables):

| bandas | listing_kind | precio_bajo | margen_bajo | margen_desconocido | sin_stock | titulo_generico | sin_foto |
|---|---:|---:|---:|---:|---:|---:|---:|
| bands-v3 | 0 | 71 | 56 | 23 | 0 | 30 | 2 |
| bands-v4 | 0 | 294 | 247 | 101 | 0 | 70 | 8 |

Tiempo: 800 s.
