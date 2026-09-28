# Informe para el dueño · noche del 27 y día del 28 de septiembre

*Se actualiza durante la sesión; se entrega cuando usted lo pida. Horas de Bogotá.*
*Última actualización: 27 sep, 23:24.*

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
- **Dos cuentas de Dropi que son el mismo negocio ya se reconocen mucho mejor.** Encontré una huella: cuando un negocio
  maneja dos cuentas, sube las mismas fotos con minutos de diferencia (la hora queda en el nombre del archivo). Con eso se
  unen 12 de 14 casos que los revisores detectaron (antes 2) sin unir ninguna cuenta distinta en la prueba. Efecto: unos
  2,100 productos que parecían de 2–4 proveedores resultan ser de **uno solo**. Se está verificando antes de usarlo.
- **La regla de «baratija» cambió:** ya no se descarta por precio de costo sino por **ganancia por venta menor a 20,000
  COP** (o margen menor al 20 %). La lista pasa de 22,710 a 20,457 productos, más limpios y con margen real; entran
  productos baratos con buen margen que se venden mucho. Los que tienen un precio sugerido muy inflado (más de 5 veces
  el costo) llevarán un aviso para que usted verifique el precio de mercado.
- **Hoy la lista solo ofrecía productos de 1 proveedor.** Usted pidió opciones con 2, 3 o 4 proveedores y filtrarlas: un
  agente está construyendo ese «explorador por número de proveedores» con filtros de puntaje, margen y precio.

## 2. Qué se hizo (en curso)

| Frente | Estado |
|---|---|
| Scraper de Dropi (segunda pasada completa del catálogo) | corriendo, 0 bloqueos |
| Verificación de los 300 mejores productos contra otros proveedores (646 comparaciones de fotos) | hecho: ninguno tiene copia exacta en otro proveedor; 4 variantes de color |
| Explorador por 1–4 proveedores con filtros | en construcción |
| Corregir la regla que fusionaba productos distintos (acertaba 43 %) | en construcción y medición |
| Detectar cuentas de proveedor que son el mismo negocio | hecho (12 de 14 casos, 0 errores en la prueba); verificando los dudosos |
| Nueva regla de «baratija» por ganancia por venta | hecho; se aplica en la próxima lista |
| Limpieza: fletes, «PEDIDO» y libros digitales que se colaban como productos | hecho (10 casos) |
| Investigación: inventario privado, qué es una «baratija», nombres distintos de un mismo producto | hecha (documento 06) |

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
