# Plataforma FTTH · kit 0.18.1

Plataforma web para registrar de forma gráfica el despliegue de redes FTTH:
mapa de fondo, login, las herramientas para cargar la red (postes, cajas,
NAP, botellas, nodos, clientes, reservas y cables) y las cartas de empalme
(fibras con sus colores, fusiones, splitters y el recorrido de cada pelo),
desde la computadora o desde el teléfono en la calle. Si se conecta con
Wispro y con la OLT (a través de un panel o leyéndola directo), cada NAP
muestra sus clientes y la potencia de sus ONTs, y la OLT se ve dibujada con
sus placas y sus puertos. Se instala en un servidor propio.

El nombre `ftth` (carpeta `/srv/ftth`, sitio `ftth.conf`, servicios
`ftth-auth` y `ftth-api`) es neutro a propósito: la instalación no queda atada
a ningún cliente, y cada cliente o despliegue es una "red" aparte.

## Qué queda instalado

| Pieza | Qué es | De quién depende |
|---|---|---|
| Visor | MapLibre GL JS 6.11.2, sin paso de compilación | De nadie: va todo en el kit |
| Login | Usuario y contraseña propios; servicio chico en Python, sin dependencias | De nadie |
| Red | API en Python (sin dependencias) y base SQLite con redes, elementos, cables y cartas de empalme | De nadie |
| Calles | OpenStreetMap en mosaicos vectoriales (PMTiles), Argentina y países vecinos, 2,2 GB | De nadie una vez descargado |
| Satélite | Esri World Imagery | De Esri, en línea |
| IGN | Argenmap, la cartografía oficial | Del IGN, en línea |
| Ortofotos IGN | Fotos aéreas 2011 a 2022 de algunas localidades (vuelos y dron) | Del IGN, en línea y lento |
| Buscador | La red cargada, y Nominatim (OpenStreetMap) para lugares | Nominatim: servicio público compartido |
| Wispro y OLT | Opcional, red por red: traza lee las NAPs, contratos y clientes de Wispro y las potencias del panel de la OLT (SmartOLT libre); no cambia nada en ellos | De Wispro (en línea) y del panel, si se conectan |

Con el mapa "Calles" el navegador no le pide nada a terceros. Las otras capas
se consultan recién cuando alguien las elige.

## Cómo se usa

- **La pantalla.** Arriba, una barra: la red en uso, el buscador, "Ver toda la
  red" y, a la derecha, lo que se prende o se abre con un toque: **Señal**,
  **OLT**, **Filtros** (qué se ve y contar en una zona), **Capas** (el mapa de
  base y las ortofotos), **Editar red** y la sesión. Con "Editar red" prendido, debajo queda la fila de herramientas
  para cargar (Ver, los siete tipos de elemento y Cable); apagado, el mapa
  queda limpio para mirar (se recuerda en cada navegador). La ficha de lo que
  se toca sale a la derecha (en el teléfono, desde abajo), y el zoom y la
  ubicación quedan abajo a la derecha (en el teléfono, arriba). Todo va en
  letra chica, con bordes finos y botones bajos; en pantallas táctiles los
  botones son más altos, para el dedo. La página es **oscura**; en el menú de
  la sesión se pasa al aspecto **claro** (conviene en la calle, a pleno sol)
  y queda así en ese navegador.
- **La app de los técnicos.** En `/app/`: órdenes, reclamos, clientes y caídas,
  para mirar desde el teléfono (lee Wispro y la OLT; no cambia nada). Se agrega a
  la pantalla de inicio desde el menú del navegador (en el iPhone, Safari →
  Compartir → Agregar a inicio).
- **Filtros.** El menú "Filtros" de la barra dice cuántos elementos de cada
  tipo hay en la red (y los metros de cada tipo de cable) y deja ocultar los
  que estorban: destildando "Postes" o "Clientes" el mapa queda con las cajas,
  las botellas y los cables. Lo oculto no se toca al tocar el mapa, tampoco
  lleva la señal encima, y se recuerda en ese navegador; con algo oculto el
  botón lo dice ("Filtros · 2"), y "Mostrar todo" vuelve atrás.
- **Contar en una zona.** Desde el mismo menú, "Marcar una zona": con el
  mouse se arrastra un rectángulo sobre el mapa (o se hace clic en dos
  esquinas); en el teléfono se tocan dos esquinas opuestas. "Lo que se ve"
  cuenta lo que está en la pantalla. La ficha de la zona dice cuántos nodos,
  NAP, cajas, botellas, clientes, postes y reservas hay adentro; los metros de
  cable tendido (los de la parte de cada cable que queda adentro), por tipo, y
  los de fibra (cada cable por sus fibras); las bocas de las NAP (en total,
  ocupadas, libres, cuántas NAP están llenas) y sus clientes en línea y sin
  señal; los splitters y las uniones de las cartas; y la lista de las cajas,
  cada una con sus bocas libres y un toque para ir a ella. Cuenta todo, se
  vea o no en el mapa. "Copiar resumen" lo deja como texto para un mensaje.
- **Traza al nodo.** En la ficha de una NAP, una caja, una botella o un
  cliente, "Traza al nodo" marca en el mapa el camino hasta el nodo, como el
  mapa de SmartOLT. Si las cartas de empalme llevan la luz de una OLT hasta
  ahí, es la fibra de verdad, cada tramo con el color de su fibra: de qué
  puerto PON sale, por qué cables y fibras pasa, por qué botellas y cajas, y
  con cuánto llega (estimado). Si las fibras todavía no están unidas, es el
  camino más corto por los cables dibujados, y lo dice; si ningún cable llega
  al nodo, también lo dice. "Copiar" la deja como texto.
- **Al pasar el mouse sobre una NAP** (en la computadora) sale un cartel con
  sus bocas ocupadas y libres, su NAP de Wispro, la potencia promedio y la
  lista de sus clientes, cada uno con su número de contrato, su puerto y la
  potencia que recibe su ONT (de la OLT), o "sin señal". El puerto sale de
  Wispro si la cuenta lo tiene cargado en el contrato; si no, de la carta de
  empalme (la salida del splitter a la que está unida su bajada). Sobre una
  caja, una botella o un nodo, su carta en números y de qué puerto le llega
  la luz. En el teléfono, lo mismo está en la ficha que se abre al tocar.
- **La ubicación de las cajas en Wispro.** La ficha de una NAP vinculada con
  Wispro compara dónde está en el mapa con dónde la tiene Wispro: si está en
  el mismo lugar lo dice; si está en otro, dice a cuántos metros y ofrece
  "Llevar a la ubicación de Wispro" (la caja y los cables pegados a ella se
  mueven); si Wispro no la tiene ubicada, "Copiar coordenadas para Wispro"
  deja latitud y longitud listas para pegar en Wispro. Cualquier ficha tiene
  "Copiar" junto a su posición. En una zona, la ficha dice cuántas cajas no
  tiene ubicadas Wispro y cuántas están en otro lugar: se copian todas juntas
  como tabla (caja, NAP de Wispro, latitud, longitud) o se traen todas a su
  ubicación de Wispro, con confirmación. Traer las cajas de Wispro que todavía
  no están en el mapa sigue siendo "Traer cajas y clientes de Wispro", en la
  lista de redes. traza no escribe en Wispro: las coordenadas se pegan a mano.
- **Redes.** El botón de la red, a la izquierda de la barra, muestra la red
  en uso; tocándolo se elige otra o se crea una nueva (un cliente, una
  localidad, un despliegue). Cada red tiene sus propios elementos y cables.
- **Elementos.** Nodo/OLT, poste, caja de distribución, NAP, botella de
  empalme, cliente y reserva de cable. Se elige el tipo en la fila de
  herramientas y se toca el mapa donde va; el nombre se sugiere solo (P-001, NAP-002…). Cada
  ficha tiene estado (proyectado, instalado, activo, de baja), los datos
  propios del tipo (puertos de la NAP, material y altura del poste, ONT y
  potencia del cliente…) y notas. La potencia se califica como buena, justa
  o baja.
- **Cables.** Herramienta Cable: se toca punto por punto y se termina con
  Terminar (o doble clic). Los puntos que caen sobre un elemento quedan
  pegados a él: si después se mueve el poste, el cable lo sigue. Tipo
  (troncal, distribución, bajada), fibras, fibras por tubo, código de
  colores (TIA-598: azul, naranja, verde…; o ABNT, el de los cables
  brasileños: verde, amarillo, blanco…), tendido, reservas en metros; el
  largo se calcula solo. La ficha del cable muestra sus fibras por tubo, en
  colores, y en qué cartas está unida cada una.
- **Cortar un cable y volver a unirlo.** En la ficha de un cable, "Cortar" y un
  toque sobre el cable: en una caja, NAP, botella o nodo se corta ahí; en un
  poste o en un punto suelto se agrega una botella. Quedan dos cables (el
  segundo, "T1 (2)") con las fibras que pasaban empalmadas en el corte, así
  que la luz y la traza siguen igual, y cada pedazo se edita por separado: se
  cambia el trazado de un tramo sin tocar todo el troncal. La ficha ofrece
  volver a unirlo con el cable que sigue (dice antes qué empalmes se quitan);
  la botella que puso el corte, si queda vacía, se quita.
- **Carta de empalme.** En botellas, cajas, NAP y nodos, el botón "Carta de
  empalme" muestra los cables que llegan, con sus tubos y fibras en colores:
  a la izquierda lo que viene del nodo y a la derecha lo que sale (se puede
  cambiar). Se une tocando una fibra y después la otra; "Seguir en orden"
  une el resto del tubo de una vez, y "Deshacer" vuelve atrás. En un cable
  que pasa por el elemento (sangría), las fibras que no se tocan siguen de
  largo; al unir una, queda cortada ahí. Splitters PLC (1x2 a 1x128, también
  2xN) o desbalanceados (1/99 a 50/50), con salidas fusionadas o con
  conector; en el nodo, las placas de la OLT con sus puertos PON (ver el
  punto siguiente). "Ver lista" la muestra como tabla y "Copiar" la deja como
  texto para mandar por mensaje. Si un cable termina cerca sin quedar pegado,
  la carta ofrece pegarlo. Con "Luz", los pelos que llevan la potencia de una
  placa de OLT corren en el sentido de la luz y cada unión dice sus dBm; lo
  demás queda atenuado (se recuerda en el navegador). Con la señal prendida,
  en el mapa se mueven los cables que llevan esa potencia y de cerca dicen
  con cuánto llegan.
- **Las placas de la OLT en el nodo, con su lectura.** En la carta de un nodo,
  "Agregar placa de OLT" pregunta **qué placa de la OLT es**: ofrece las placas
  PON de las OLT que traza lee en esa red (las del panel y las leídas directo)
  y, al elegir una, la placa de la carta toma sus puertos, su numeración y un
  nombre ("OLT - CARCA 0/13"); las que ya están en el mapa no se ofrecen (una
  placa real va una sola vez por red). Una placa que ya estaba cargada a mano
  se vincula tocándola, con "Vincular con la placa real" (o desde "Editar"),
  sin perder sus uniones; con "Ninguna: la cargo a mano" se desvincula. Sin
  OLT leída en la red se carga a mano, como antes: cuántos puertos PON tiene y
  si se numeran desde 1 o, como en Huawei, desde 0. Vinculada, cada puerto es
  el PON de verdad ("0/13/2") y dice **lo que se lee de él**: sus ONT en línea
  sobre las que tiene ("37/40"), en verde, naranja (alguna recibe al límite o
  se quedó sin luz) o rojo (cayeron varias juntas, o todas), también en los
  puertos que todavía no están unidos a ninguna fibra; al tocarlo, el pie dice
  cuánto emite, cuánto reciben sus ONT, por qué cayeron las otras y el
  tráfico, con "Ver sus ONT" (el tablero de la OLT en ese puerto, encima de la
  carta: al cerrarlo se vuelve) y "En el mapa". La **potencia estimada** de
  todo lo que cuelga parte de lo que emite de verdad ese puerto (cada módulo
  emite distinto), y no de un número cargado a mano; la potencia de la placa
  queda para los puertos que la OLT no informa. Y la **señal** usa la lectura:
  mientras la luz no pasó por un splitter lleva todas las ONT del puerto, así
  que la troncal se ve con tráfico aunque los clientes del mapa todavía no
  estén cruzados con sus ONT, y si el puerto se queda sin ninguna ONT en línea
  todo lo que cuelga de él se ve caído. En el tablero de la OLT, cada placa del
  chasis dice en qué nodo del mapa está (o que falta agregarla) y cada puerto
  lleva a su lugar en la carta.
- **Lo que alimenta un puerto.** Desde la unión de un puerto PON en la carta
  ("En el mapa"), desde un puerto del chasis en el tablero o desde una novedad
  de ese puerto: quedan marcados en el mapa todos los cables por los que va su
  luz y la ficha dice por qué cable sale, hasta dónde va sin dividirse (el
  tronco, hasta el primer splitter) y con cuánto llega ahí, y cuántos cables,
  cajas y clientes alimenta. Si el puerto se quedó sin ninguna ONT en línea,
  dice dónde buscar: "si es un corte, está en ese primer tramo, entre NODO y
  BOT-1"; si cayeron varias juntas y el resto sigue, que el problema está
  después, en una rama.
- **Acomodar la carta y el zoom.** En "Columnas", cada cable y equipo se
  sube, se baja o se pasa de lado arrastrándolo desde su asa (los seis
  puntos), con los botones Subir y Bajar o con las flechas del teclado. En
  "Libre", cada uno va donde se lo deja, sobre una bandeja que se mueve
  arrastrando el fondo. En los dos modos hay **zoom**: los botones − y + de
  abajo a la derecha, dos dedos en el teléfono (se agranda la carta, no la
  página), o Control y la rueda; el porcentaje del medio vuelve al 100 % y
  "Ajustar" hace entrar toda la carta. En columnas el diagrama entero se
  achica o se agranda como una imagen y la carta se desplaza para recorrerlo;
  "Reacomodar" (en libre) vuelve a ponerla en columnas. Lo que
  se acomoda queda guardado para todos (después de arrastrar o reacomodar,
  "Deshacer" lo vuelve atrás); columnas o libre lo elige cada dispositivo (en
  el teléfono suelen convenir las columnas). Acomodar no le quita a nadie lo
  que está editando en la ficha del elemento.
- **Pasar una unión a otra fibra.** Tocando una unión, "Pasar a otra fibra",
  se elige qué punta se mueve y se toca la fibra o el puerto nuevo: la unión
  cambia sin quitarla y volver a hacerla, y queda dicho quién la movió.
- **Recorrido de un pelo.** Desde una unión de la carta, una fibra de la
  ficha del cable o la ficha del cliente: por dónde va el pelo, de la OLT al
  cliente, con largo, fusiones, conectores y splitters. En el mapa cada tramo
  se pinta con el color de su fibra, rodeado por el de su tubo, y cambia en
  cada empalme. La ficha del cliente dice en qué NAP y puerto está conectado
  y de qué PON viene.
- **Potencia estimada.** Si se sabe con cuánto sale la luz del puerto (lo que
  emite de verdad, cuando la placa del nodo está vinculada con la placa real y
  la OLT lo informa; si no, la potencia cargada en la placa), el
  recorrido dice con cuánto se llega después de cada fusión, conector y
  splitter, y la ficha del cliente la compara con la potencia medida en la
  ONT (3 dB o más por debajo es para revisar). Se estima con 0,3 dB/km,
  0,1 dB por fusión, 0,5 dB por conector y la pérdida típica de cada splitter
  (PLC 1x8: 10,5 dB; desbalanceado: según el porcentaje de cada salida).
- **Señal: luz, sentido y tráfico.** El botón "Señal" de la barra de arriba
  pinta sobre el mapa lo que tiene luz según las cartas de
  empalme: desde cada puerto PON unido de cada OLT, la luz cruza las uniones,
  sigue por las fibras (de largo por donde pasan sin cortar) y se abre en los
  splitters. Cada tramo con luz lleva flechas hacia donde va la señal y se
  pinta según lo que tiene abajo: **verde con rayas que avanzan** si alguno de
  sus clientes tiene la ONT en línea (tráfico), **naranja** si tiene luz y no
  se sabe más (sin clientes abajo o sin datos de la OLT), **rojo** si tiene
  luz y sus clientes están sin señal (un corte probable). Los cables sin luz
  muestran en gris el sentido de la red, del nodo hacia afuera. La leyenda
  (sobre el mapa, arriba a la izquierda) cuenta cuántos cables tienen luz, a cuántos clientes llega y cuántos están
  en línea, avisa de los clientes en línea a los que la luz todavía no llega
  en el mapa (falta completar su recorrido en las cartas) y de los errores de
  las cartas (un splitter al revés, luz que llega por dos caminos), con un
  toque para ir al lugar. En la carta, cada fibra y puerto con luz tiene un
  anillo del color de su estado y la potencia estimada (si la OLT tiene
  cargada su potencia); los puertos PON de la OLT dicen cuántos clientes
  tienen abajo y cuántos en línea, y "Ver lista" y "Copiar" incluyen lo que
  tiene luz. La ficha de cada cable dice cuántas fibras llevan luz, en qué
  sentido y con cuántos clientes abajo; la de cada caja, de qué OLT y PON le
  llega la luz y con cuánto. El tráfico sale del estado de cada ONT en el
  panel de la OLT (se pide una vez por minuto); los Mbps de cada fibra no,
  porque el panel no los mide por ONT. En el teléfono la leyenda arranca
  plegada en una línea; se despliega tocándola. Con la señal prendida, cada
  NAP lleva un anillo del color de cómo reciben sus clientes (verde: bien;
  naranja: para mirar; rojo: señal baja; rojo oscuro: toda la caja sin señal)
  y, de cerca, la potencia promedio y las bocas libres ("−21,3 · 5 libres").
- **La OLT.** El botón de debajo del de la señal abre el tablero de la OLT de
  la red, con lo que el panel leyó de ella (solo lee; no cambia nada en la
  OLT). *Resumen*: cuántas ONT hay, cuántas en línea, cuántas sin señal y por
  qué (sin luz o sin energía), cuántas con señal baja y cuántas no tienen su
  cliente en el mapa; "Para mirar ahora" avisa un puerto PON sin ninguna ONT
  en línea, las ONT de un puerto que cayeron juntas (y si son de una misma
  caja), una caja con todos sus clientes sin señal, las ONT al límite y un
  puerto que perdió 1 dB o más respecto de la semana pasada. Si los clientes
  caídos tienen su recorrido dibujado, dice dónde se juntan: el corte está
  ahí o antes ("todas cuelgan de BOT-12 y abajo no queda nadie más: el corte
  está en BOT-12 o en el cable que le llega"), con un toque para verlo en el
  mapa. Debajo, la curva de ONT en línea (24 horas, 7 o 30 días) y lo que
  cayó y volvió en los últimos dos días, con su hora. *Equipos*: cada OLT
  dibujada como es de frente (el chasis con sus slots, las placas puestas y
  los puertos de cada una), con el color de cada puerto según cómo están sus
  ONT; tocando una placa o un puerto se ve qué pasa ahí (ONT, potencia, lo que
  emite el módulo del puerto, tráfico de ahora y su historia). Quien
  administra carga ahí las OLT y prueba la conexión (ver más abajo).
  *Puertos PON*: por puerto, cuántas ONT tiene, cuántas en línea y sin señal
  (y la causa), la potencia promedio que reciben y la peor, el tráfico (bajada
  y subida) y lo que emite, con la historia de cada puerto.
  *ONT*: todas, para buscar por nombre, número de serie, contrato, puerto o
  caja, filtrar (en línea, sin señal, señal baja, sin cliente en el mapa) y
  ordenar (la peor señal primero, lo último que cayó primero); tocando una se
  ve su estado, lo que recibe y emite, su contrato y su caja, la curva de su
  potencia con la tendencia, sus eventos, y se salta a su cliente o a su caja
  en el mapa. *Cajas*: todas las NAP con sus bocas libres, cuántos clientes
  tienen en línea, la potencia promedio y la peor; se filtran (con bocas
  libres, para revisar, sin señal), se ordenan y la lista se copia para
  mandarla. Las bocas y los clientes de cada caja salen de Wispro; sin
  Wispro, de la carta (las salidas del splitter y las bajadas). La ficha de
  cada NAP dice lo mismo: bocas libres y cómo reciben sus clientes. En "todas
  las redes" se elige de qué red se mira la OLT. traza anota cada 5 minutos
  cómo está cada puerto (ONT en línea, potencia promedio y peor) y qué ONT
  cayó o volvió: de ahí salen las curvas y los avisos de pérdida de potencia;
  la curva de cada ONT la guarda el panel.
- **Wispro y la OLT.** Si la red está conectada (ver más abajo), la ficha de
  cada NAP la busca en Wispro por el nombre ("P5-C4" y "P5C4" son la misma);
  si no la encuentra, ofrece las NAPs de Wispro más cercanas para elegir.
  Muestra los contratos de esa caja con la potencia de cada ONT (la última
  lectura del panel de la OLT, o en vivo por Wispro con "Medir ahora") y
  cuáles ya están en el mapa, diciendo cómo se encontró cada uno: por la ONT,
  el número de contrato o de abonado (cerca del contrato o de su NAP), o el
  nombre cerca de su ubicación. Lo encontrado por el abonado o por el nombre
  se confirma con un toque y queda vinculado, o se descarta con "No es" (no se
  vuelve a proponer; desde la ficha del cliente se puede deshacer); lo que
  coincide por la ONT o el número de contrato anotados, si está mal, se
  corrige en el dato. Un contrato va con un solo cliente del mapa: si un dato
  coincide con varios, pregunta cuál es, y si un contrato está dos veces en el
  mapa, lo avisa. Los que faltan se agregan con un toque, en la ubicación que
  tienen en Wispro (salvo que quede a más de 2 km de la caja: suele ser un
  error de carga). Con eso hace la **medición virtual** de la potencia en las
  bocas de la caja: la de cada ONT más lo que pierde su bajada (por la carta
  si está dibujada; si no, dos conectores y la fibra), y la compara con lo que
  estima la carta. Avisa lo que hay que revisar: ONTs sin señal, varias que se
  cayeron juntas (el problema estuvo antes de la caja; si la causa es "dying
  gasp", fue un corte de luz), una bajada que llega bastante por debajo del
  resto o que viene bajando, clientes de la caja en distintos puertos PON y
  lecturas viejas del panel. La ficha del cliente muestra su contrato (y cómo
  se encontró, para confirmarlo o deshacerlo), su ONT, la potencia con su
  historia de 7 días y las caídas; si no aparece en Wispro, alcanza con
  anotarle el número de contrato o la ONT, y si sus datos son los de un
  contrato que en el mapa es otro cliente, lo dice (puede estar dibujado dos
  veces).
- **Traer la red de Wispro.** En el panel de redes (tocando el nombre de la
  red), "Traer cajas y clientes de Wispro" agrega de una vez todas las cajas
  de Wispro en la ubicación que tienen ahí, con su nombre y ya vinculadas, y
  los clientes de cada caja, vinculados a su contrato. Antes de agregar
  muestra cuántas cajas y clientes van a entrar y cuáles no, con el motivo
  (sin ubicación en Wispro, a más de 2 km de su caja, un cliente del mapa que
  podría ser el mismo). Si Wispro tiene varias OLT, se elige de cuáles traer:
  la que parece reemplazada por otra (casi sin contratos y con sus cajas en el
  mismo lugar que las de otra OLT) viene desmarcada, y lo que ya se trajo de
  una OLT que no se usa se quita del mapa con un toque. La NAP de Wispro más
  cercana a una caja del mapa sin vincular (a menos de 150 m) puede ser esa
  misma: queda aparte, con un toque para abrir la del mapa y vincularla o, si
  es otra, para agregarla igual. Se puede deshacer en el momento o más tarde
  (la última importación, desde la misma pantalla y con confirmación), salvo
  lo que ya se haya tocado o tenga cables. Se puede repetir cuando haya cajas
  o clientes nuevos en Wispro: solo agrega lo que falta. Trae toda la cuenta
  de Wispro: si la misma cuenta está conectada a otra red, lo avisa.
- **Ver, mover, editar, borrar.** Con "Ver", tocar algo abre su ficha. Desde
  la ficha: Editar, Mover (y tocar el lugar nuevo), Trazado en los cables
  (mover puntos, agregar con los puntos blancos intermedios, quitar), Borrar.
- **En el teléfono.** Al elegir una herramienta aparece una mira en el centro
  del mapa: se mueve el mapa hasta que la mira quede en el lugar y se toca
  "Colocar acá" o "Agregar punto". Así el dedo no tapa lo que se está
  ubicando; tocar el mapa directamente también funciona. Con el botón de
  ubicación, la mira queda donde está uno parado.
- **Buscar.** El buscador de la barra encuentra elementos y cables por
  nombre, número de abonado o dirección; si no hay nada en la red, busca el
  lugar. En el teléfono es la lupa de la barra: al tocarla se despliega.
- **Varios usuarios a la vez.** Todo se guarda en el servidor al momento; lo
  que cargan otros aparece solo a los pocos segundos. Si dos personas editan
  lo mismo a la vez, al segundo que guarda se le avisa y se le muestra la
  versión actual.

## Requisitos

- Debian 12 o 13, o Ubuntu 22.04 o 24.04, con acceso root. x86_64 o arm64.
  Sirve un contenedor LXC sin privilegios.
- Disco: 3 GB para instalar y 8 GB para actualizar el mapa con holgura (cada
  copia ocupa 2,2 GB y se guarda la anterior). Memoria y CPU: lo mínimo.
- Salida a internet hacia `github.com`, `build.protomaps.com` y
  `build-metadata.protomaps.dev` durante la instalación.
- Recomendado: una máquina virtual o contenedor dedicado. El script agrega un
  sitio a nginx y no toca los que ya existan, pero no instala nginx encima de
  otro servidor web (Apache, Caddy) que ya use el puerto 80.

## Instalación

Todo se ejecuta en el servidor; no hace falta copiar archivos desde afuera.

```bash
apt-get install -y git
git clone https://github.com/zalems/traza.git
cd traza

./diagnostico.sh           # solo lee: muestra cómo está el servidor
./instalar.sh --simular    # muestra lo que haría, sin cambiar nada
./instalar.sh              # instala; queda en http://IP-del-servidor:8080
```

(Si no se es root, anteponer `sudo` a los tres últimos.)

El último comando tarda lo que tarde la descarga de 2,2 GB. Al terminar
comprueba por HTTP que todo se sirva bien, login y API incluidos, y pide crear
el primer usuario.

El script es idempotente: se puede ejecutar las veces que haga falta y cada
vez cambia solo lo que falta. Instala él mismo `nginx`, `curl` y `python3` si
no están.

### Usuarios

Un usuario administra (ve todas las redes, crea redes y les cambia el nombre,
y maneja los usuarios) o ve solo las redes que se le asignaron: así una
instalación puede alojar a varias empresas, cada una con su red y sus
usuarios, sin que una vea a la otra. Dentro de su red, todos pueden cargar,
editar y usar Wispro y el panel de la OLT por igual. No hay registro desde la
web: los usuarios los crea quien administra.

**Desde el visor.** Quien administra tiene el panel **Usuarios** (en el menú
de la sesión, junto a "Salir", y al pie de la lista de redes): crea usuarios con
su contraseña y sus redes (o que administren), les cambia las redes o la
contraseña y los quita. Cambiar la contraseña de alguien le cierra las
sesiones abiertas; uno no puede quitarse a sí mismo ni sacarse la
administración. Cada usuario puede cambiar su propia contraseña con
`POST /auth/clave` (todavía sin pantalla en el visor).

**Todas las redes en un solo mapa.** En la lista de redes, quien administra
tiene además la opción "Todas las redes": el mapa muestra los elementos y
cables de todas las redes juntos y cada ficha dice de qué red es. Ahí se puede
mirar, editar, mover y borrar lo que hay, pero no agregar elementos ni cables
ni cambiar trazados: para eso se elige una red. La elección queda guardada en
el navegador.

**Desde el servidor.** El primer usuario se crea en la instalación; después,
desde el visor o con estos comandos:

```bash
/srv/ftth/bin/usuarios listar
/srv/ftth/bin/usuarios agregar NOMBRE               # administra; pide la contraseña (mínimo 8 caracteres)
/srv/ftth/bin/usuarios agregar NOMBRE --red CARCA   # ve solo esa red (--red se puede repetir)
/srv/ftth/bin/usuarios redes NOMBRE CARCA GOYA      # cambia qué redes ve; con --todas pasa a administrar
/srv/ftth/bin/usuarios clave NOMBRE                 # cambia la contraseña
/srv/ftth/bin/usuarios quitar NOMBRE                # borra el usuario y cierra sus sesiones
```

Las redes se nombran como en el visor o por su número. Los cambios de redes
valen al instante, sin volver a entrar. Los usuarios que existían antes de
0.8.0 quedan como administradores.

La sesión dura 30 días desde el último uso, así que en el teléfono no hay que
entrar cada vez. Tras 8 intentos fallidos en 15 minutos, la IP o el usuario
quedan bloqueados hasta un cuarto de hora. Las contraseñas se guardan con scrypt;
los tokens de sesión, como hash. Cada cambio en la red queda registrado con
quién lo hizo y cuándo.

### Wispro y el panel de la OLT

Se conectan desde el servidor, red por red. El token de la API de Wispro (en
Wispro: Configuración avanzada → ISP) se escribe ahí mismo, sin que se vea, y
queda en `/srv/ftth/data/integraciones.json`, que solo lee el usuario del
servicio: nunca pasa por el visor.

```bash
sudo /srv/ftth/bin/integraciones ver                                 # qué tiene conectado cada red
sudo /srv/ftth/bin/integraciones wispro ALVATIC                      # pide el token y lo prueba
sudo /srv/ftth/bin/integraciones panel ALVATIC http://10.10.0.230:8080  # pregunta cuál de sus OLT es de la red
sudo /srv/ftth/bin/integraciones probar ALVATIC                      # cuánto encuentra de cada lado
sudo /srv/ftth/bin/integraciones quitar ALVATIC                      # desconecta (o: quitar ALVATIC panel)
```

La red se nombra como en el visor o por su número. traza solo lee: no cambia
nada en Wispro ni en la OLT (salvo que se le pida pasar las cajas a Wispro,
ver «Sincronización con Wispro»). Lee las NAPs, los contratos y los clientes de
Wispro cada 5 minutos como mucho, las ONTs del panel cada minuto y la
historia de cada ONT cada 5 minutos ("Actualizar", en la ficha, lee todo de
nuevo). Si el panel tiene varias OLT (por ejemplo la de otra empresa),
`integraciones panel` pregunta cuáles son de la red (o se indican con
`--olt N`): sin eso no se lee ninguna. Los clientes de una OLT que no está en
el panel (por ejemplo una V-SOL) igual se pueden medir en vivo por Wispro.

Cualquier usuario de la red ve sus contratos de Wispro (nombres, direcciones,
ONTs) y puede pedir mediciones en vivo; un usuario que no tiene asignada la
red no ve nada de ella. Para alojar a varias empresas en una instalación, cada
una va en su red, con sus usuarios asignados a esa red (ver Usuarios).

#### Sincronización con Wispro (0.18.0)

Una rutina dentro de la API trae solos al mapa los clientes de Wispro y los
mantiene al día. Se prende red por red:

```bash
sudo /srv/ftth/bin/integraciones sincronizar CARCARAÑA ahora         # una vuelta ya, y muestra qué hizo
sudo /srv/ftth/bin/integraciones sincronizar CARCARAÑA on --naps     # la rutina, cada 2 minutos
sudo /srv/ftth/bin/integraciones sincronizar CARCARAÑA on --cada 60  # más seguido (60 s es lo mínimo)
sudo /srv/ftth/bin/integraciones sincronizar CARCARAÑA               # cómo está
sudo /srv/ftth/bin/integraciones sincronizar CARCARAÑA off
sudo /srv/ftth/bin/integraciones naps-a-wispro CARCARAÑA             # qué cajas faltan en Wispro (no cambia nada)
sudo /srv/ftth/bin/integraciones naps-a-wispro CARCARAÑA --aplicar --limite 1   # crea una, para mirarla en Wispro
sudo /srv/ftth/bin/integraciones naps-a-wispro CARCARAÑA --aplicar   # crea las demás
```

- **Cada vuelta** lee Wispro (cuatro pedidos a su nube) y **no le pide nada
  a la OLT**: la potencia y si la ONT está en línea salen de la lectura de la
  OLT que traza ya hace (cada minuto el estado, cada 5 la potencia), por el
  número de serie que tiene el contrato. Un cliente dado de alta en Wispro
  aparece en el mapa en menos de `cada_s` (2 minutos) y el visor lo muestra a
  los 10 segundos.
- **Altas.** Cada contrato que no tiene su cliente en el mapa se agrega, con
  su nombre, número de contrato y de abonado, dirección, ONT y caja. Va
  donde lo ubica Wispro; si Wispro no tiene su ubicación (o está a más de 2
  km de su caja), al lado de su caja, marcado «ubicación aproximada». Sin
  ubicación ni caja no se puede poner: queda en la lista de lo que no se hizo.
  Lo que podría ser un cliente ya dibujado (el mismo nombre cerca, dos veces)
  no se agrega: se confirma desde la caja, como siempre.
- **Vínculo y cambios.** Un cliente dibujado que tiene la ONT o el número de
  contrato de un contrato queda vinculado. A los vinculados la rutina les
  lleva lo que vino de Wispro (nombre, estado, caja, ONT, dirección, números)
  y completa lo vacío; lo que se cargó a mano y no vino de Wispro no se toca.
  Si alguien corrige a mano en traza algo que vino de Wispro (el nombre, el
  estado, la dirección), desde ahí ese dato es de traza y la rutina no lo
  pisa. Un cliente que se borra del mapa a mano no se vuelve a agregar.
  La posición: se mueve con Wispro mientras nadie lo haya movido; si un
  técnico lo puso en su casa, queda ahí. La ficha del cliente dice su estado
  «En Wispro» (habilitado, alertado, degradado, deshabilitado o baja).
- **Bajas.** Un contrato que Wispro ya no tiene queda «baja» en la ficha; no
  se borra nada. Si de una vez desaparecen muchos (más del 20 % y más de 5),
  no se marca ninguno: es más probable una lista incompleta de Wispro. Por
  lo mismo, si Wispro devuelve los contratos sin la lista de clientes o de
  cajas, esa vuelta no toca nada.
- **Cajas a Wispro** (`--naps`, o el comando `naps-a-wispro`). Las cajas del
  mapa que Wispro no tiene se crean en Wispro (nombre, ubicación y bocas;
  la OLT y el puerto PON se eligen en Wispro, la API no los deja escribir)
  y quedan vinculadas. Wispro exige la capacidad: una caja sin sus bocas
  cargadas en traza va con 16. Una caja con el mismo nombre en Wispro solo se
  vincula. Una caja que tiene a menos de 150 m una NAP de Wispro de otro
  nombre no se crea (podría ser la misma): se vincula a mano desde su ficha.
  Tampoco las cajas «proyectado» o «baja», ni las que repiten el nombre de
  otra. Si Wispro deja de listar una NAP que ya estaba vinculada, no se crea
  ninguna hasta aclararlo (así no se duplican). Una caja que Wispro rechaza
  queda en la lista de lo que no se hizo y no frena a las demás. La rutina
  crea hasta 20 por vuelta, y la API y el comando no crean a la vez (un
  candado de archivo por red).
- Lo que hace queda en el historial con el usuario `wispro-sync`. La última
  vuelta se ve en `GET /api/integracion/sincronizacion?red=N` y en el log del
  servicio. Si Wispro falla, no se toca nada y se reintenta (cada vez más
  espaciado, hasta 10 minutos).
- Si la misma cuenta de Wispro está conectada en otra red, cada red trae solo
  los contratos de sus cajas.

El tablero de la OLT usa esa misma conexión: muestra la OLT (o las OLT) que
se indicó para la red, y nunca las de otra red aunque estén en el mismo
panel. Su historial propio va en `/srv/ftth/data/olt.db` (sin nombres: solo
números de serie, puertos y cuentas): se anota cada 5 minutos, a los ocho
días queda una anotación por hora y se guarda poco más de un año. Entra en
la copia diaria.

Para ver cómo responden Wispro y el panel, sin guardar nada y sin mostrar
claves ni datos de los clientes:
`python3 herramientas/muestras-olt-wispro.py`. Para ver todo lo que entrega
el panel (todas sus rutas y la forma de cada respuesta de lectura: placas,
puertos, uplinks, tráfico), sin llamar nada que cambie algo ni que lea la
OLT en el momento: `python3 herramientas/muestras-panel.py --olt N`. Para ver
cómo responde una OLT por SNMP: `python3 herramientas/muestras-snmp.py --red N`
(como root) lee la OLT cargada en traza para esa red, con su conexión
guardada, y muestra qué placa dice tener en cada slot, la óptica de cada
puerto PON (potencia de salida del SFP, temperatura, corriente, tensión), el
tráfico de cada puerto medido con cada contador que puede tener (los estándar
de 64 y de 32 bits y los de Huawei para los puertos GPON, para ver cuáles se
mueven) y las primeras filas de cada tabla de ONT que traza lee, con cuánto
tarda cada una. No muestra la dirección, la comunidad, números de serie
enteros ni descripciones, y solo lee. Para una OLT que no está cargada,
`--olt N` (toma la dirección del panel) o `--host DIRECCIÓN` (y `--puerto`):
ahí pide la community sin mostrarla. Para ver cómo están las
ubicaciones de las NAPs y de los contratos en Wispro, por OLT (solo cuentas y
distancias): `python3 herramientas/ubicaciones-wispro.py RED` (el número de la
red).

### Las OLT de cada red

Hay dos maneras de que traza lea la OLT de una red, y se pueden combinar:

- **Un panel de OLT** (el de arriba, `integraciones panel`): traza le pide al
  panel lo que el panel ya leyó.
- **Directo**: traza lee la OLT por SNMP. Es lo que sirve para una red cuya
  OLT está en otro lado (se llega por una IP pública) o que no tiene panel.

Las OLT se cargan desde el visor, en el tablero de la OLT, pestaña *Equipos*,
"Agregar una OLT". Solo quien administra (los demás ven la OLT dibujada, sin
cómo se llega a ella). Se indica:

- el **nombre** con que se la va a ver y la **dirección** (IP o nombre) con
  que el servidor llega a ella;
- el **modelo**: de ahí sale el dibujo del chasis. Están los Huawei MA5800 y
  EA5800 (X17, X15, X7 y X2) y los de la familia anterior: MA5680T y MA5600T
  (el mismo chasis, que viene de 21 pulgadas, con 16 placas de servicio y el
  control en los slots 9 y 10, o de 19, con 14 y el control en 7 y 8),
  MA5683T y MA5603T, y MA5608T. Si no se elige, se deduce de dónde tiene las
  placas de control y de energía; si la OLT no las informa, hay que elegirlo;
- la **lectura**: puerto UDP (161) y comunidad de SNMP v2c. Alcanza con una
  comunidad de solo lectura;
- la **consola** (opcional): SSH o Telnet, puerto, usuario y clave. Por ahora
  se usa solo para comprobar que se puede entrar; conviene un usuario de
  consulta;
- la **hora de la OLT** (la zona de su reloj), para ubicar las caídas que
  ella anota.

"Probar la conexión" se puede usar antes de guardar: dice si la OLT respondió
por SNMP y qué entrega (su nombre, las placas, el chasis, cuántos puertos PON
y ONT, si da la potencia de los puertos y de las ONT) y si se pudo entrar por
la consola. Si no anduvo, dice qué revisar. Lo más común:

- en la OLT: que exista la comunidad de lectura (`display snmp-agent
  community read` la muestra; `snmp-agent community read LA-COMUNIDAD` la
  crea) y que la OLT acepte SNMP desde la dirección con que le llega el
  servidor de traza. Una Huawei puede filtrar SNMP por dirección (`sysman
  firewall snmp`): con el filtro prendido solo les contesta a los rangos
  permitidos, que se cargan con `sysman ip-access snmp DESDE HASTA` (uno por
  cada sistema que la lee: traza, otro monitoreo). Prender el filtro sin
  haber cargado antes esos rangos deja a todos sin respuesta;
- para una OLT de otra red: en el router que tiene delante, reenviar UDP 161
  (y el puerto de la consola, si se usa) hacia la OLT, mejor limitado a la IP
  pública con que sale el servidor de traza. SNMP v2c no viaja cifrado: si se
  puede, conviene un túnel (VPN) en vez de publicar el puerto;
- para probar SSH el servidor necesita el cliente (`apt install
  openssh-client`); sin él, la prueba solo dice si el puerto responde.

La comunidad y la clave se escriben en el visor, viajan por HTTPS y quedan en
`/srv/ftth/data/integraciones.json` (solo lo lee el usuario del servicio). No
vuelven a salir del servidor: al cambiar una OLT, su casilla aparece vacía y
se completa solo para cambiarla. Si se cambia la dirección o el puerto, hay
que escribirlas de nuevo: lo guardado no se le manda a otro equipo.
`integraciones ver` lista las OLT cargadas, sin esos dos datos.

Qué lee traza de una OLT cargada, y cada cuánto: cada minuto, el estado de
cada ONT (en línea o no, por qué cayó y cuándo) y el tráfico de cada puerto;
cada cinco minutos, la potencia que recibe cada ONT, la distancia, las placas
y la óptica de cada puerto PON (lo que emite, temperatura, tensión y
corriente). Solo lee (GET y GETBULK): no cambia nada en la OLT. "Actualizar",
en el tablero, la lee en el momento. Con eso anda todo lo demás (novedades,
puertos, ONT, cajas, la señal en el mapa) igual que con un panel. La historia
de cada ONT la guarda traza (su potencia cada 15 minutos; a los ocho días,
una lectura cada seis horas), junto con el tráfico de cada puerto, en
`olt.db`.

Una OLT que ya viene de un panel también puede tener cargada su conexión
("Cargar su conexión", en su tarjeta): sus ONT las sigue dando el panel y de
la OLT se lee lo que el panel no informa (lo que emite cada puerto PON).

Por ahora se leen OLT Huawei: MA5800 y EA5800 y la familia anterior (MA5600T,
MA5680T, MA5603T, MA5683T y MA5608T), que publican las mismas tablas
(HUAWEI-XPON-MIB). El tráfico de cada puerto sale de los contadores estándar
(IF-MIB); en la familia anterior los de los puertos GPON no se mueven, y el
tráfico de esos puertos se toma de la tabla de Huawei
(`hwGponOltEthernetStatisticTable`).

### Publicarlo con nombre y HTTPS

Sin HTTPS el navegador no entrega la ubicación del GPS, así que para usarlo en
la calle hace falta un nombre de dominio y un certificado.

```bash
./instalar.sh --dominio mapa.ejemplo.com.ar
```

Eso publica en el puerto 80. Con el DNS apuntando al servidor y el puerto 80
abierto desde internet:

```bash
apt-get install -y certbot
certbot certonly --webroot -w /srv/ftth/acme -d mapa.ejemplo.com.ar \
     --deploy-hook "systemctl reload nginx"
./instalar.sh --dominio mapa.ejemplo.com.ar
```

La segunda ejecución detecta el certificado, activa HTTPS con HTTP/2 y
redirige el puerto 80 al 443. Las renovaciones de certbot siguen funcionando
solas porque la validación queda servida por HTTP, sin login.

Si adelante ya hay un proxy que termina el HTTPS, usar
`--dominio NOMBRE --puerto 8080`: publica por nombre en ese puerto y no
configura certificados.

### Opciones

`./instalar.sh --ayuda` las lista todas. Las más usadas:

| Opción | Para qué |
|---|---|
| `--dominio NOMBRE` | Publicar por nombre (80 y, con certificado, 443) |
| `--puerto N` | Elegir el puerto HTTP |
| `--bbox O,S,E,N` y `--nombre-mapa X` | Otra zona para el mapa de calles |
| `--actualizar-mapa` | Bajar el build más nuevo de OpenStreetMap |
| `--sin-mapa`, `--sin-nginx` | Saltar esas partes |
| `--volver`, `--volver-mapa` | Volver a la versión anterior del visor o del mapa |
| `--simular` | Mostrar sin ejecutar |

Los servicios escuchan solo en la propia máquina: el de sesión en
`127.0.0.1:8900` y la API en `127.0.0.1:8901`. Si alguno de esos puertos está
ocupado, `FTTH_AUTH_PORT=8910 FTTH_API_PORT=8911 ./instalar.sh …` usa otros
(hay que repetir las variables en cada ejecución). La API solo atiende
pedidos que trae nginx con una clave que comparten (generada en la
instalación): ningún otro programa de la máquina puede hablarle haciéndose
pasar por un usuario.

## Dónde queda cada cosa

```
/srv/ftth/
  web -> releases/0.8.0-xxxxxxxx         visor en uso (enlace; se cambia de forma atómica)
  releases/                              versión en uso y la anterior
  config/config.local.js                 ajustes de esta instalación; el script nunca lo pisa
  tiles/argentina-AAAAMMDD-xxxx.pmtiles  mapa de calles (xxxx resume la zona)
  tiles/mundo-AAAAMMDD.pmtiles           el mundo a poco zoom (fondo al alejar)
  tiles/basemap.json                     dice qué archivos usa el visor
  auth/ftth-auth.py                      servicio de sesión (Python, sin dependencias)
  api/ftth-api.py                        API de la red (Python, sin dependencias)
  data/ftth.db                           usuarios y sesiones (SQLite)
  data/red.db                            redes, elementos, cables, cartas de empalme e historial (SQLite)
  data/olt.db                            lo que traza anota de la OLT de cada red cada 5 minutos (SQLite)
  data/api.secreto                       clave entre nginx y la API
  data/integraciones.json                Wispro y el panel de la OLT de cada red (con el token; solo el usuario ftth)
  bin/usuarios                           administración de usuarios
  bin/integraciones                      conectar una red con Wispro y con el panel de la OLT
  bin/respaldo                           copia de seguridad de las bases
  bin/pmtiles                            herramienta que recorta el mapa
  acme/                                  validación de Let's Encrypt
  backups/                               copias del sitio de nginx anteriores (últimas 10)
/etc/nginx/sites-available/ftth.conf   sitio de nginx
/etc/nginx/ftth-api-secreto.inc        la clave para la API, que el sitio incluye (solo root)
/etc/systemd/system/ftth-auth.service  servicio de sesión (usuario de sistema ftth)
/etc/systemd/system/ftth-api.service   API de la red (usuario de sistema ftth)
/etc/systemd/system/ftth-respaldo.*    copia de seguridad diaria (servicio y timer)
/root/respaldos-ftth/                  las copias de seguridad
/var/log/nginx/ftth.access.log, ftth.error.log
journalctl -u ftth-auth / -u ftth-api  registro de los servicios (cada cambio en la red deja una línea)
```

## Mantenimiento

**Actualizar.** En la carpeta del repositorio, `git pull` y `./instalar.sh`
con las mismas opciones de siempre. Si algo falla a mitad de camino, el visor
anterior sigue en uso. `--volver` vuelve al visor anterior. Antes de cambiar
la API, el script copia la red en `/root/respaldos-ftth/FECHA-antes-de-VERSIÓN/`:
una API nueva puede actualizar la estructura de la base, y una API vieja no
abre una base nueva; para volver atrás del todo se restaura esa copia.

**Volver a una versión anterior.** `--volver` vuelve solo el visor. De 0.11.0 a
0.10.0 alcanza con `git checkout 986b241` e instalar (mismas bases; el
historial de la OLT, `olt.db`, queda sin usarse y se puede borrar). De 0.10.0 a
0.9.1 alcanza con `git checkout e76e818` e instalar (mismas bases). De 0.9.1 a
0.9.0 alcanza con `git checkout 0903002` e instalar (mismas bases). De 0.9.0 a
0.8.0 alcanza con `git checkout db29936` e instalar (mismas bases; solo cambian
el visor, la API y el servicio de sesión). De 0.8.0 a
0.7.1 alcanza con `git checkout c3ffdc3` e instalar: la base de la red es la
misma, y la de usuarios tiene una columna más que 0.7.1 no mira (todos vuelven
a ver todas las redes). De 0.7.1 a 0.7.0 alcanza con `git checkout 6be07f1` e
instalar (misma base). De 0.7.0 a 0.6.1 alcanza con `git checkout 8353557` e
instalar: misma estructura de base (lo que se trajo de Wispro queda como
cualquier otro elemento). De 0.6.1 a 0.6.0 alcanza con `git checkout 5ea5b6d`
e instalar (solo cambia el visor). De 0.6.0 a 0.5.0 alcanza con
`git checkout 59f7e0f` e instalar: misma estructura de base; la conexión con
Wispro queda guardada sin usarse y los clientes agregados desde Wispro quedan
como cualquier otro. La copia diaria de 0.5.0 no incluye `integraciones.json`
(queda igual en `data/`), y `bin/integraciones` queda pero no anda con la API
de 0.5.0: se puede borrar con `rm /srv/ftth/bin/integraciones`. De 0.5.0 a
0.4.0 alcanza con `git checkout 6006a67` e instalar: usan la misma estructura
de base. Después hay que recargar la página en todos los dispositivos (una
pestaña de 0.5.0 que quede abierta puede borrar cómo están acomodadas las
cartas), y lo acomodado se pierde en cada carta la primera vez que se cambia
un cable de lado en 0.4.0. Para volver a una versión con una estructura de
base anterior (por ejemplo de 0.4.0 a 0.3.0), se restaura la copia que el
script hizo antes de actualizar y se instala la versión vieja; lo cargado
después de esa copia se pierde:

```bash
systemctl stop ftth-api
cp /root/respaldos-ftth/AAAAMMDD-HHMMSS-antes-de-0.4.0/red.db /srv/ftth/data/red.db
rm -f /srv/ftth/data/red.db-wal /srv/ftth/data/red.db-shm
chown ftth:ftth /srv/ftth/data/red.db
git checkout 67b5a4e          # el commit de 0.3.0 (cada versión tiene el suyo en CHANGELOG.md)
./instalar.sh --dominio …      # las mismas opciones de siempre
```

Para volver a la última: `git checkout main && git pull && ./instalar.sh …`.
Las copias con etiqueta (las de antes de actualizar) no se borran solas.

**Copia de seguridad.** Se hace sola todos los días a las 03:30 (con hasta 20
minutos de margen al azar) y quedan las últimas 30 en `/root/respaldos-ftth/`
(otra cantidad: `FTTH_RESPALDOS=60 ./instalar.sh …`). A mano:
`sudo /srv/ftth/bin/respaldo`. Cada copia es coherente aunque haya gente
cargando: los usuarios (`ftth.db`), la red (`red.db`), el historial de la OLT
(`olt.db`), los ajustes y la
conexión con Wispro y el panel (`integraciones.json`, con el token). La
réplica del contenedor a otro nodo no reemplaza estas copias (replica también
lo que se borra), y conviene llevarlas además fuera del servidor. Para
restaurar: `systemctl stop ftth-api ftth-auth`, copiar los `.db` y
`integraciones.json` a `/srv/ftth/data/` (dueño `ftth`; `integraciones.json`
con permisos 600; borrando los `-wal` y `-shm` que haya), y
`systemctl start ftth-auth ftth-api`.

**Actualizar las calles.** `./instalar.sh --actualizar-mapa` baja el build del
día, lo verifica y recién entonces lo pone en uso. `--volver-mapa` vuelve al
anterior. Con una vez cada uno o dos meses alcanza. Si en una localidad falta
una calle, se puede cargar en openstreetmap.org y aparece en el build
siguiente.

**Ajustes.** Se editan en `/srv/ftth/config/config.local.js`; los valores
posibles están comentados en `web/js/config.js`. Ejemplo: arrancar en híbrido
y quitar las ortofotos.

```js
export default {
  initialBase: 'hybrid',
  ortho: null,
};
```

**Quitar todo.** `./desinstalar.sh` saca el sitio de nginx, detiene los
servicios y deja los archivos. Con `--borrar-datos` también borra lo que el
kit puso en `/srv/ftth` (usuarios y red incluidos: hacer antes un respaldo) y
el usuario de sistema `ftth`. No desinstala nginx ni lo detiene.

**nginx detenido.** El script no inicia un nginx que encuentre parado (puede
estar así a propósito): avisa y se detiene. Solo lo inicia cuando lo instaló él
mismo.

## Sobre las imágenes satelitales

Es el punto débil de cualquier opción gratuita, y conviene saberlo antes de
salir a relevar:

- **Esri** tiene imagen propia hasta el nivel 17 de mosaicos (alrededor de 1 m
  por píxel) en la mayor parte del interior. Alcanza para ver manzanas, techos
  y calles; no para distinguir un poste. Más allá de ese nivel el servicio
  devuelve un mosaico gris; el visor lo detecta y amplía la imagen del nivel
  anterior, por eso al acercar mucho se ve borroso en lugar de gris.
- **Ortofotos del IGN**: donde existen son mucho más nítidas (vuelos sobre
  ciudades y vuelos con dron sobre localidades chicas), pero son de 2011 a 2022
  y el servidor del IGN es lento. La licencia permite copiarlas, así que para
  una localidad puntual conviene bajarlas una vez y servirlas desde acá.
- **Para producción con Esri** corresponde una cuenta de ArcGIS Location
  Platform (tiene un nivel gratuito) y usar en `imagery.template` la plantilla
  con `?token=` que indica su documentación. No está escrita en el kit porque
  sin una clave no se pudo probar.

## Con otro servidor web

`./instalar.sh --sin-nginx` deja los archivos e instala los dos servicios, y
no configura nada más. El servidor que se use tiene que:

1. publicar `/srv/ftth/web/` como raíz del sitio;
2. publicar `/srv/ftth/tiles/` en `/tiles/` aceptando peticiones `Range`;
3. publicar `/srv/ftth/config/config.local.js` en `/config.local.js`;
4. entregar los archivos `.mjs` con tipo `text/javascript`;
5. pasar `/auth/` a `http://127.0.0.1:8900` y exigir, para todo lo demás
   salvo `/login.html` y `/assets/ui/`, que `GET /auth/check` (con las cookies
   del visitante) responda 200; si responde 401, redirigir a `/login.html`;
6. pasar `/api/` a `http://127.0.0.1:8901` solo con sesión (sin sesión,
   responder 401 sin redirigir), agregando dos cabeceras: `X-Usuario` con lo
   que devolvió `/auth/check` en su cabecera `X-Usuario`, y `X-Ftth-Secreto`
   con el contenido de `/srv/ftth/data/api.secreto`; pisar cualquier
   `X-Usuario` que mande el navegador.

En nginx eso es `auth_request`; `/etc/nginx/sites-available/ftth.conf` de una
instalación normal sirve de referencia.

## Pruebas

`python3 -m unittest discover -s pruebas` prueba el servicio de sesión (login,
lo que le dice a nginx de cada usuario, la migración de la base de usuarios) y
la API (redes por usuario, validaciones, cables pegados que siguen a los
elementos, conflictos entre dos usuarios, historial, clave de nginx, cartas de
empalme y su disposición) con una base temporal, y las integraciones contra un
Wispro y un panel de la OLT falsos que responden como los reales (cajas,
contratos y cómo se cruza cada uno con los clientes del mapa, ONTs por número
de serie o por el número de contrato de su descripción, mediciones en vivo,
fallas y plazos, agregar dos veces a la vez, traer toda la red de Wispro,
deshacerlo y traerla dos veces a la vez, elegir sus OLT y quitar lo de la que
no se usa, NAPs amontonadas, el estado de las ONT para la señal, las cajas
con sus lecturas, el tablero de la OLT con sus novedades y su historial, el
comando `integraciones`), y las OLT cargadas en traza contra una OLT Huawei
de mentira (`pruebas/olt_falsa.py`: SNMP y Telnet en la misma máquina): la
lectura por SNMP, cargar, cambiar y quitar una OLT (y que la comunidad y la
clave no vuelvan a salir), la prueba de conexión, el tablero de una red que
se lee directo con su historial y su tráfico, el chasis de una OLT del
panel, y las placas de la carta de un nodo vinculadas con las reales (lo que
la API da de cada puerto, qué se acepta al vincular y que una placa real va
una sola vez por red).
`node pruebas/fibras.test.mjs` prueba la lógica de fibras, colores, recorridos,
potencias y señal (qué tiene luz, en qué sentido y con qué clientes abajo,
dónde se juntan los recorridos de varios clientes y, con una placa vinculada,
la potencia que parte de lo que emite el puerto y el estado de la luz según
lo que se lee de él) del visor, y
`node pruebas/integracion.test.mjs` la medición virtual, la estabilidad y el
resumen de cada caja, `node pruebas/zona.test.mjs` lo que se cuenta en una
zona (los metros de la parte de cada cable que queda adentro, las bocas, los
splitters, las cajas lejos de su ubicación de Wispro),
`node pruebas/causas.test.mjs` cómo se separan las ONT caídas por su causa
(sin luz, sin energía, sin causa), `node pruebas/caidas.test.mjs` la lógica de
la pestaña «Caídas» (duraciones, filtros, orden, lo nuevo),
`node pruebas/clientes-filtro.test.mjs` qué clientes deja en el mapa el botón
«Caídos» (por causa, potencia, PON, NAP o nombre en cualquier orden), y
`node pruebas/equipos.test.mjs` cómo se escribe un
tráfico y dónde va cada slot en el frente de cada chasis (Node 20.19 o más
nuevo; el de Debian 13 sirve).
Las pruebas en navegador (Chromium con Playwright, contra una instalación de
prueba con un Wispro y un panel falsos) están en `pruebas/navegador/`, con su
`LEEME.md`: no son para la instalación en uso.

## Qué se probó y qué no

Probado de punta a punta en Ubuntu 24.04 con nginx 1.24, en un contenedor sin
systemd: instalación desde cero, actualización desde 0.2.0 tal como está en
producción (con la API caída a mitad de camino, el visor viejo sigue en uso),
segunda ejecución sin cambios, vueltas atrás, publicación por dominio, HTTPS
con un certificado de prueba, login y desinstalación. Las herramientas se
probaron en Chromium en escritorio (mouse) y en teléfono emulado (táctil,
390 × 844 y 375 × 667): crear redes, los siete tipos de elemento, cables
pegados, mover un poste y que el cable lo siga, editar el trazado (arrastrar,
agregar y quitar puntos), conflicto entre dos usuarios, borrar, buscar,
recargar, cortes de conexión, y la mira del teléfono. Hubo además una revisión
independiente del código; sus hallazgos quedaron corregidos.

Probado en una instalación real (0.2.0, Debian 13 en LXC con systemd): la
descarga de `pmtiles` desde GitHub, systemd para nginx y el servicio de
sesión, y la emisión del certificado con certbot.

Probado en la instalación real (Debian 13 en LXC con systemd): el servicio
`ftth-api` (0.3.0 a 0.5.0), la actualización de 0.3.0 a 0.4.0 con la copia
previa y la migración de la base, la de 0.4.0 a 0.5.0 con la comprobación de
que atiende la API nueva, y la copia diaria del timer de systemd.

La integración con Wispro y el panel de la OLT (0.6.0) se escribió con las
respuestas reales de los dos (leídas el 14/10/2026 con
`herramientas/muestras-olt-wispro.py`) y se probó contra versiones falsas que
responden igual, en las pruebas de la API y en Chromium (escritorio, teléfono,
modo oscuro), y tuvo dos revisiones independientes: sus hallazgos quedaron
corregidos (entre otros, que agregar dos veces no duplique clientes, que un
contrato no quede con dos clientes, que no se mezcle la OLT de otra empresa y
que una ficha no tarde más que el minuto que espera nginx). Contra el Wispro y
el panel reales se prueba con `integraciones probar` después de instalar.
Traer la red de Wispro (0.7.0) se probó igual, contra el Wispro falso, en las
pruebas de la API y en Chromium (escritorio, teléfono, modo oscuro), y tuvo
una revisión independiente: sus hallazgos quedaron corregidos (poder deshacer
después de cerrar la pantalla, una caja dibujada a mano cerca de una de
Wispro, una NAP que Wispro entrega dos veces, la misma cuenta en dos redes, el
foco con el teclado). Con la red real, la vista previa dice qué va a agregar y
qué no antes de cambiar nada. Las redes por usuario (0.8.0) se probaron en la
API, en el servicio de sesión y en Chromium con dos usuarios (uno que
administra y uno con una sola red), más la actualización desde 0.7.1 con la
base de usuarios real del sandbox. La 0.7.1 salió de traerla en la red real:
126 NAPs de Wispro estaban en pares (la misma caja en la OLT vieja y en la
nueva) y una caja dibujada a mano apartaba todas las de alrededor; se probó
con un Wispro falso que repite esos casos.

El tablero de la OLT (0.11.0) se probó contra un panel falso con cinco
puertos PON y 66 ONT (un puerto caído, una caja caída entera, señal al
límite, ONT sin contrato, la OLT de otra empresa en el mismo panel), en las
pruebas de la API y en Chromium (escritorio, 390 × 844 y modo oscuro), con
1600 ONT para los tiempos (leer y resumir, unos 15 ms) y con la
actualización desde 0.10.0. Del panel real usa lo que ya usaban las fichas
(la lista de ONT, la serie y los eventos de cada una y los umbrales); la
forma de los puntos de la serie no estaba en las muestras, así que traza
acepta varias (si no entiende ninguna, muestra la tendencia sin la curva).

Las OLT cargadas en traza y su lectura directa (0.12.0) se probaron contra
una OLT de mentira armada con las tablas que publica Huawei (HUAWEI-XPON-MIB
y HUAWEI-DEVICE-MIB): en las pruebas de la API (con Python 3.11 y 3.13), en
Chromium (escritorio, 390 × 844 y modo oscuro) y con la actualización desde
0.11.0, la vuelta a 0.11.0 y la subida de nuevo. El cliente SNMP propio se
comparó con net-snmp (mismas filas y valores que `snmpwalk` contra `snmpd`);
la prueba de la consola, contra un servidor OpenSSH (SSH) y contra la OLT de
mentira (Telnet). Los dibujos de los chasis X17, X7 y X2 siguen las figuras
de la descripción de hardware de Huawei; el X15 se dibuja como el X17 con dos
slots menos (su figura no la tuve a la vista).

Los chasis de la familia anterior (0.12.1) siguen las figuras de la
descripción de hardware de Huawei "SmartAX MA5600T/MA5603T/MA5608T" (edición
24): la 2-3 (el chasis de 21 pulgadas), la 2-10 (el de 19), la 2-21 (MA5603T)
y las 2-29 y 2-30 (MA5608T, con una placa de energía o con dos), con las
medidas de cada placa. Se probaron con la OLT de mentira armada con un juego
de placas de cada chasis (H801SCUN, H801MCUD, H805GPFD, H802GPBD, H801GPBC,
H801GICF, H801X2CS, H801PRTE, H801MPWC, H801MPWE, H801CITD): que se reconozca
el chasis por sus placas, que cada slot quede en su lugar y que ninguno se
pise con otro. Que la red cargue aunque el mapa de fondo no llegue se prueba
en Chromium dejando sin respuesta a los servidores de afuera.

La lectura directa se probó además contra una OLT de verdad (14/11/2026): una
MA5680T de 19 pulgadas en producción, por su dirección pública, con 973 ONT.
"Probar la conexión" entregó todo (placas con su nombre, 64 puertos PON, ONT,
potencia de los puertos y de las ONT) y el chasis se reconoció por sus placas;
guardada, el tablero mostró las ONT, las potencias y la óptica de cada puerto.
Ahí se vio que en esa familia los contadores estándar de los puertos GPON no
se mueven (el tráfico daba cero) y que la OLT no informa placas en los slots
de energía (tampoco su consola las lista, con `display board 0`): en el
dibujo esos lugares dicen "energía" y que la OLT no las informa, en vez de
mostrarse vacíos.

El tráfico de los puertos PON tomado de la tabla de Huawei (0.12.3) se
comprobó en esa misma OLT con `herramientas/muestras-snmp.py --red N`: los
contadores estándar de 64 bits de sus puertos GPON no se mueven, los de la
tabla de Huawei sí (y los estándar de 32 bits también), la tabla se lee en
0,6 s y lo que baja por todos los puertos PON (1,72 Gb/s) coincide con lo que
entra por el puerto de subida (1,73 Gb/s). Una lectura completa de las 973
ONT lleva unos 42 s (la potencia de cada ONT es lo que más tarda).

Las placas del nodo vinculadas con las reales, el zoom de la carta en columnas
y "lo que alimenta un puerto" (0.13.0) se probaron con las pruebas de la API,
las de Node y en Chromium (`placas.mjs`: escritorio, teléfono de 390 × 844 y
modo oscuro) contra el panel de mentira y contra la OLT de mentira leída
directo: vincular y desvincular, agregar eligiendo la placa real, la potencia
que parte de lo que emite el puerto, un puerto que se queda sin ONT en línea
(en la carta, en el mapa y dónde buscar el corte) y el zoom con botones, con
Control y la rueda y con dos dedos. Falta verlo con la OLT de verdad y, el
zoom con dos dedos, en un teléfono de verdad.

El aspecto nuevo (0.14.0: la barra de arriba, las herramientas con "Editar
red", los menús de capas y de la sesión, oscuro y claro, todo más chico) se
probó en Chromium con las pruebas de siempre, que pasan sin cambios en lo que
miran, y con `barra.mjs` (escritorio y teléfono de 390 × 844, y a 360 px de
ancho): que las dos barras entren en la pantalla, que con mouse los botones
sean bajos y con dedos se puedan tocar, que los avisos no tapen los menús ni
la leyenda, que la ficha no tape los botones del mapa, el aspecto claro y que
se recuerde, la página de entrada, que el punto medio que separa datos tenga
su ancho, y que el fondo de "mouse encima" valga solo donde hay mouse (0.14.1:
en una pantalla táctil, un botón recién apagado no queda marcado, y lo que se
aprieta se marca mientras se lo aprieta). Además se miraron una por una las pantallas en los dos
aspectos, en escritorio y en teléfono. Falta verlo en un teléfono de verdad
(el tamaño de la letra a la luz del día y que el iPhone no agrande la página
al escribir en un campo) y en Safari y Firefox (ahí, también el punto medio:
si su archivo de letra no se cargara, se vería pegado a lo que sigue, como
antes).

Los filtros, contar en una zona, la traza al nodo, el cartel al pasar el
mouse y la ubicación de las cajas en Wispro (0.15.0) se probaron con las
pruebas de Node (`fibras.test.mjs` y `zona.test.mjs`), la de la API (los
contratos de cada caja y el puerto de la NAP, si Wispro lo tiene) y en Chromium
(`filtros.mjs`: escritorio, teléfono de 390 × 844 y aspecto claro) contra el
Wispro y el panel de mentira: ocultar las NAP y que se recuerde, una zona
arrastrando el mouse y con dos toques, "Lo que se ve", la traza por la fibra,
por los cables y la que no llega, el cartel con los puertos de Wispro y los de
la carta, traer una caja a su ubicación de Wispro (sola y desde una zona) y
copiar sus coordenadas. Falta verlo con el Wispro de verdad: si alguna cuenta
carga el puerto de la NAP en el contrato, con qué nombre lo entrega su API
(traza busca `nap_port`, `nap_port_number` y `port_number`).

Cortar y unir cables y la luz animada (0.16.0) se probaron con las pruebas
de la API y en Chromium (`corte.mjs`: escritorio, teléfono y aspecto claro):
cortar el troncal en un punto suelto, que la traza siga por la fibra, cambiar
el trazado de un pedazo, volver a unirlos y que la botella del corte se vaya;
"Luz" en la carta y los cables con potencia en el mapa. Falta en un teléfono
de verdad: tocar el cable justo para cortarlo.

No se pudo probar, y hay que mirarlo en el uso real:

- La lectura directa contra una MA5800 o una EA5800 de verdad, y contra las
  otras de la familia anterior (MA5683T, MA5608T): el nombre de cada placa,
  cuánto tarda en dar la potencia de todas las ONT (la pide de a 20, con 10
  segundos de espera; si no llega, sigue con lo demás y lo avisa) y la hora
  de las caídas (según la zona que se indique para el reloj de la OLT).
- La consola por SSH contra una OLT de verdad (las que tienen años usan
  algoritmos que el cliente de hoy trae apagados; traza los habilita si el
  cliente del servidor todavía los tiene).
- El tablero de la OLT con el panel real: los textos de las causas de caída
  (traza reconoce LOS, LOF y dying gasp; lo demás va como "sin causa") y la
  curva de cada ONT.

- Teléfonos reales, Safari y Firefox (en especial arrastrar y pellizcar en
  la carta, en los dos modos).
- La medición en vivo por Wispro (`status_ont`) con una ONT real: su
  respuesta se tomó de la documentación de Wispro.
- Cómo informa el panel una ONT apagada (si conserva su última potencia:
  traza la toma como sin señal) y cómo se llaman sus eventos de caída (en las
  muestras solo apareció "appeared"; traza reconoce offline, down, LOS y
  dying gasp).
- Ubuntu 22.04 y la arquitectura arm64.

## Licencias

Ver `LICENCIAS.md`. Las atribuciones que exige cada fuente ya se muestran en el
mapa y no hay que quitarlas.
