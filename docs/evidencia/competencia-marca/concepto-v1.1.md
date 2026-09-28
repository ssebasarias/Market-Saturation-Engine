# concepto-v1 → concepto-v1.1 en `cv2.8`

Generado por `scripts/exp/concept_v11_compare.py`; no editado a mano.

```
{
 "build": "cv2.8",
 "medidos_antes": 78701,
 "medidos_ahora": 139919,
 "transiciones": {
  "no medido → saturated": 36715,
  "saturated → saturated": 24101,
  "None → None": 22128,
  "low → low": 13004,
  "high → high": 9636,
  "mid → mid": 8951,
  "no medido → high": 7588,
  "no medido → None": 6477,
  "no medido → mid": 5787,
  "no medido → low": 4651,
  "high → saturated": 137,
  "saturated → None": 122,
  "mid → high": 112,
  "low → mid": 94,
  "None → low": 69,
  "saturated → low": 46,
  "saturated → mid": 34,
  "saturated → high": 32,
  "high → None": 30,
  "None → mid": 29,
  "high → low": 27,
  "mid → low": 27,
  "low → None": 21,
  "high → mid": 20,
  "mid → None": 19,
  "None → high": 19,
  "mid → saturated": 14,
  "low → high": 13,
  "low → saturated": 9,
  "None → saturated": 7
 },
 "uso_distinto": {
  "total": 3586,
  "nivel alta": 1378,
  "nivel muy_baja": 676,
  "k<=2 en muy_baja/baja": 843,
  "concepto 7-12 o >12": 2696,
  "nivel baja": 167,
  "nivel media": 216,
  "nivel descartable": 1149
 }
}
```

| product | caso | antes (identidades, nivel, búsquedas) | ahora | uso pedido | identidades con el uso | uso distinto |
|---:|---|---|---|---|---:|---|
| 1941117 | Bolsa agua térmica cólicos peluche | [31, 'saturated', ['bolso agua', 'cartera agua']] | [28, 'saturated', ['bolsa agua']] | ['colicos', 'peluche'] | 3 | sí |
| 1992320 | Bolsa térmica cólicos peluche | — | [46, 'saturated', ['bolsa termica']] | ['colicos', 'peluche'] | 2 | sí |
| 2146201 | Bolsa térmica cólicos peluche Stitch | — | [46, 'saturated', ['bolsa termica']] | ['colicos', 'peluche'] | 2 | sí |
| 2147882 | Peluche Stitch bolsa agua caliente cólicos | — | [25, 'saturated', ['bolsa agua']] | ['colic'] | 7 | no |
| 1891878 | Faja piernas hinchadas Vitality | [6, 'mid', ['faja piernas']] | [6, 'mid', ['faja piernas']] | ['hinchadas'] | 1 | sí |
| 2023726 | DermaMag | [5, 'mid', ['magnesium spray']] | [5, 'mid', ['magnesium spray']] | — | 5 | no |
| 1871450 | Vaso snack dúo | [2, 'low', ['vaso snack']] | [2, 'low', ['vaso snack']] | — | 2 | no |
| 1944096 | Filtro silencioso acuario | [1, None, ['filtro acuario']] | [1, None, ['filtro acuario']] | — | 1 | no |
