# Cambios

## 0.35.0 · 31/12/2026

Cambia solo la API. El visor, la app, el APK, la base y nginx no cambian.

- **Los clientes para el agente de WhatsApp** (`GET /api/agente/clientes?red=N`): cada contrato con sus teléfonos, su
  estado, su caja y cómo está su ONT, para que el agente conteste con datos reales. Sin nombre, dirección, documento
  ni serie. Solo lectura, y solo de las redes que ve el usuario. Sale de lo que traza ya lee de Wispro y de la OLT.

## 0.34.1 · 29/12/2026

Cambian la API y la app. El APK, la base y nginx no cambian.

- **Un reclamo reabierto en Wispro vuelve a aparecer en la app.** Al reabrirlo queda pendiente pero conserva la fecha
  en que se había cerrado, y la app lo tomaba por cerrado. También vuelve si la app siguió abierta desde el cierre.

## 0.34.0 · 29/12/2026

Cambia solo el visor del mapa. La API, la app, la base y nginx no cambian.

- **Debajo de cada caja va su nombre**, pegado al dibujo. Con la señal prendida se leía «16 libres» y el nombre no
  aparecía: los dos textos se disputaban el lugar y ganaba el de las bocas. Ahora el nombre se ve desde más lejos y
  tiene prioridad sobre los nombres de los clientes y la potencia.
- **De cerca, la potencia promedio va debajo del nombre** («−21,9 dBm» o «sin señal»). Las bocas libres siguen en la
  ficha de la caja, en el cartel del mouse y en el tablero de la OLT.
- **Dibujos con más detalle al acercar:** la NAP con su tapa y sus bocas, la caja con la bandeja, la botella con el
  domo y los cables, el nodo con sus equipos y la casa del cliente. Crecen más con el zoom y no se ven borrosos.

## 0.33.0 · 29/12/2026

Cambian la API y la app. El APK, la base y nginx no cambian.

- **Cerrar una orden ahora se comprueba.** Wispro separa «finalizada» de «cerrada»: la app la finaliza, la cierra y
  relee cómo quedó. Si sigue abierta lo dice, en lugar de dar por bueno que Wispro contestó que sí.
- **Cerrar un reclamo crea su orden en Wispro**, con el técnico, lo que escribió y el enlace a las imágenes, y la cierra.
  Si el ticket ya tenía una orden, la nota va en esa. La descripción del ticket ya no se toca, salvo que Wispro no
  deje crear la orden. La API de Wispro no recibe comentarios ni imágenes de un ticket: esa pestaña sigue vacía.
- **Altas pendientes** cuenta solo las de los últimos 15 días y las empezadas desde la app. Los contratos viejos sin
  ONT (la migración, las pruebas) quedan aparte, abajo.
- **La app avisa cuando hay una versión nueva** y la carga con un toque: abierta en el teléfono seguía con la anterior.

## 0.32.0 · 29/12/2026

Cambia la app, y la API con lo de 0.31.1. El APK, la base y nginx no cambian.

- **El alta terminada cierra su orden con un toque.** La lista dice «Alta hecha: falta cerrar la orden», y el botón la
  cierra en Wispro con el contrato, la ONT, la IP y la caja NAP. También se pueden agregar notas o fotos antes.

## 0.31.1 · 29/12/2026

Ajustes con lo que mostró el Wispro real. Cambian la API y la app; sigue siendo **solo para quien administra**.

- **El vínculo entre el interesado y su contrato:** Wispro contesta que sí y no lo guarda. Ahora se prueban las
  formas que admite su referencia, releyendo después de cada una, y el registro dice cuál sirvió.
- El contrato hecho aparte se reconoce por la fecha de la orden (el prospecto no trae la suya).
- **Nueva alta:** la ciudad que se propone es la de la mayoría de los clientes (las altas nuevas traían el
  departamento, San Lorenzo), hay un campo para el CUIT, y la condición de IVA no se pregunta mientras todos los
  clientes tengan la misma.

## 0.31.0 · 29/12/2026

Altas desde cero, y las ya hechas dejan de figurar «sin contrato». Cambian la API y la app. El APK, la base y
nginx no cambian. Sigue siendo **solo para quien administra**.

- **Botón «Nueva alta»**, arriba de las órdenes: carga el cliente con sus datos de facturación (documento, correo,
  tipo de persona, condición de IVA), crea el contrato y sigue con la ONT y el WiFi. No pasa por lead ni prospecto.
  Las opciones de facturación son las que ya usan los clientes de Wispro. La ubicación sale del teléfono o se
  busca por la dirección (Nominatim, el mismo buscador del mapa: recibe solo la dirección).
- Si algo falla a mitad se repite y sigue desde donde quedó, sin cargar dos veces al cliente ni al contrato.
- **Una orden de alta reconoce su contrato aunque Wispro no lo tenga vinculado:** el que cargó la app, o el único
  hecho después del interesado a nombre de la misma persona (mismo documento o mismo nombre completo).
- **Al cerrar la orden como resuelta, la app vincula el contrato con el interesado.** Después de vincular relee
  Wispro, y si no lo guardó lo dice (antes alcanzaba con que contestara que sí).
- Falta ver en el Wispro real si con el vínculo el interesado sale solo de la Mesa de ventas.

## 0.30.0 · 29/12/2026

El alta ya no espera a que Wispro traiga la MAC, y resuelve las ONT reutilizadas. Cambian la API y la app.
El APK, la base y nginx no cambian. Sigue siendo **solo para quien administra**.

- **La MAC de la WAN se lee de la OLT** (por SNMP, sin cambiar nada en ella) apenas la ONT levanta, después de
  comprobar que en ese lugar esté esa serie, y se carga en el contrato. Si la OLT no la da, queda lo de antes:
  la que traiga Wispro o la que se escriba a mano.
- **ONT reutilizada:** si su MAC quedó en otro contrato, la app dice en cuál, de quién es y si está activo.
  Con un toque se saca de ahí y el alta sigue. Sin ese toque no se cambia el otro contrato.
- **La app dice cuándo la ONT tomó la IP del contrato**, según la OLT.
- **Pedir el ACS en el alta:** antes de autorizar la ONT, carga en el contrato el perfil TR-069 que la lleva al ACS
  (Wispro no deja hacerlo después). Se prende con `"perfil"` en `data/acs.json`. Si Wispro no autoriza la ONT, el
  próximo intento va sin el perfil. Falta ver en un alta real que con eso aparezca en el ACS.
- Una MAC escrita a mano solo se puede sacar de un contrato deshabilitado: puede ser un error de tipeo.

## 0.29.0 · 29/12/2026

El WiFi se pide durante el alta y se pone solo. Cambian la API y la app. El APK, la base y nginx no
cambian. Está probado contra un ACS simulado, y sigue siendo **solo para quien administra**.

- **El técnico deja cargados el nombre y la clave** en cualquier momento del alta, aunque la ONT todavía no
  esté en el ACS, y puede cerrar la app. Se pueden corregir o sacar.
- **El servidor busca la ONT en el ACS** cada minuto la primera hora y cada diez después, hasta una semana.
  Cuando aparece en línea le pone el WiFi, comprueba que haya quedado y lo muestra en la app.
- Si el ACS no toma el cambio, prueba hasta tres veces. Si la ONT no acepta esos datos, dice por qué.
- Como todavía no se sabe el modelo, para dejarlo cargado la clave lleva letras y números, con una mayúscula,
  una minúscula y un número.
- La clave queda en `data/wifi-espera.json`, que solo lee el servicio, hasta que se pone; ahí se borra.
- Asignar el WisproBOX al contrato sigue siendo a mano en Wispro.

## 0.28.0 · 29/12/2026

Cargar el cliente y el contrato de una instalación desde la app de los técnicos. Cambian la API y la app.
El APK, la base y nginx no cambian. Está probado contra un Wispro simulado: falta el primer contrato
real, y por eso **solo lo ve quien administra**.

- **De la orden de un interesado sin contrato** se pasa a «Cargar cliente y contrato»: vienen puestos
  los datos que ya tiene Wispro, se revisan y se elige el plan. La oficina lo puede seguir cargando como siempre.
- **Lo demás lo pone el servidor**, como en las últimas altas: IP libre, servidor, OLT, VLAN y opciones.
- **No carga dos veces:** si ya hay un cliente con ese documento, nombre o teléfono, pregunta si es el mismo.
  Si algo falla en el medio, se repite y sigue desde donde quedó.
- Si el interesado tiene descuentos u otros servicios, avisa que lo tiene que cargar la oficina.
- Un contrato sin la interfaz del MikroTik ya no frena el alta: varias altas reales no la tienen.

## 0.27.2 · 28/12/2026

- **Una instalación, de punta a punta:** de la orden se pasa al alta, de ahí al WiFi y, al terminar,
  de vuelta a la orden para completarla y cerrarla. Antes, con el alta dada, la orden ya no llevaba a ella.
- La orden de un interesado sin contrato dice qué falta cargar en Wispro para poder dar el alta.

Cambia solo la app. La API, el APK, la base y nginx no cambian.

## 0.27.1 · 28/12/2026

- **WiFi en más modelos de ONT.** En los IC405WSG, HG8245W5, HG8245W5-6T, HG8245H5 y HG8546M el ACS
  informa las redes sin su identificador, y la app decía que no había ninguna prendida.
- Si el ACS no deja ver la clave de una ONT, la app avisa que hay que probar la conexión: ya no
  da el cambio por confirmado solo por el nombre.
- Si el ACS no informa el WiFi de una ONT (pasa con las HS8145X6), la app dice eso y no que está apagado.

Cambian la API y la app. El APK, la base y nginx no cambian.

## 0.27.0 · 28/12/2026

Cambiar el WiFi de una ONT desde la app de los técnicos, por el ACS. Cambian la API y la app. El
APK, la base y nginx no cambian. Está probado contra un ACS simulado: falta la primera ONT real,
y por eso **solo lo ve quien administra**.

- **WiFi**, al terminar un alta y en la ficha de un cliente: muestra las redes de la ONT y cambia
  el nombre y la clave de las dos bandas. El servidor manda el cambio una sola vez y después mira
  si la ONT lo tomó; si no se sabe, lo dice.
- **Antes de mandar** se comprueba que la ONT acepte ese nombre y esa clave: cada modelo pide lo suyo.
- **ONT en línea y si ya tomó su IP**, según el ACS: en un alta, es la confirmación que faltaba.
- **Si la ONT no está en el ACS**, explica cómo asignarle el WisproBOX en Wispro. La API de Wispro
  no permite asignarlo desde la app.
- La clave del cliente API del ACS se carga en el servidor (`data/acs.json`). Solo se manda si el
  certificado del ACS es el de cuando se cargó. Las claves de WiFi no se guardan ni se registran.

## 0.26.0 · 28/12/2026

Dar un alta desde la app de los técnicos, hasta la IP. Cambian la API y la app. El APK, la base
y nginx no cambian. Está probado contra un Wispro simulado: falta la primera alta real, y por
eso **solo la ve quien administra**.

- **Altas pendientes**, arriba de las órdenes: los contratos de Wispro a los que les falta la
  ONT o la MAC. Cada una dice qué le falta, también si son datos del contrato.
- **Dar el alta:** se elige la ONT entre las que la OLT ve sin autorizar. El servidor la
  autoriza, espera que Wispro traiga la MAC de la WAN (o se carga a mano) y actualiza el
  MikroTik. Sigue aunque se cierre la app, y si algo falla dice qué y se retoma desde ahí.
- **Caja NAP** del contrato, a elegir entre las más cercanas.
- No borra contratos ni desautoriza ONT. La API de Wispro no dice si la ONT ya tomó la IP:
  hay que comprobar que navega. El WiFi todavía se carga como hasta ahora.
- **Corregido:** el enlace de un reclamo cerrado decía «Wispro no entregó las notas de esta
  orden».

## 0.25.0 · 28/12/2026

La app de los técnicos también completa y cierra reclamos. Cambian la API y la app. El APK,
la base y nginx no cambian.

- **Cerrar un reclamo:** se escribe qué se hizo, con imágenes si hace falta, y se confirma. En
  Wispro queda «Cerrado». Si tiene una orden abierta, avisa que primero hay que cerrarla.
- **Lo escrito en un reclamo se agrega al final de su descripción**, con fecha, firma y enlace
  a las imágenes: la API de Wispro no recibe comentarios ni imágenes de un ticket.
- **Los reclamos finalizados siguen en la lista hasta que se cierran.** Al terminar la última
  orden, Wispro pasa el reclamo a «Finalizado», y la app dejaba de mostrarlo.
- **Notas de una orden:** se leen con la orden. Pedirlas aparte daba «respondió 500».

## 0.24.0 · 28/12/2026

El técnico completa la orden desde la app y la cierra. Cambian la API, la app, el respaldo y
el APK (1.1). Sin cambios en la base ni en nginx.

- **Completar una orden:** notas e imágenes, desde la cámara o la galería. Lo que se está
  escribiendo queda en el teléfono si la app se cierra, y las imágenes que no se pudieron
  subir se reintentan.
- **Cerrar una orden:** se elige si se resolvió o no y se escribe qué se hizo; pide confirmar.
  En Wispro queda **finalizada**, con la firma del técnico y el usuario de traza. Antes se
  vuelve a leer la orden: si ya no está abierta, no se escribe. Si Wispro no contesta, se
  avisa y no se repite solo.
- **Las notas quedan en Wispro; las imágenes, en traza** (`data/fotos`): la API de Wispro no
  las recibe. La nota lleva el enlace para verlas, con un usuario de traza. Se achican en el
  teléfono y no llevan la ubicación de la cámara. Hasta 20 por orden.
- **API:** `GET /api/tecnicos/orden`, `POST /api/tecnicos/nota` y `/terminar`, y
  `GET`, `POST` y `DELETE /api/tecnicos/foto`. Puede usarlas quien vea la red.
- **Respaldo:** las imágenes van a `respaldos-ftth/fotos`, solo las nuevas.
- **APK 1.1:** abre la cámara y la galería (la 1.0 no). Se instala encima de la anterior.

## 0.23.0 · 28/12/2026

En la app de los técnicos se puede abrir cada cosa. Cambian la API y la app; el APK y la
base no. Sigue sin escribir nada.

- **Tocar una tarjeta** (orden, reclamo, cliente o caída) la abre con toda su información.
  «Volver» y el atrás del teléfono llevan a la lista, en el mismo lugar.
- **Orden y reclamo:** estado, técnico, fechas, categoría, prioridad, vencimiento y
  descripción, y se pasa de uno al otro.
- **Cliente:** teléfono, dirección y referencia, caja y puerto, PON, ONT, IP, señal, última
  lectura y última caída. La caída abierta trae la ficha, con «Llamar» y «Cómo llegar».
- **API:** la agenda suma `creado`, `categoria`, `prioridad` y `vence`, y la ficha `ip`,
  `alta` y `referencia`.

## 0.22.1 · 28/12/2026

La app de los técnicos con el Wispro real. Cambian la API y la app. Sin cambios en la base.

- **Órdenes de alta:** apuntan a un prospecto, no a un contrato, y salían «Sin cliente
  vinculado». Ahora muestran el nombre, el teléfono, la dirección y «Cómo llegar» del
  interesado, y dicen que todavía no tiene contrato. Si el prospecto ya tiene contrato, se
  muestra la ficha del contrato. Si Wispro no entrega los prospectos, el resto se ve igual.

## 0.22.0 · 28/12/2026

La app de los técnicos, primera etapa: consulta desde el teléfono, en `/app/`. No escribe
nada en Wispro ni en la OLT. Cambian la API, el visor y la configuración de nginx. Sin
cambios en la base.

- **`/app/`**: órdenes sin terminar por día, reclamos abiertos, buscador de clientes y
  caídas de ahora, con la dirección, la caja, la potencia, «Llamar», «WhatsApp» y «Cómo
  llegar». Cada técnico elige quién es y queda recordado en ese teléfono. Se agrega a la
  pantalla de inicio en Android y en iPhone.
- **API:** `GET /api/tecnicos/agenda` y `GET /api/tecnicos/clientes`, solo de las redes que
  el usuario puede ver. Wispro se lee a lo sumo una vez por minuto. Si no contesta una de
  las lecturas (órdenes, reclamos o empleados) se muestran las otras y se avisa.
- **APK de Android** (`android/`): abre `/app/` como una app, sin Gradle ni bibliotecas de
  terceros (`android/armar.sh`). Lo que cambia en el servidor se ve sin reinstalarlo. No se
  probó todavía en un teléfono.
- **Entrada:** sin sesión, `/app/` lleva a la página de entrada y vuelve a la app.
- `herramientas/muestras-tecnicos.py`: muestra cómo responde Wispro a órdenes, reclamos y
  empleados, sin datos personales. Se corrió con el
  Wispro real el 28/12: los campos son los esperados.

## 0.21.0 · 28/12/2026

LOS en vez de «sin luz», y las caídas «sin causa» dicen algo. Cambian la lectura de la
OLT, la API y el visor. Sin cambios en la base (la columna `motivo` de los cortes suma
un valor).

- **«Sin luz» pasa a llamarse LOS** en todo traza: el resumen de la OLT, las caídas, los
  puertos PON, el botón «Caídos», las novedades y los textos del bot.
- **Cortadas:** traza lee de la OLT qué ONT están desactivadas (hwGponDeviceOntControlActive,
  una columna más por vuelta; así cortaba el servicio el sistema viejo). Una ONT
  desactivada, o cuya última caída fue «deactive ONT success», va a un grupo nuevo,
  «Cortadas», en vez de «sin causa». Su causa dice «desactivada en la OLT» (y la que
  tenía antes, si era otra). Un corte ya abierto que resulta desactivado pasa a «corte»
  sin abrir otro. Las que la OLT apagó sola (por un lazo o un ataque de broadcast) no
  son cortes.
- **Sin causa, con su dato:** cada caída sin causa dice lo que informó la OLT, en
  castellano: «la reiniciaron desde la OLT», «se volvió a registrar», «la OLT la apagó
  por un lazo en la red del cliente», «la reiniciaron con el botón de la ONT», o «la OLT
  no informa la causa». También al copiar la lista para el grupo.
- API: los resúmenes de puertos y de ONT suman `cortadas`; las caídas y los
  reincidentes, `corte`.

## 0.20.0 · 21/12/2026

A qué puerto PON pega cada NAP. Cambia solo el visor: sin cambios en la API ni en la base
(el dato anotado va en los `datos` de la NAP, como los demás campos).

- **Ficha de la NAP: «Puerto PON».** El de la mayoría de sus ONTs (lo que se lee de la
  OLT: las de sus contratos de Wispro; si no, las de los clientes que cuelgan de ella en el
  mapa; si no, los clientes cuya NAP en Wispro se llama igual) — «0/15/0 · según 7 ONTs».
  Si no tiene ONTs leídas, lo anotado a mano («· anotado») y si no, lo que diga Wispro
  («· según Wispro»). Avisa si sus ONTs están en más de un puerto o si lo anotado o lo de
  Wispro no coincide con lo leído.
- **Campo nuevo de la NAP, «Puerto PON (anotado)»**, para la NAP que todavía no tiene
  clientes (la primera ONT que se conecta aparece en `display ont autofind` con su puerto).
  Se guarda como `0/15/0` (acepta `GPON 0/15/0`, con espacios); otra cosa no se guarda.
- **Buscador de arriba:** un puerto (`0/15/0`) muestra primero las NAP que pegan en él; y
  el resultado de una NAP dice su PON. **Cartel** al pasar el mouse sobre una NAP: su PON.
  **Panel «Caídos»** con un puerto: «NAP en 0/15/0: …».
- Prueba en navegador nueva: `pruebas/navegador/pon-nap.mjs`.

## 0.19.0 · 20/12/2026

Los clientes caídos en el mapa, y el buscador encuentra clientes por nombre. Cambia
el visor y suma dos campos a `/api/integracion/estados`. Sin cambios en la base.

- **Botón «Caídos»** en la barra de arriba, con la cantidad de clientes caídos de la
  red. Al tocarlo el mapa deja solo los clientes caídos (el resto de la red se ve
  igual) y se abre un panel: Todos / Caídos / Sin luz / Sin energía / Sin causa, con
  sus cuentas, y un casillero que va filtrando mientras se escribe:
  una potencia (`-27`, `27`, `< -26,5`: los en línea que reciben eso o menos), un
  puerto PON (`0/13/2`), una NAP (`NAP 12`, `nap12`; dice qué NAP coincidieron) o el
  nombre, la calle o el contrato de un cliente. Se combina con el motivo (caídos
  sin luz de la NAP 12). Lista los primeros para ir a uno, «Ver todos en el mapa»
  encuadra a todos, «Quitar filtro» vuelve a mostrar todo. Mientras está abierto, el
  estado de las ONT se vuelve a leer cada 30 s.
- **Buscador de arriba:** encuentra clientes sin importar el orden de las palabras
  ni los acentos (`pablo lezcano` encuentra a «LEZCANO PABLO»), también por número
  de contrato, NAP o serie de la ONT, y muestra lo que coincide mientras se escribe
  (Nominatim sigue siendo solo con Enter). De un cliente dice cómo está su ONT, y
  «Mostrar en el mapa solo estos clientes» deja en el mapa solo los que coinciden.
- `/api/integracion/estados`: cada cliente trae `motivo` (si está caído: `fibra`,
  `energia` u `otra`, como en el tablero) y `nap` (el nombre de su NAP en Wispro).

## 0.18.1 · 20/12/2026

- Cuando Wispro rechaza algo, el mensaje dice qué campo ("capacity: blank" en vez de
  "blank"). Al crear una NAP, si Wispro rechaza los dos formatos, se muestran las dos
  respuestas (antes solo la segunda, que escondía lo que faltaba).
- **Crear NAPs en el Wispro real:** Wispro exige `capacity` mayor que 0. Las cajas
  sin bocas cargadas en traza van con 16 (se corrige después en Wispro o en traza).
  El reintento con los campos dentro de «nap» se hace solo si Wispro no vio el nombre.

## 0.18.0 · 20/12/2026

Sincronización con Wispro, como servicio: los clientes de Wispro aparecen solos
en el mapa y se mantienen al día, y las cajas del mapa pasan a Wispro. Cambian la
API, el comando `integraciones` y la ficha del cliente. Sin cambios en la base.

- **Rutina `sincronizador`** dentro de la API, red por red
  (`integraciones sincronizar RED on [--cada S] [--naps]`, cada 120 s por
  defecto, 60 como mínimo). Cada vuelta lee Wispro y no le pide nada a la OLT.
  Agrega los contratos que faltan (también los que todavía no tienen caja, y
  los sin ubicación al lado de su caja), vincula por ONT o número de contrato,
  lleva a los vinculados los cambios de Wispro (nombre, estado, caja, ONT,
  dirección, ubicación si nadie los movió) y marca las bajas sin borrar.
  Una vuelta sin cambios no gasta versión.
- **Cajas de traza a Wispro:** `integraciones naps-a-wispro RED [--aplicar]
  [--limite N]` y, con `--naps`, la rutina (hasta 20 por vuelta). Las del
  mismo nombre solo se vinculan; las que tienen cerca una NAP de Wispro de
  otro nombre no se crean.
- Cuidados (de la revisión): lo corregido a mano en traza deja de venir de
  Wispro; un cliente borrado a mano no vuelve; una lectura incompleta de Wispro
  no toca nada; no se crean NAPs si Wispro deja de listar una vinculada, ni
  desde dos procesos a la vez; una NAP rechazada no frena a las demás.
- `GET /api/integracion/sincronizacion?red=N`: la última vuelta.
- Ficha del cliente: «En Wispro» (estado del contrato) y «Ubicación aproximada».
- Probado: 127 pruebas de Python (24 nuevas en `test_sincronizacion.py`, con un
  Wispro falso que acepta POST) y las 6 de Node. Falta probar contra el Wispro
  real la creación de NAPs (`--aplicar --limite 1`).

## 0.17.0 · 20/12/2026

Las caídas de ONT corte por corte, para darles seguimiento y para que el bot de
técnicos avise por WhatsApp. Cambian la API y el visor; `olt.db` suma cuatro
tablas (se crean solas). Vale para las OLT que traza lee por su cuenta
(Carcarañá); las redes que se leen del panel muestran lo caído en «ONT».

- **Detector de cortes en cada lectura (cada minuto).** Cada lectura de la OLT
  se compara con la anterior: un corte abre cuando una ONT cae (con la hora
  que dice la OLT, si es creíble), cierra cuando vuelve y guarda su motivo
  (sin energía, sin luz, sin causa). Ve también los **cortes breves** que
  empiezan y terminan entre dos lecturas (la OLT anotó una caída nueva y la
  ONT sigue en línea). Si la OLT se reinicia, lo que cae en esa pasada queda
  marcado «reinicio de la OLT» y no se avisa. A la OLT no se le pide nada
  nuevo: las mismas columnas de siempre.
- **Pestaña «Caídas»**, segunda del tablero, con la cuenta de las caídas de
  ahora. Tres vistas: **Ahora** (lo que cayó junto en un mismo PON arriba; cada
  caída con su motivo y color, cuánto lleva, cliente, contrato, dirección,
  PON:ONT y NAP; filtro por motivo, buscador, orden; lo nuevo se resalta;
  «Copiar la lista» para el grupo de técnicos; se actualiza sola cada 30 s),
  **Bitácora** (24 h, 7 o 30 días, con inicio, fin y duración; «Copiar» y
  «Bajar CSV» para Excel) y **Reincidentes** (3 o más cortes en un día, o 6
  en una semana). Tocar una caída abre su ONT con la historia.
- **API para el bot:** `GET /api/olt/cambios?red=N&desde=CURSOR` devuelve lo
  que abrió y cerró después del cursor, con cliente y dirección; también
  `/api/olt/caidas` y `/api/olt/caidas.csv`.
- Probado: 103 pruebas de Python (18 nuevas en `test_caidas.py`: las reglas del
  detector, reinicio, ONT quitada o que pasa a otra OLT, dos OLT con el mismo
  nombre, el contador de encendida que da la vuelta, poda, y contra la OLT de
  mentira: caer, volver, corte breve, permisos, CSV, cursor) y 6 de Node (`caidas.test.mjs`
  nueva), escritas antes del código. En Chromium, escritorio y teléfono, la
  pestaña con datos de mentira (36 comprobaciones). Una revisión aparte encontró
  4 defectos (dos en el detector, dos en el visor): corregidos, cada uno con su
  prueba antes. Falta ver la lectura de la OLT real.

## 0.16.2 · 20/12/2026

- **Las caídas, separadas por causa, a un clic.** En el resumen de la OLT,
  dentro de «sin señal», cada causa («3 sin luz», «12 sin energía», «32 sin
  causa») es su propio botón y lleva a la pestaña ONT con solo esas. En la
  pestaña ONT, con «Sin señal» elegido aparece una segunda fila, «Por qué:
  Todas · Sin luz · Sin energía · Sin causa», cada una con su cuenta; la
  cantidad de la lista («12 de 986 ONT») la respeta. Al elegir otro estado se
  vuelve a todas las causas. El renglón de una ONT caída dice siempre la
  causa, también «sin causa». La API ya mandaba la causa de cada ONT: cambia
  solo el visor.
- Probado: `node pruebas/causas.test.mjs` (nueva) y las 4 de Node de antes, y
  en Chromium (escritorio y teléfono) el tablero con una OLT de mentira de 47
  caídas (3 / 12 / 32): cada botón y cada chip filtra lo que dice, el foco
  queda en el chip y no hay errores en la consola.

## 0.16.1 · 06/12/2026

- **El chasis de la OLT no se pierde.** Al instalar 0.16.0 la API se reinició
  y, en su primera lectura completa, la OLT de Carcarañá no contestó a tiempo
  la tabla de sus placas: el tablero mostró los slots sin nombre y sin el
  dibujo del chasis hasta la próxima lectura completa buena. Ahora, si una
  lectura completa no trae las placas, quedan las de la lectura anterior; y
  las de la última lectura buena se guardan en `data/olt-placas.json`, así que
  después de reiniciar la API el chasis se sigue viendo (con el aviso «se
  muestran las placas de la lectura anterior»). Lo mismo con la óptica de los
  puertos PON. Cambia solo la API.

## 0.16.0 · 06/12/2026 · commit 99143a1

Cortar un cable para cambiar el trazado de un pedazo sin tocar el resto, volver
a unirlo, y la luz animada en la carta y en el mapa. Cambian la API y el visor;
la base no cambia.

- **Cortar un cable.** En la ficha de un cable, "Cortar" y un toque sobre el
  cable donde va el corte. Si ahí hay una caja, NAP, botella o nodo, se corta
  en ella; si es un poste o un punto suelto, se agrega una botella (en el
  poste, colgada de él). El primer pedazo sigue siendo el mismo cable y el
  segundo es uno nuevo con las mismas fibras ("T1 (2)"); las fibras que
  pasaban de largo quedan empalmadas en el corte, y las uniones de más
  adelante y la disposición de las cartas pasan al cable nuevo: la luz, la
  señal y la traza siguen igual. Después cada pedazo se edita por separado
  (trazado, tipo, notas). La reserva del cable queda en el primer pedazo.
- **Unir dos cables.** La ficha de un cable ofrece unirlo con los que terminan
  donde termina él (mismas fibras, fibras por tubo y colores). Antes de unir
  dice cuántos empalmes de fibra con fibra se quitan (esas fibras pasan de
  largo), cuántas fibras sueltas van a quedar pasando y qué uniones quedan.
  Si uno estaba dibujado al revés, se da vuelta. Si ahí estaba la botella
  que puso un corte y queda vacía, se quita.
- **La luz animada en la carta.** El botón "Luz" de la carta (se recuerda en
  el navegador): los pelos que llevan la potencia de una placa de OLT (la que
  emite el puerto leído o la cargada en la placa) corren en el sentido de la
  luz y cada unión dice sus dBm; lo demás queda atenuado.
- **Y en el mapa.** Con la señal prendida, los cables con la potencia de una
  placa se mueven (antes solo los que tenían tráfico) y de cerca dicen con
  cuánto llegan y cuántos pelos llevan.
- **API.** `POST /api/cables/ID/cortar` y `POST /api/cables/unir`.
- Probado: 84 pruebas de Python (cortar en una botella, en un poste y en un punto
  suelto; unir, también uno dado vuelta; lo que no se deja), y en Chromium
  `corte.mjs` (escritorio, teléfono y claro) y las 19 corridas de antes.

## 0.15.0 · 05/12/2026 · commit 86a3790

Lo que el mapa de SmartOLT tiene y traza no tenía: la traza de una caja al
nodo, filtrar lo que se ve, contar lo que hay en una zona, el cartel de una
NAP al pasar el mouse, y la ubicación de las cajas comparada con Wispro.
Cambia el visor y, en la API, la lista de las cajas (suma los contratos de
cada una); la base no cambia.

- **Traza al nodo.** En la ficha de una NAP, una caja, una botella o un
  cliente, el botón "Traza al nodo" marca en el mapa el camino hasta el nodo
  y la ficha lo cuenta: si las cartas de empalme llevan la luz de una OLT
  hasta ahí, es la fibra de verdad (de qué puerto PON sale, por qué cables y
  fibras, por qué botellas y cajas pasa y con cuánto llega); si las fibras
  todavía no están unidas, el camino más corto por los cables dibujados, y
  lo dice; si no hay cables hasta el nodo, también. Se copia como texto.
- **Filtros.** Un menú nuevo en la barra: cuántos elementos de cada tipo hay
  en la red y cuántos metros de cada tipo de cable, con una casilla para
  ocultar cada uno del mapa (lo oculto no se toca ni lleva la señal encima).
  Se recuerda en el navegador; el botón avisa cuántos tipos hay ocultos.
- **Contar en una zona.** Desde el menú de filtros: un rectángulo que se
  arrastra con el mouse (o dos esquinas, con el dedo), o lo que se ve en la
  pantalla. La ficha de la zona dice cuántos nodos, NAP, cajas, botellas,
  clientes, postes y reservas hay; los metros de cable que quedan adentro,
  por tipo, y los de fibra; las bocas de las NAP (en total, ocupadas, libres,
  NAP llenas) y sus clientes en línea; los splitters y las uniones; y la
  lista de las cajas. Se copia como texto.
- **El cartel de una NAP al pasar el mouse** (en la computadora): sus bocas
  ocupadas y libres, su NAP de Wispro, la potencia promedio y cada cliente
  con su contrato, su puerto y la potencia que recibe su ONT. El puerto sale
  de Wispro si la cuenta lo carga en el contrato; si no, de la carta.
- **La ubicación de las cajas en Wispro.** La ficha de una NAP dice si está
  donde la tiene Wispro, a cuántos metros si no, y la trae a esa ubicación
  con un toque (los cables pegados la siguen); si Wispro no la tiene ubicada,
  copia latitud y longitud para cargarlas en Wispro. Cualquier ficha copia
  su posición. En una zona: las cajas que Wispro no tiene ubicadas o tiene en
  otro lugar, para copiarlas todas como tabla o traerlas todas juntas.
- **API.** `GET /api/integracion/cajas` suma, por caja, sus contratos (número,
  cliente, estado, puerto de la NAP si Wispro lo tiene, y la lectura de su
  ONT). La ubicación de la NAP en Wispro ya venía.
- **Arreglos de paso.** Con un menú de la barra abierto, la barra va encima
  de la ficha (en la computadora el menú de capas podía quedar debajo de la
  ficha; en el teléfono, debajo de la hoja que sube).
- Probado: 83 pruebas de Python, 4 de Node (`zona.test.mjs` nueva y la traza
  en `fibras.test.mjs`) y 19 corridas en Chromium (`filtros.mjs` nueva, en
  escritorio, teléfono y aspecto claro; las de antes, sin cambios). No
  probado contra el Wispro de verdad: si alguna cuenta carga el puerto de la
  NAP en el contrato, con qué nombre lo entrega su API.

## 0.14.1 · 28/11/2026 · commit 37e6d8b

Un arreglo de 0.14.0 para las pantallas táctiles, encontrado al revisar las
capturas del teléfono antes de que se instalara. Solo el visor.

- **En el teléfono, lo tocado ya no queda marcado.** Los botones cambian de
  fondo cuando el mouse está encima. En una pantalla táctil ese fondo quedaba
  puesto en lo último que se tocó, hasta tocar otra cosa: con la barra de
  0.14.0, un botón recién apagado ("Señal", "Editar red") parecía prendido, y
  los del zoom quedaban marcados. Pasaba desde antes con una fila de la lista
  de ONT que se cerraba o un puerto de la placa de la OLT en la carta, que
  seguían viéndose elegidos. Ahora ese fondo vale solo donde hay mouse, y lo
  que se aprieta se marca mientras se lo aprieta, con el mouse o con el dedo.
- Probado como 0.14.0 (82 pruebas de Python, 3 de Node y 16 corridas en
  Chromium), con las comprobaciones nuevas en `barra.mjs`; en las capturas de
  escritorio de antes y de después del cambio la interfaz es la misma. No
  probado en un teléfono de verdad: ahí, que lo apretado se marque depende
  del navegador.

## 0.14.0 · 28/11/2026 · commit 025e94c

La interfaz, más chica y más prolija: una barra arriba con todo a mano, letra
y botones más chicos, bordes de un pixel, y aspecto oscuro o claro. No cambia
nada de lo que se guarda ni de la API: es solo el visor.

- **Una barra arriba.** A la izquierda, la red en uso, el buscador y "Ver toda
  la red"; a la derecha, lo que se prende o se abre con un toque: **Señal**,
  **OLT**, **Capas**, **Editar red** y la sesión, cada uno con su dibujo y su
  nombre (en pantallas angostas, solo el dibujo). Antes estaba repartido: el
  buscador arriba, las herramientas a la izquierda, la señal y la OLT a la
  derecha y los mapas de base abajo.
- **Editar red.** Las herramientas para cargar (Ver, Nodo, Poste, Caja, NAP,
  Botella, Cliente, Reserva y Cable) van en una fila debajo de la barra y se
  muestran o se guardan con "Editar red": guardadas, el mapa queda limpio para
  mirar. Se recuerda en cada navegador. Con ellas guardadas, desde la ficha de
  cada cosa se sigue pudiendo editar, mover y borrar.
- **Capas.** El mapa de base (Calles, Híbrido, Satélite, IGN) y las ortofotos
  pasan al menú "Capas" de la barra; ya no ocupan el borde de abajo.
- **La sesión y el aspecto.** El botón con el nombre de quien entró abre
  Usuarios (quien administra), Salir y el aspecto de la página: **oscuro** (el
  de siempre al abrir) o **claro**. Se recuerda en ese navegador y vale
  también para la página de entrada. Ya no depende de cómo esté puesto el
  sistema del teléfono o de la computadora.
- **Todo más chico y más definido.** La letra base baja de 15 a 12,5 px (13,5
  en pantallas táctiles) y todos los textos, en proporción. Los botones y los
  campos pasan de entre 34 y 40 px de alto a 28 (24 los de las listas); en
  pantallas táctiles quedan en 38 y 32, para el dedo. Los paneles llevan borde
  de un pixel y esquinas más chicas, y la ficha es más angosta. Los botones
  dejan el borde de tinta: borde fino, el principal lleno en azul, y lo
  elegido (una herramienta, una pestaña, una opción) teñido de azul; el
  naranja queda para avisos y para lo que borra. Lo mismo en la carta de
  empalme (cabecera, pie, renglones de fibras y puertos más bajos, fibras
  dibujadas más finas), en el tablero de la OLT (cifras, pestañas, tablas y
  botones) y en la página de entrada.
- **Los datos de un renglón, bien separados.** En toda la interfaz los datos
  van separados por un punto medio ("6 clientes · 5 en línea"). La letra de la
  interfaz (Overpass) trae ese signo sin ancho y el punto quedaba pegado a lo
  que sigue ("6 clientes ·5 en línea"); pasaba desde la primera versión. Ahora
  ese signo sale de un archivo de letra propio, de 1 KB, con el mismo dibujo y
  su ancho (cómo se hizo, en `LICENCIAS.md`).
- **En el mapa.** Los íconos de los elementos, los cables y los rótulos son un
  poco más chicos y de borde más fino. El zoom y la ubicación van abajo a la
  derecha y se corren al abrirse la ficha (en el teléfono quedan arriba,
  debajo de las barras, donde no los tapa la ficha); las fuentes del mapa
  quedan en una pastilla que se despliega con su botón (en el teléfono,
  mientras está desplegada ocupa el renglón de abajo y la escala le deja el
  lugar: vuelve al mover el mapa). La leyenda de la señal va arriba a la
  izquierda y los avisos salen debajo de las barras.
- **Ver toda la red.** Botón nuevo junto al buscador: encuadra todo lo
  cargado, sin que lo tapen las barras ni la ficha.
- **En el teléfono.** El buscador es la lupa de la barra y se despliega sobre
  ella al tocarla; el nombre de la red ocupa lo que queda. Las herramientas
  llevan el dibujo arriba y el nombre abajo y entran las nueve a lo ancho
  (también en 360 px; en 320, solo los dibujos). En el iPhone los campos
  llevan letra de 16 px, que es lo que evita que la página se agrande al
  escribir en ellos.
- Probado: 82 pruebas de Python, 3 de Node y 16 corridas en Chromium (las 14
  de antes, que pasan sin cambiar lo que miran, y `barra.mjs` en escritorio y
  en teléfono), más todas las pantallas miradas una por una en los dos
  aspectos. No probado: un teléfono de verdad (el tamaño de la letra a la luz
  del día, el iPhone) ni Safari o Firefox.

## 0.13.0 · 15/11/2026 · commit 2db614f

Las placas de la OLT del nodo, vinculadas con las placas reales; lo que
alimenta cada puerto, en el mapa; y zoom en la carta también en columnas.

- **Vincular la placa del nodo con la placa real.** En la carta de empalme de
  un nodo, la placa de la OLT (el bloque oscuro con sus puertos PON) se puede
  vincular con una placa de verdad de una OLT que traza lee en esa red, del
  panel o leída directo: tocándola, "Vincular con la placa real" (o "Editar")
  pregunta **qué placa de la OLT es** y ofrece sus placas PON ("OLT - CARCA ·
  0/13 · H805GPFD · 16 puertos"). Las uniones ya hechas no se tocan. Con
  "Ninguna: la cargo a mano" se desvincula.
- **Agregar placa de OLT** (antes "Agregar OLT") pregunta lo mismo y ya viene
  con la primera placa real que falta en el mapa: toma sus puertos, su
  numeración y un nombre ("OLT - CARCA 0/13"). Una placa real va una sola vez
  por red: las que ya están no se ofrecen, y la API tampoco las acepta dos
  veces. Sin una OLT leída en la red se carga a mano, como antes.
- **Cada puerto, con lo que se lee de él.** Vinculada, cada puerto es el PON
  de verdad ("0/13/2") y muestra sus ONT en línea sobre las que tiene
  ("37/40"), en verde, en naranja (alguna recibe al límite o se quedó sin luz)
  o en rojo (cayeron varias juntas, o todas); también los puertos que todavía
  no están unidos a ninguna fibra, así se ve cuáles falta cablear en el mapa.
  Al tocarlo, el pie dice cuánto emite, cuánto reciben sus ONT, por qué
  cayeron las otras y el tráfico, con "Ver sus ONT" (el tablero de la OLT en
  ese puerto, encima de la carta: al cerrarlo se vuelve). La placa dice de qué
  placa real es, sus ONT y hace cuánto se leyó; con la carta abierta la
  lectura se renueva sola cada minuto.
- **La potencia estimada parte de lo que emite cada puerto.** Si la OLT
  informa cuánto emite el módulo de cada puerto (las leídas directo), la
  potencia estimada en fibras, cajas, recorridos y clientes sale de ese valor,
  puerto por puerto, y el recorrido lo dice ("el puerto emite 5,3 dBm, leído de
  la OLT"). La potencia cargada en la placa queda para los puertos que no lo
  informan (las OLT del panel sin su conexión cargada).
- **La señal usa la lectura del puerto.** Mientras la luz no pasó por un
  splitter lleva todas las ONT del puerto: la troncal se ve con tráfico
  aunque ningún cliente del mapa esté cruzado con su ONT, y si el puerto se
  queda sin ninguna ONT en línea, todo lo que cuelga de él se ve caído (en el
  mapa, en la carta y en la ficha del cable). Después del splitter sigue
  valiendo lo que dicen las ONT de los clientes cruzados.
- **Lo que alimenta un puerto, en el mapa.** "En el mapa", en el pie de la
  unión de un puerto PON (también en una placa sin vincular): quedan marcados
  todos los cables por los que va su luz, y la ficha dice por qué cable sale,
  hasta dónde va sin dividirse y con cuánto llega ahí, y cuántos cables,
  cajas y clientes alimenta. Si el puerto se quedó sin ONT en línea, dice
  dónde buscar el corte ("está en ese primer tramo, entre NODO y BOT-1"); si
  cayeron varias juntas y el resto sigue, que está después, en una rama.
- **En el tablero de la OLT.** En *Equipos*, cada placa PON dice en qué nodo
  del mapa está (o que falta agregarla) y cada puerto lleva a su lugar en la
  carta de ese nodo o a lo que alimenta. Las novedades de un puerto (caído,
  ONT que cayeron juntas, potencia que bajó) dicen por dónde sale ese puerto
  en el mapa aunque sus clientes no estén cruzados, y "Ver en el mapa" lo
  marca.
- **Zoom en la carta, también en columnas.** Los botones − y + (abajo a la
  derecha), dos dedos en el teléfono (se agranda la carta, no la página) o
  Control y la rueda; el porcentaje vuelve al 100 % y "Ajustar" hace entrar
  toda la carta. El diagrama entero se achica o se agranda como una imagen,
  con las uniones en su lugar, y se puede seguir uniendo y acomodando con
  zoom. En libre ya estaba; ahora los botones son los mismos en los dos modos.
- **En el teléfono**, un costado de la carta sin cables ya no ocupa lugar (lo
  usan los equipos y el otro costado), y "Guardar" y "Cancelar" de los
  formularios de la carta quedan a la vista aunque el formulario sea alto.
- Arreglos menores: "3 de 16 puertos usados" (decía "usadas"); el puerto de la
  OLT que se señala o se elige ya no queda con el texto blanco sobre fondo
  claro.
- **Las pruebas en navegador no informaban los errores de la página** en las
  que abren más de una sesión (`humo`, `olt-historia`, `equipos`): la lista de
  errores se copiaba al abrir, cuando todavía estaba vacía. Ahora se juntan al
  final. Al corregirlo no apareció ningún error escondido en lo que ya estaba
  publicado; sí uno de este kit (Control y la rueda en columnas), ya corregido.
  Prueba nueva: `placas.mjs`.
- API: en los equipos de tipo `olt`, `datos.olt` (el nombre de la OLT),
  `datos.olt_id` (su número en traza) y `datos.placa` ("0/13"); se validan y
  una misma placa real no se acepta dos veces en una red (409).
  `GET /api/integracion/estados` suma `olts`: las placas PON de cada OLT de la
  red con lo que se lee de cada puerto (estado, emite, tráfico, ONT, en línea,
  causas de caída, cuánto reciben).
- Sin cambios en el esquema de datos. Las placas ya cargadas quedan como
  están hasta que se las vincule. Volver a 0.12.5: `git checkout f659cde` y
  `./instalar.sh` (las placas vinculadas se verían como cargadas a mano: el
  vínculo queda guardado y esa versión no lo usa).

## 0.12.5 · 14/11/2026 · commit 0eb8c5e

La placa de la OLT vuelve a su lugar en la carta de empalme del nodo.

- Desde 0.11.0, en la carta de empalme de un nodo la placa de la OLT (el
  bloque oscuro con sus puertos PON) no se dibujaba donde va. En *Columnas*
  quedaba fija sobre el borde izquierdo de la pantalla: tapaba el título de la
  carta, no se movía al desplazarla, los puertos que no entraban en la
  pantalla no se alcanzaban y, con varias placas en el nodo, quedaban una
  encima de otra. En *Libre* se veía solo su nombre, con los puertos sueltos
  sobre la bandeja. Lo causaba una regla de estilo del tablero de la OLT, que
  usaba la clase `olt`, la misma que lleva ese bloque: ahora esa regla es solo
  del tablero (`#olt`).
- Era solo el dibujo: las placas, sus puertos y las uniones cargadas están
  como se guardaron.
- Las pruebas en navegador abren ahora la carta del nodo y comprueban que la
  placa esté adentro de la carta, debajo del título y con sus 16 puertos, en
  los dos modos (con la regla vieja fallan).
- Sin cambios en la API ni en los datos. Volver a 0.12.4: `git checkout
  55deb90` y `./instalar.sh`.

## 0.12.4 · 14/11/2026 · commit b803ade

Los lugares del chasis que la OLT no informa, y cuál placa de control trabaja.

- En el dibujo, un slot sin placa que no es de servicio dice para qué es ese
  lugar: energía, control, subida o interfaz universal.
- Si la OLT no informa ninguna placa de energía (una MA5680T de verdad no las
  registra: ni por SNMP ni en `display board`), sus lugares ya no se muestran
  vacíos: dicen "energía" con otro trazo, y el resumen del equipo aclara que
  la OLT no informa sus placas de energía y en qué slots van. Si informa
  alguna, el otro lugar se muestra vacío, como antes.
- De las dos placas de control se dice cuál es la activa y cuál la de
  reserva, y de cada placa, su temperatura (al tocarla, en *Equipos*). En una
  OLT leída directo sale de la tabla de slots (`hwSlotWorkMode` y
  `hwSlotTemperature`); en una del panel, del estado que informa el panel.
  API: `modo` (`activa` o `reserva`) y `temperatura` en cada placa de
  `GET /api/olt`.
- El tráfico de los puertos PON de 0.12.3 quedó comprobado en una MA5680T de
  verdad con `herramientas/muestras-snmp.py --red N`: los contadores estándar
  de 64 bits de sus puertos GPON no se mueven y los de la tabla de Huawei sí,
  y lo que baja por todos los puertos PON (1,72 Gb/s) coincide con lo que
  entra por el puerto de subida (1,73 Gb/s). La tabla se lee en 0,6 s.
- La OLT de mentira de las pruebas en navegador es ahora como la MA5680T leída
  de verdad: de 19 pulgadas, cuatro placas GPON de 16 puertos, sin placas de
  energía informadas y con el tráfico de sus puertos PON en la tabla de Huawei.
- Sin cambios en los datos. Volver a 0.12.3: `git checkout 891c0a9` y
  `./instalar.sh`.

## 0.12.3 · 14/11/2026 · commit 9c3053b

El tráfico de los puertos PON de una MA5680T (y su familia), después de la
primera lectura de una OLT de verdad.

- En la MA5600T, la MA5680T y sus hermanas, los contadores estándar (IF-MIB)
  de los puertos GPON no se mueven: el tráfico de cada puerto PON daba
  "0 b/s". Ahora se lee también la tabla de Huawei con lo que pasó por cada
  puerto PON (`hwGponOltEthernetStatisticTable`: octetos recibidos y
  enviados) y se usa esa cuando se movió o cuando la estándar no dice nada.
  Los puertos de subida siguen saliendo de los contadores estándar. Son dos
  pedidos cortos más por lectura.
- `herramientas/muestras-snmp.py --red N` lee la OLT cargada en traza para
  esa red con su conexión guardada (no hay que escribir la dirección ni la
  comunidad, y no las muestra) y ahora dice qué informa la OLT de cada slot
  (nombre de la placa, estado, modo, temperatura) y el tráfico de cada puerto
  medido con cada contador (estándar de 64 y de 32 bits, y el de Huawei), para
  ver cuáles se mueven en ese equipo.
- Sin cambios en los datos. Volver a 0.12.2: `git checkout 36abe7b` y
  `./instalar.sh`.

## 0.12.2 · 13/11/2026 · commit 6729a3c

Corrige cómo se escribe el tráfico.

- Corregido: un tráfico de 100 o más que terminaba en cero se mostraba sin
  ese cero: 120 Mb/s aparecía como "12 Mb/s"; 300 Mb/s, como "3 Mb/s"; un
  puerto de 100 Mb, como de "1 Mb". Pasaba desde 0.12.0 en *Equipos* (el
  tráfico de cada puerto y la velocidad de los de subida), en la columna de
  tráfico de *Puertos PON* y en la escala de las curvas de tráfico. Los
  números guardados estaban bien: era solo cómo se escribían.
- Prueba nueva, sin navegador: `node pruebas/equipos.test.mjs` (cómo se
  escribe un tráfico y dónde va cada slot en el frente de cada chasis).
- Sin cambios en la API ni en los datos. Volver a 0.12.1: `git checkout
  2ff6514` y `./instalar.sh`.

## 0.12.1 · 13/11/2026 · commit b9e1d3b

Las OLT Huawei de la familia anterior a la MA5800 (MA5680T, MA5600T, MA5683T,
MA5603T y MA5608T) se reconocen y se dibujan con su chasis.

- Cuatro chasis nuevos, con la disposición de slots y las medidas de cada
  placa de la descripción de hardware de Huawei: MA5680T y MA5600T de 21
  pulgadas (23 slots: energía 21 y 22 sobre la interfaz universal 0, a la
  izquierda; servicio 1 a 8 y 11 a 18; control 9 y 10; a la derecha, las dos
  placas de subida, 19 arriba y 20 abajo; ventiladores arriba) y de 19
  pulgadas (21 slots: energía 19 y 20, control 7 y 8, subida 17 y 18);
  MA5683T y MA5603T (placas acostadas, ventiladores a la izquierda: servicio
  0 a 5, control 6 y 7, subida 8 y 9 lado a lado y, abajo, energía 10 y 11 e
  interfaz universal 12); MA5608T (servicio 0 y 1 arriba; abajo, control 2 y
  3 y la energía en 4, o en 4 y 5 si son dos placas de la mitad).
- El chasis se reconoce solo, por dónde están las placas de control y de
  energía y por su nombre (las H80x son de esta familia; las H90x, de la
  MA5800): SCU y MCU son de control; PRT y MPW, de energía; GIU y X2C, de
  subida; CIT, la interfaz universal. Si la OLT dice ser una MA5680T y no
  informa sus placas, no se adivina si es la de 21 o la de 19 pulgadas: se
  elige en "Modelo". En el formulario están los siete modelos nuevos.
- "Probar la conexión" dice el chasis por su nombre ("MA5680T de 21 pulgadas
  (ETSI)") y de dónde lo sacó; si se eligió otro modelo, lo avisa. Suma el
  identificador del equipo (sysObjectID).
- Si la OLT no responde por SNMP, la ayuda nombra el filtro de SNMP por
  dirección de Huawei (`sysman firewall snmp`), cómo se agrega el rango del
  servidor (`sysman ip-access snmp DESDE HASTA`) y la versión (v2c).
- Si a la OLT no le entra en una respuesta todo lo que se le pide de una vez
  (contesta "tooBig"), traza le pide de a menos filas en vez de dar la tabla
  por perdida.
- Corregido: la red esperaba a que el mapa de fondo terminara de cargar. Con
  el fondo del IGN o el satélite, que vienen de otros servidores, si ese
  servidor tardaba o no contestaba (o con poca señal en la calle), la red no
  aparecía hasta que llegaran sus imágenes. Ahora se carga apenas abre la
  página y se ve aunque el fondo no llegue.
- Corregido: si una OLT no entregaba la tabla de sus placas, solo se veía la
  primera placa con puertos; ahora se ven todas.
- Corregido: en las placas de subida, el texto de cada puerto ("sin módulo")
  se salía de su casilla; esas casillas ahora son más anchas.
- La tarjeta de cada OLT dice qué chasis se dibuja (API: `chasis_nombre` en
  cada equipo de `GET /api/olt`).
- Sin cambios en los datos. Volver a 0.12.0: `git checkout ed9a577` y
  `./instalar.sh` (0.12.0 no conoce los modelos nuevos: una OLT guardada con
  uno de ellos queda cargada y se sigue leyendo, pero dibujada con un chasis
  que no es el suyo).

## 0.12.0 · 13/11/2026 · commit af287bc

Las OLT se cargan desde el visor, traza las lee por su cuenta (SNMP) y cada
una se ve dibujada como es: el chasis con sus placas y sus puertos.

- Pestaña *Equipos* en el tablero de la OLT. Cada OLT de la red dibujada como
  es de frente, con la disposición de slots de la descripción de hardware de
  Huawei (MA5800 y EA5800): X17 y X15 con las placas paradas, los
  ventiladores arriba y, a la izquierda, las dos placas de energía sobre la
  interfaz universal; X7 y X2 con las placas acostadas y los ventiladores a
  la derecha (en la X2: control 3 y 4 y energía 0 arriba, servicio 1 y 2
  abajo). Los slots vacíos se ven vacíos. Cada puerto PON lleva el color de
  cómo están sus ONT (bien, señal al límite, la mitad o más sin señal, caído,
  sin ONT) y cada puerto de subida, si tiene enlace. Tocando una placa se ve
  cuál es, su estado y sus puertos; tocando un puerto, sus ONT, la potencia
  que reciben, lo que emite el módulo del puerto (potencia, temperatura,
  tensión y corriente, cuando se lee de la OLT), el tráfico de ahora y su
  historia (ONT en línea, potencia y tráfico), con el salto a sus ONT.
- Cargar una OLT desde el visor (quien administra): nombre, dirección (IP o
  nombre; la IP pública si está en otra red), modelo, puerto y comunidad de
  SNMP, consola (SSH o Telnet, puerto, usuario y clave) y la zona de su
  reloj. "Probar la conexión" dice si la OLT responde por SNMP y qué entrega
  (nombre, placas, chasis, puertos PON, ONT, potencias) y si se puede entrar
  por la consola; si algo no anda, qué revisar (la comunidad, el permiso en
  la OLT para la dirección del servidor, el puerto). La comunidad y la clave
  quedan en el servidor (`integraciones.json`, que solo lee el servicio) y no
  vuelven a salir: al cambiar una OLT se escriben solo si cambian, y si se
  cambia la dirección o el puerto hay que escribirlas de nuevo (lo guardado
  no se le manda a otro equipo). Se puede dejar en pausa o quitar.
- Lectura directa: traza lee por SNMP v2c (solo GET y GETBULK) las OLT
  cargadas: cada minuto, el estado de cada ONT, por qué cayó y cuándo, y el
  tráfico de cada puerto; cada cinco, la potencia que recibe cada ONT, la
  distancia, las placas y lo que emite cada puerto PON. Con eso funciona todo
  lo que ya había (resumen y novedades, puertos, ONT, cajas, la señal en el
  mapa, las fichas) en una red sin panel. "Actualizar" la lee en el momento.
  Si la OLT deja de contestar, se muestra lo último leído, con el aviso.
- Una OLT que ya está en el panel puede tener cargada su conexión: sus ONT
  las sigue dando el panel y de la OLT se lee lo que el panel no informa (lo
  que emite el módulo de cada puerto PON).
- Tráfico: bajada y subida de cada puerto PON y de cada puerto de subida,
  ahora (en *Equipos* y en una columna de *Puertos PON*) y en el tiempo
  (traza lo anota cada 5 minutos, venga del panel o de la OLT).
- Historia de cada ONT de una OLT leída directo: traza anota su potencia cada
  15 minutos (a los ocho días queda una lectura cada seis horas) y sus caídas.
  Cada ONT dice también cuánta fibra hay hasta la OLT.
- El aviso de una red sin OLT ofrece agregarla (a quien administra). El
  comando `integraciones ver` lista también las OLT cargadas (sin su
  comunidad ni su clave) y `probar` las lee.
- API: `GET /api/olt` suma `equipos` (con `placas` y `puertos`) y
  `administra`, y a cada puerto PON `entra`, `sale` y `tx`;
  `GET /api/olt/ont?red=N&sn=SERIE`, `GET /api/olt/trafico?red=N&olt=&puerto=`,
  y, solo para quien administra, `POST /api/olt/equipos`,
  `PUT|DELETE /api/olt/equipos/ID` y `POST /api/olt/equipos/probar`.
- En `data/olt.db`, dos tablas nuevas (`lecturas` y `trafico`); se crean
  solas. Volver a 0.11.0: `git checkout 19f6503` y `./instalar.sh` (las OLT
  cargadas quedan guardadas, sin usarse).

## 0.11.0 · 13/11/2026 · commit 0e4602e

La OLT de cada red, dentro de traza: tablero con resumen y novedades, puertos
PON, ONT, cajas con potencia promedio y bocas libres, e historial propio.

- Botón de la OLT en el mapa (debajo del de la señal). Abre el tablero de la
  OLT de la red, con lo que el panel leyó de ella; solo lee. Cuatro partes:
  - *Resumen*: ONT en la OLT, en línea, sin señal (sin luz o sin energía), con
    señal baja y sin su cliente en el mapa. "Para mirar ahora": un puerto PON
    sin ninguna ONT en línea, ONT de un puerto que cayeron juntas (y si son
    todas de una caja), una caja con todos sus clientes sin señal, ONT al
    límite, un puerto que perdió 1 dB o más respecto de la semana pasada o de
    ayer, y la lectura vieja del panel. Si los clientes caídos tienen su
    recorrido dibujado, dice dónde se juntan (el corte está ahí o antes) y
    lleva al mapa. Curva de ONT en línea (24 h, 7 y 30 días) y lo que cayó y
    volvió en dos días.
  - *Puertos PON*: ONT, en línea, sin señal con su causa, potencia promedio y
    la peor de cada puerto, y la historia de cada uno (ONT en línea y
    potencia, con los umbrales).
  - *ONT*: buscar (nombre, serie, contrato, puerto, caja), filtrar y ordenar;
    cada una con su estado, lo que recibe y emite, contrato, caja, la curva de
    su potencia, la tendencia y sus eventos, y el salto a su cliente o a su
    caja en el mapa.
  - *Cajas*: todas las NAP con bocas libres, clientes en línea, potencia
    promedio y la peor; filtros, orden y copiar la lista. Con Wispro valen su
    capacidad y sus contratos; sin Wispro, la carta de empalme.
- Con la señal prendida, cada NAP lleva en el mapa un anillo del color de cómo
  reciben sus clientes y, de cerca, la potencia promedio y las bocas libres.
  La ficha de la NAP suma "Bocas libres" y "Sus clientes".
- Historial propio: cada 5 minutos traza anota, por puerto PON y de toda la
  red, las ONT que hay y las que están en línea, la potencia promedio y la
  peor, y qué ONT cayó o volvió (con la hora que da la OLT). Va en
  `data/olt.db` (sin nombres), entra en la copia diaria, a los ocho días queda
  una anotación por hora y se guarda poco más de un año.
- En "todas las redes" se elige de qué red se mira la OLT; una red sin OLT
  conectada dice cómo conectarla y muestra igual sus cajas. Un usuario no ve
  la OLT de una red que no tiene asignada, ni las ONT de otra OLT del panel.
- API: `GET /api/olt?red=N`, `GET /api/olt/ont?red=N&ont=ID[&horas=]`,
  `GET /api/olt/historia?red=N[&horas=][&olt=&pon=]`,
  `GET /api/integracion/cajas?red=N|todas`; `estados` suma el puerto PON de
  cada cliente.
- `herramientas/muestras-panel.py`: lista todo lo que entrega el panel y
  muestra la forma de cada respuesta de lectura (sin llamar nada que cambie
  algo ni que lea la OLT en el momento), para sumar lo que falta: potencia de
  salida de cada puerto (SFP), placas, uplinks y tráfico.
- Las pruebas en navegador quedan en el repositorio (`pruebas/navegador/`),
  con el Wispro y el panel falsos y los datos de prueba.

## 0.10.0 · 31/10/2026 · commit 4236289

Señal: qué fibras tienen luz, hacia dónde va y si hay tráfico.

- Botón de la señal en el mapa. Lo que tiene luz según las cartas de empalme
  (desde cada puerto PON unido de cada OLT, por las uniones, de largo por
  donde las fibras pasan sin cortar y abriéndose en los splitters) se pinta
  con flechas en el sentido de la señal: verde con rayas que avanzan si hay
  clientes abajo con la ONT en línea, naranja si tiene luz sin más datos,
  rojo si tiene luz y sus clientes están sin señal. Los cables sin luz
  muestran el sentido de la red, del nodo hacia afuera. Los cables de siempre
  quedan atenuados mientras la señal está prendida; la elección se recuerda.
- Leyenda con las cuentas (cables con luz, clientes a los que llega, en línea
  y sin señal, clientes en línea sin luz en el mapa, cuándo se leyó la OLT) y
  los errores de las cartas (splitter al revés, luz por dos caminos, de una
  OLT a otra) con un toque para ir al lugar; en el teléfono arranca plegada.
- Carta de empalme: fibras, puertos PON y salidas de splitter con luz, con un
  anillo del color de su estado, la potencia estimada y, en la OLT, cuántos
  clientes en línea tiene cada PON; las uniones y lo que pasa de largo con luz
  brillan. "Ver lista" y "Copiar" dicen lo que tiene luz.
- Ficha del cable: cuántas fibras llevan luz, en qué sentido y con cuántos
  clientes abajo; cada fibra con luz marcada y, al tocarla, de qué OLT y PON
  viene y con cuánto llega. Ficha de cajas, NAP, botellas y nodos: de dónde
  les llega la luz.
- API: `GET /api/integracion/estados?red=N|todas`, el estado de la ONT de
  cada cliente del mapa según el panel de la OLT (con el mismo cruce que la
  ficha de la NAP). Visor: `fibras.iluminacion`, `segmentosConLuz` y
  `sentidoDeRed` (en una red de 1000 clientes se calcula en unos 30 ms).
- Pruebas: la luz, los sentidos, las potencias (iguales a las del recorrido),
  los clientes abajo y un splitter al revés (`fibras.test.mjs`); el estado de
  las ONT por red y de todas (`test_integraciones.py`).

## 0.9.1 · 31/10/2026 · commit 77c9c12

- La OLT puede numerar sus puertos PON desde 0 (Huawei: placas de 0 a 15) o
  desde 1 (ZTE, V-SOL, Fiberhome…): se elige al cargarla o editarla, y para
  una OLT nueva se propone 0 si el equipo anotado en el nodo o el nombre dicen
  Huawei. Solo cambia cómo se muestran los números en la carta, las fichas y
  los recorridos; por dentro siguen de 1 a N, así que las uniones hechas no
  se tocan. API: `datos.desde` (0 o 1) en los equipos tipo OLT.

## 0.9.0 · 20/10/2026 · commit edb9098

Usuarios desde el visor y todas las redes en un solo mapa.

- Panel **Usuarios** para quien administra (en el panel de capas y al pie de
  la lista de redes): lista con qué ve cada uno y cuándo entró por última vez;
  crear usuario con contraseña y redes (o que administre), cambiarle las redes
  o la contraseña (le cierra las sesiones) y quitarlo. Uno no se quita a sí
  mismo ni se saca la administración. Los nombres no distinguen mayúsculas.
- "Todas las redes" en la lista de redes, para quien administra: el mapa
  muestra todas las redes juntas y cada ficha dice de qué red es; se puede
  editar, mover y borrar lo que hay, pero no agregar ni cambiar trazados (para
  eso se elige una red). Queda guardada como cualquier otra elección de red.
- Pantalla de entrada con el nombre traza y una línea que dice qué es.
- Servicio de sesión: `GET/POST /auth/usuarios`, `PUT/DELETE /auth/usuarios/NOMBRE`
  (solo administra) y `POST /auth/clave` {actual, nueva} para cambiar la
  propia. API: `GET /api/red?red=todas` y `GET /api/cambios?red=todas` (solo
  administra) y el campo `red` en cada elemento, cable, equipo y unión.
- Pruebas: del panel de usuarios y de la propia contraseña (`test_auth.py`),
  de `red=todas` (`test_api.py`).

## 0.8.0 · 19/10/2026 · commit 5db5afc

Redes por usuario: una instalación puede alojar a varias empresas.

- Cada usuario administra (ve todas las redes, crea redes y les cambia el
  nombre) o ve solo las redes que se le asignaron. Lo de una red que no tiene
  asignada no se ve ni se toca: la API responde 403 en redes, elementos,
  cables, equipos, uniones e integraciones; el visor lista solo sus redes,
  entra directo si tiene una sola y no ofrece crear ni renombrar.
- `usuarios agregar NOMBRE --red RED` y `usuarios redes NOMBRE RED …`
  (o `--todas`); `listar` muestra las redes de cada uno. Las redes se nombran
  como en el visor o por su número (el CLI lee `red.db`). Los cambios valen
  al instante para las sesiones abiertas. Los usuarios anteriores quedan como
  administradores.
- El servicio de sesión responde `X-Redes` ("*" todas, "1,3" esas, "-"
  ninguna) y nginx se la pasa a la API; `/auth/session` y `/api/yo` dicen si
  el usuario administra y qué redes ve. La base de usuarios gana la columna
  `redes` (migración automática).
- Pruebas del servicio de sesión (`pruebas/test_auth.py`).

## 0.7.1 · 14/10/2026 · commit c3ffdc3

Traer de Wispro, con lo que apareció en la red real.

- Elegir qué OLT de Wispro traer: la vista previa muestra cada OLT con sus cajas
  y cuántas tienen contratos, y trae las cajas (y los clientes de esas cajas) de
  las marcadas. Sin elegir, deja afuera la OLT que parece reemplazada por otra:
  casi sin contratos (5 % de sus cajas o menos) y con la mayoría de sus cajas en
  el mismo lugar que las de otra OLT que sí se usa (las de una OLT vieja,
  cargadas de nuevo en la nueva). La elección se recuerda en cada navegador.
- Lo que ya se trajo de una OLT que no se elige se quita del mapa con un toque
  (con confirmación): solo lo que agregó una importación y no se tocó después; lo
  dibujado a mano queda.
- Una caja del mapa sin vincular aparta una sola NAP de Wispro, la más cercana
  (a menos de 150 m), emparejando de a una, en vez de todas las de alrededor: con
  muchas NAPs juntas la lista se hacía interminable.
- `herramientas/ubicaciones-wispro.py RED`: cómo están las ubicaciones de las
  NAPs y de los contratos en Wispro, por OLT (solo cuentas y distancias, sin
  nombres ni coordenadas).
- API: `olts` en `GET /api/integracion/importacion?olts=A,B` y en el `POST`,
  `leer=0` (con la última lectura de Wispro) y
  `POST /api/integracion/importacion/quitar` `{red, olts}`; cada OLT trae
  `cajas`, `con_contratos`, `gemelas`, `en_mapa`, `clientes_en_mapa`,
  `reemplazada` y `elegida`.

## 0.7.0 · 14/10/2026 · commit 6be07f1

Traer la red de Wispro: todas las cajas y sus clientes al mapa, de una vez.

- Panel de redes: "Traer cajas y clientes de Wispro" (si la red está
  conectada). Primero muestra, sin cambiar nada, cuántas cajas y clientes
  faltan en el mapa y cuáles no se agregan, con el motivo: sin ubicación en
  Wispro, cliente a más de 2 km de su caja, un cliente del mapa que podría ser
  el mismo (se confirma desde la caja), contrato sin caja en Wispro. Se puede
  elegir cajas, clientes o las dos cosas.
- Las cajas van en la ubicación de Wispro, con su nombre, sus puertos y ya
  vinculadas; los clientes, en su ubicación de Wispro y vinculados a su
  contrato (los mismos datos que "Agregar al mapa" en una caja). Todo en una
  sola versión; el mapa se acomoda para mostrar lo agregado.
- Una NAP de Wispro a menos de 150 m de una caja del mapa sin vincular puede
  ser esa misma caja: no se agrega sola. Se muestra aparte, con un toque para
  abrir la caja del mapa (y vincularla desde su ficha) y una casilla para
  agregarla igual si es otra.
- "Deshacer" quita lo que agregó esa vez, salvo lo que ya se tocó o tiene
  cables, equipos o uniones. La última importación de la red se puede
  deshacer también más tarde, desde la misma pantalla (con confirmación). Si
  se cierra la pantalla mientras agrega, al terminar avisa qué se agregó y
  cómo deshacerlo.
- Repetirlo agrega solo lo nuevo: no duplica cajas ni clientes (se decide
  dentro de la misma transacción, como al agregar desde una caja), aunque
  Wispro entregue una NAP dos veces.
- Se trae toda la cuenta de Wispro: si la misma cuenta está conectada a otra
  red, lo avisa.
- Las casillas no rehacen la pantalla (el foco y lo desplegado quedan donde
  estaban); el foco va a lo leído, al resultado y a cada pregunta.
- API: `GET /api/integracion/importacion?red=N` (qué falta, las dudosas, la
  última importación), `POST /api/integracion/importacion`
  `{red, cajas, clientes, igual?}` y `POST /api/integracion/importacion/deshacer`
  `{red, version}`. Lo que se agrega queda en el historial con el número de la
  importación.

## 0.6.1 · 14/10/2026 · commit 8353557

Lecturas de la OLT con huecos: el visor no afirma más de lo que tiene.

- Si la historia de una ONT empieza hace poco (el panel de la OLT estuvo un
  tiempo sin leer), la ficha dice "desde el …" en vez de "en los últimos 7
  días" (rango de potencia, caídas, "sin caídas" y lo que varió).
- La tendencia "viene bajando X dB por semana" se calcula solo con al menos
  2 días de lecturas: sacada de unas horas exageraba cualquier variación.

## 0.6.0 · 14/10/2026 · commit 5ea5b6d

Wispro y el panel de la OLT en las NAP: clientes de cada caja, potencias,
medición virtual y estabilidad.

- Conexión por red, desde el servidor: `bin/integraciones` (`ver`, `wispro`,
  `panel`, `quitar`, `probar`). El token de Wispro se escribe sin que se vea y
  queda en `data/integraciones.json` (600, del usuario del servicio); nunca
  llega al visor, y no se manda a otro servidor si Wispro redirige. Si el
  panel tiene varias OLT, hay que decir cuáles son de la red: la de otra
  empresa nunca se lee por defecto. traza solo lee: no cambia nada en Wispro
  ni en la OLT.
- Ficha de la NAP: su NAP de Wispro (por el nombre, o elegida entre las más
  cercanas y guardada en la caja), los contratos de la caja con la potencia
  de cada ONT (del panel de la OLT por número de serie, o por el número de
  contrato con que empieza la descripción de la ONT; o en vivo por Wispro con
  "Medir ahora"), cuáles ya están en el mapa y cómo se encontró cada uno (por
  la ONT, el contrato, el abonado o el nombre cerca; un número cuenta si el
  cliente está a menos de 2 km del contrato o de su NAP) y "Agregar al mapa"
  los que faltan, con sus datos de Wispro. Lo encontrado por el abonado o el
  nombre se confirma con un toque y queda vinculado, o se descarta con "No
  es" (se puede deshacer); un contrato va con un solo cliente: si un dato
  coincide con varios clientes del mapa, se elige cuál, y un contrato que
  está dos veces en el mapa se avisa. No se agrega lo que ya podría estar, ni
  lo que en Wispro queda a más de 2 km de la caja.
- Medición virtual de la potencia en las bocas de la caja (la de cada ONT
  más lo que pierde su bajada) comparada con la estimada por la carta, y
  avisos: ONTs sin señal, caídas juntas (antes de la caja, o corte de luz si
  es "dying gasp"), una bajada que llega bajo, varía o viene bajando, PON
  distintos en una caja, la caja en otro PON en Wispro, lecturas viejas del
  panel.
- Ficha del cliente: contrato, titular y cómo se encontró (para
  confirmarlo o deshacerlo), NAP de Wispro, ONT, potencia (panel o en vivo)
  contra la estimada por la carta, historia de 7 días y caídas; si sus datos
  son los de un contrato que en el mapa es otro cliente, lo dice. Al anotarle
  el contrato o la ONT, la ficha vuelve a leer sola.
- El cliente tiene un campo nuevo, N.º de contrato. Las fechas se muestran
  con hora de 24 horas.
- API: `/api/integracion`, `/api/integracion/nap`,
  `/api/integracion/cliente` y sus `medir`, `/api/integracion/nap/importar`
  (todos o ninguno, una sola versión, decidido dentro de la misma
  transacción: dos pedidos a la vez no duplican),
  `/api/integracion/vincular` y `/api/integracion/desvincular` ("No es", y
  deshacerlo). Lo leído se guarda en memoria unos minutos; si Wispro o el
  panel fallan se sigue mostrando lo último leído, con el error, y cada
  lectura tiene un plazo para no pasar el minuto que espera nginx. Sin
  cambios en la base (esquema 2).
- La copia de seguridad incluye `integraciones.json`.
- `herramientas/muestras-olt-wispro.py`: muestra cómo responden el panel de
  la OLT y la API de Wispro (solo consulta; oculta claves, usuarios, IP, MAC
  y los datos de los clientes).

## 0.5.0 · 14/10/2026 · commit 59f7e0f

Acomodar la carta, aspecto más real, colores en el recorrido y potencias.

- Carta en columnas: cada cable y equipo se sube, se baja o se pasa de lado
  arrastrándolo desde su asa (con el mouse, también desde el nombre), con
  los botones Subir y Bajar o con las flechas. El orden queda guardado para
  todos.
- Carta libre: cada cable y equipo donde se lo deja, sobre una bandeja con
  zoom (dos dedos, rueda con Control, + y −) que se mueve arrastrando el
  fondo; "Ajustar" y "Reacomodar". Las posiciones quedan guardadas para
  todos; columnas o libre lo elige cada dispositivo. Acomodar no traba la
  carta: se ve al instante y se guarda un momento después; después de
  arrastrar o reacomodar se puede deshacer. Acomodar no choca con quien está
  editando la ficha del elemento (el servidor deja pasar la edición si lo
  único que cambió en el medio es la disposición).
- Pasar una unión a otra fibra o puerto sin quitarla (`PUT /api/fusiones/ID`),
  con el tipo recalculado (conector si el equipo tiene conectores) y quién la
  movió.
- Aspecto más real: la chaqueta de cada cable con la raya de su tipo, tubos
  con volumen y anillos del 13 en adelante, fibras como cuentas con brillo,
  uniones como fibras de dos colores con su protector de empalme (o el
  adaptador SC, verde APC o azul UPC), splitters y OLT como cajas con sus
  bocas. Lo que pasa sin cortar se dibuja junto, un trazo por color, para
  que un cable grande se vea rápido.
- Recorrido: en el mapa, cada tramo con el color de su fibra rodeado por el
  de su tubo (las marcas como anillos), cambiando en cada empalme; en la
  lista, el color de cada tramo.
- Potencia estimada a lo largo del recorrido desde la potencia de la OLT
  (0,3 dB/km, 0,1 dB por fusión, 0,5 dB por conector, PLC según salidas,
  desbalanceados según el porcentaje), y en la ficha del cliente, comparada
  con la medida en la ONT.
- `/api/salud` informa, a quien tiene la clave de nginx, el código de la API
  que atiende; el instalador verifica que sea el recién instalado antes de
  publicar el visor nuevo (que no quedó una API vieja andando).
- La API rechaza con 400 (no con un error interno) números imposibles en
  coordenadas y posiciones, y NaN o Infinity en el cuerpo.
- La disposición de la carta (`carta` del elemento) llega como cambio
  parcial: `lados`, `orden` y `pos` (las posiciones se suman; `null` quita).
- Pruebas de la lógica de fibras del visor en `pruebas/fibras.test.mjs`.

## 0.4.0 · 14/10/2026 · commit 6006a67

Cartas de empalme.

- Fibras de cada cable: fibras por tubo (automático: hasta 12 en un tubo, si
  no tubos de 12) y código de colores TIA-598 o ABNT (tubo piloto verde,
  direccional amarillo, el resto blancos). Del 13 en adelante, los colores
  con marca. La ficha del cable muestra las fibras por tubo y dónde está
  unida cada una; el formulario adelanta cómo quedan los tubos.
- Carta de empalme en botellas, cajas, NAP y nodos: cables a los costados
  (lo que viene del nodo a la izquierda), tubos plegables, fibras en
  colores, uniones dibujadas como líneas. Unir tocando dos extremos, "Seguir
  en orden" con el resto del tubo (o del splitter, o de la OLT), deshacer,
  quitar. Cables que pasan (sangrías): las fibras sin tocar siguen de largo y
  se dibujan de lado a lado; al unir una, queda cortada en ese elemento.
- Splitters PLC (1x2 a 1x128 y 2xN) y desbalanceados (1/99 a 50/50), con
  salidas fusionadas o con conector (en la NAP vienen con conector). OLT con
  puertos PON y potencia de salida en los nodos.
- Recorrido de un pelo, de la OLT al cliente: tramos con largo, fusiones,
  conectores y splitters, y el camino resaltado en el mapa. La ficha del
  cliente dice en qué NAP y puerto está y de qué PON viene.
- Vista en lista y copia como texto de la carta; los cables que terminan
  cerca sin pegar se pueden pegar desde la carta; de qué lado va cada cable
  se guarda para todos.
- El servidor cuida la carta: no deja bajar las fibras de un cable ni
  cambiarle el trazado si eso deja uniones colgando, ni que un cable pase dos
  veces por la misma caja; al borrar un cable, un splitter o un elemento se
  van también sus uniones (avisado antes). Esquema 2 de la base, con
  migración automática desde 0.3.0.
- Copia de seguridad diaria (timer de systemd, conserva 30) y copia de la red
  antes de cambiar la API en cada actualización. `bin/respaldo` admite
  `--conservar N` y `--etiqueta TEXTO`.
- Los datos que la versión anterior guardaba en campos que ya no están en el
  formulario (el splitter anotado de cajas y NAP) se conservan y se muestran.

## 0.3.0 · 14/10/2026 · commit 67b5a4e

Herramientas para cargar la red.

- Redes: una por cliente, localidad o despliegue, con selector en la barra.
- Siete tipos de elemento (nodo/OLT, poste, caja, NAP, botella, cliente,
  reserva), cada uno con ícono propio en el mapa y ficha con estado, datos
  propios y notas. La potencia en la ONT del cliente se califica (buena,
  justa, baja).
- Cables dibujados punto por punto; los puntos que caen sobre un elemento
  quedan pegados y lo siguen si se lo mueve. Tipo, fibras, tendido, reservas y
  largo calculado.
- Mover elementos, editar el trazado de los cables (arrastrar, agregar y
  quitar puntos) y borrar, con confirmación.
- En pantallas táctiles, una mira en el centro del mapa con botones "Colocar
  acá", "Agregar punto" y "Mover acá".
- Buscador: encuentra elementos y cables por nombre o número de abonado.
- Varios usuarios a la vez: lo que carga uno aparece a los demás en pocos
  segundos; si dos editan lo mismo, al segundo se le avisa y se le muestra la
  versión actual. Historial de cambios con usuario y fecha.
- API nueva (`api/ftth-api.py`, servicio `ftth-api`, base `data/red.db`),
  detrás de nginx con el mismo login y una clave compartida con nginx.
- `bin/respaldo`: copia coherente de usuarios, red y ajustes sin detener nada.
- Instalador: activa el visor nuevo recién cuando la API y nginx están listos;
  espera a que nginx atienda con la configuración nueva antes de verificar;
  la actualización desde 0.2.0 no reinicia el servicio de sesión.
- Pruebas automáticas de la API en `pruebas/`.

## 0.2.0 · 13/10/2026 · commit 6dc516a

Login y entrega por repositorio.

- Login con usuario y contraseña, todos con los mismos permisos. nginx no
  entrega nada sin sesión (`auth_request`); el servicio de sesión es un
  programa en Python sin dependencias (`ftth-auth`, usuario de sistema
  `ftth`, SQLite en `data/ftth.db`, contraseñas con scrypt, sesiones de 30
  días, bloqueo tras 8 intentos fallidos).
- `bin/usuarios listar | agregar | clave | quitar` para administrar usuarios
  desde el servidor. El instalador pide el primer usuario al terminar.
- Pantalla de entrada (`login.html`) con el mismo estilo del visor; conserva
  la posición del mapa al volver a entrar. Botón "Salir" en el panel del visor.
- La verificación final del instalador también prueba el login: redirección
  sin sesión, entrar, ver el mapa con sesión, salir.
- El instalador instala `curl` y `python3` si faltan (contenedores recién
  creados) y comprueba que nginx traiga `auth_request`.
- `diagnostico.sh` muestra el estado del servicio de sesión y la cantidad de
  usuarios. `desinstalar.sh` detiene y quita el servicio.
- Instalación pensada desde un `git clone` en el servidor: no hace falta
  copiar archivos desde afuera.

## 0.1.0 · 13/10/2026

Primera versión: mapa base e instalación.

- Visor con MapLibre GL JS 6.11.2 y cuatro mapas de base: Calles
  (OpenStreetMap propio), Híbrido, Satélite (Esri) e IGN (Argenmap), más las
  ortofotos del IGN (vuelos y dron) como capa opcional sobre el satélite.
- Mapa de calles servido desde el propio servidor como PMTiles, con el mundo a
  poco zoom de fondo para que al alejar no quede un hueco.
- Satélite: donde Esri no tiene imagen al zoom pedido, se amplía la del nivel
  anterior en lugar de mostrar el mosaico gris del servicio.
- Ubicación por GPS, buscador de localidades y coordenadas, coordenadas de un
  punto con clic derecho o toque largo, y recuerdo de la última posición y del
  mapa elegido.
- `instalar.sh` idempotente, con simulación, vuelta atrás del visor y del mapa,
  y verificación al terminar. `diagnostico.sh` y `desinstalar.sh`.
