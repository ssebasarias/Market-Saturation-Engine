# Informe para el dueño · noche del 27 y día del 28 de septiembre

*Se actualiza durante la sesión; se entrega cuando usted lo pida. Horas de Bogotá.*
*Última actualización: 27 sep, 22:45.*

## 1. En pocas palabras

- **El scraper volvió a correr** (22:17) desde donde se quedó el viernes: va por la página ≈ 1,770 de ≈ 4,690 y termina
  hacia las 07:00–08:00 del lunes, sin bloqueos de Dropi. Todo lo que trae se carga y se vectoriza solo.
- **Descubrimiento de la noche: hay una señal de ventas escondida en Dropi.** El «inventario privado» es stock que un
  dropshipper separa de un producto para venderlo él (lo investigo con fuentes; ver §3). Cada registro trae cuántas
  unidades separó y cuántas le quedan: la diferencia es, muy probablemente, **lo que ya vendió**. Hay 4,615 productos con
  esa señal y 564 con más de 200 unidades vendidas así.
- **Cruzando esa demanda con la saturación salen productos que hoy el sistema deja fuera por error**: de 792 productos
  de un solo proveedor con ventas demostradas, solo 117 llegaban a la lista. Muchos caían por «precio bajo» aunque dejan
  buen margen (ejemplo: unas medias de terapia magnética que cuestan 6,000 y se venden a 49,900). Se está corrigiendo.
- **Hoy la lista solo ofrecía productos de 1 proveedor.** Usted pidió opciones con 2, 3 o 4 proveedores y filtrarlas: un
  agente está construyendo ese «explorador por número de proveedores» con filtros de puntaje, margen y precio.

## 2. Qué se hizo (en curso)

| Frente | Estado |
|---|---|
| Scraper de Dropi (segunda pasada completa del catálogo) | corriendo, 0 bloqueos |
| Verificación de los 300 mejores productos contra otros proveedores (646 comparaciones de fotos) | hecho: ninguno tiene copia exacta en otro proveedor; 4 variantes de color |
| Explorador por 1–4 proveedores con filtros | en construcción |
| Corregir la regla que fusionaba productos distintos (acertaba 43 %) | en construcción y medición |
| Detectar cuentas de proveedor que son el mismo negocio | en construcción (hoy solo se unen 2 de 13 casos detectados) |
| Investigación: inventario privado, qué es una «baratija», nombres distintos de un mismo producto | en curso |

## 3. «Inventario privado»: qué es (respuesta provisional)

Lo que muestran los datos: una lista de dropshippers que **separaron unidades** de un producto del proveedor (mediana:
100 unidades) y cuántas les quedan. No es un producto oculto ni exclusivo: el producto sigue en el catálogo general.
Lo más probable es que el dropshipper compre o reserve stock por adelantado para asegurar disponibilidad (a veces con
mejor precio) y lo venda desde ahí. Para usted significa dos cosas: **demanda comprobada** (alguien apostó dinero por ese
producto) y **competencia entre dropshippers** (si 15 dropshippers tienen inventario, hay 15 vendiéndolo). Pendiente de
confirmar con fuentes públicas de Dropi.

## 4. Cómo se descartan hoy las «baratijas» (y qué cambia)

Hoy un producto entra en la lista solo si: el proveedor lo vende a ≥ 17,000 COP, el precio sugerido deja ≥ 20 % de margen,
tiene stock, foto y un título que diga qué es. La medición de esta noche muestra que el corte por precio de costo se
equivoca: lo que importa al dropshipper es **cuánto le queda por pedido** después de flete, devoluciones y publicidad. Se
está calculando ese margen mínimo con fuentes sobre el contraentrega en Colombia.

## 5. Lo que necesito de usted (cuando pueda)

1. **Entrar a Dropi con el navegador de pruebas.** El sistema de permisos no me deja buscar las credenciales yo mismo
   (aunque usted lo autorizó). Para comparar productos contra el buscador de Dropi hace falta que usted inicie sesión una
   vez en la ventana del navegador de pruebas o añada una regla de permiso. El scraper no lo necesita: entra solo.
2. Pendientes anteriores que siguen abiertos: limpieza de fotos huérfanas y URLs de imágenes en la BD (acciones masivas
   que no puedo hacer), compactar el disco de Docker.
