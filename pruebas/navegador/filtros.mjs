// Lo de 0.15.0: el menú de filtros (qué se ve en el mapa y que se recuerde), contar lo que
// hay en una zona (arrastrando el mouse, con dos toques en el teléfono, o lo que se ve), la
// traza de una caja al nodo (por la fibra, por los cables o que no llega), el cartel al
// pasar el mouse sobre una NAP (bocas, clientes con su puerto y su potencia) y la ubicación
// de la caja en Wispro (traerla y copiar las coordenadas). Deja todo como estaba.
//   node filtros.mjs [movil] [claro]
import { abrir, CAPTURAS, comprobar, terminar } from './lib.mjs';

const movil = process.argv.includes('movil');
const claro = process.argv.includes('claro');
const { browser, ctx, page, errores } = await abrir({ ...(movil ? { ancho: 390, alto: 844, movil: true } : {}), claro });
await ctx.grantPermissions(['clipboard-read', 'clipboard-write']);
const sufijo = `${movil ? '-movil' : ''}${claro ? '-claro' : ''}`;
const texto = (sel) => page.textContent(sel).then((t) => (t ?? '').replace(/\s+/g, ' ').trim());
const tituloFicha = () => texto('#ficha .ficha-titulo strong').catch(() => '');
const elementoDe = (nombre) => page.evaluate((n) => {
  const e = [...window.ftth.herramientas.red.state.elementos.values()].find((x) => x.properties.nombre === n);
  return e ? { id: e.id, coords: e.geometry.coordinates, version: e.properties.version } : null;
}, nombre);
const elegir = (nombre) => page.evaluate((n) => {
  const { red, ficha } = window.ftth.herramientas;
  const e = [...red.state.elementos.values()].find((x) => x.properties.nombre === n);
  window.ftth.map.jumpTo({ center: e.geometry.coordinates, zoom: 17 });
  red.seleccionar('elemento', e.id);
  ficha.verElemento(e);
  return e.id;
}, nombre);
// Dónde está un punto [lon, lat] en la pantalla.
const enPantalla = (coords) => page.evaluate((c) => {
  const p = window.ftth.map.project(c);
  const r = window.ftth.map.getCanvas().getBoundingClientRect();
  return { x: r.left + p.x, y: r.top + p.y };
}, coords);
const api = (method, ruta, body) => page.evaluate(async ([m, r, b]) => {
  const res = await fetch(r, { method: m, headers: b ? { 'Content-Type': 'application/json' } : {}, body: b ? JSON.stringify(b) : undefined });
  return { status: res.status, data: await res.json().catch(() => null) };
}, [method, ruta, body]);
// (la versión de un elemento es la de la red cuando cambió: crece, pero no de a uno)
const esperarVersion = (id, version) => page.waitForFunction(([i, v]) => (window.ftth.herramientas.red.state.elementos.get(i)?.properties.version ?? 0) >= v,
  [id, version], { timeout: 20000 });
const enMapa = (tipo) => page.evaluate((t) => window.ftth.map.queryRenderedFeatures({ layers: ['red-elementos'] })
  .filter((f) => f.properties.tipo === t).length, tipo);

await page.evaluate(() => window.ftth.herramientas.verTodaLaRed());
await page.waitForTimeout(900);

// --- El menú de filtros: qué hay en la red y qué se ve
await page.click('#filtros-toggle');
await page.waitForSelector('#filtros-panel:not([hidden]) .filtro-fila');
const filaNap = page.locator('#filtros-panel .filtro-fila', { hasText: 'NAP' });
comprobar((await filaNap.locator('small').textContent()) === '10', 'el menú de filtros dice cuántas NAP hay en la red (10)');
comprobar(/km|m$/.test(await page.locator('#filtros-panel .filtro-fila', { hasText: 'Cables troncal' }).locator('small').textContent()),
  'y los metros de cada tipo de cable');
await page.screenshot({ path: `${CAPTURAS}filtros-menu${sufijo}.png` });
comprobar((await enMapa('nap')) >= 8, 'las NAP se ven en el mapa');
await filaNap.locator('input').uncheck();
await page.waitForTimeout(400);
comprobar((await enMapa('nap')) === 0, 'al destildar NAP, las NAP dejan de verse');
comprobar((await enMapa('cliente')) > 0, 'y lo demás sigue a la vista');
comprobar((await texto('#filtros-toggle')).includes('Filtros · 1') || movil, 'el botón avisa que hay algo oculto');
comprobar(await page.evaluate(() => document.querySelector('#filtros-toggle').classList.contains('con-filtro')), 'y lleva el acento');
// Lo oculto no se toca: un toque sobre una NAP no abre su ficha.
await page.keyboard.press('Escape');
const hp2 = await elementoDe('HP1C2');
await page.evaluate((c) => window.ftth.map.jumpTo({ center: c, zoom: 18 }), hp2.coords);
await page.waitForTimeout(400);
const p2 = await enPantalla(hp2.coords);
await page.mouse.click(p2.x, p2.y);
await page.waitForTimeout(400);
comprobar((await tituloFicha()) !== 'HP1C2', 'una NAP oculta no se elige al tocarla');
await page.evaluate(() => window.ftth.herramientas.ficha.cerrar());
// Se recuerda al volver a abrir la página.
await page.reload();
await page.waitForFunction(() => window.ftth?.herramientas?.red?.state?.cargada === true);
await page.waitForTimeout(500);
comprobar((await enMapa('nap')) === 0, 'lo oculto se recuerda al volver a abrir la página');
await page.click('#filtros-toggle');
await page.locator('#filtros-panel').getByRole('button', { name: 'Mostrar todo' }).click();
await page.waitForTimeout(400);
comprobar((await enMapa('nap')) >= 1, '«Mostrar todo» las vuelve a mostrar');
comprobar(!(await texto('#filtros-toggle')).includes('·'), 'y el botón vuelve a decir solo Filtros');
await page.keyboard.press('Escape');

// --- Contar lo que hay en una zona
await page.evaluate(() => window.ftth.herramientas.verTodaLaRed());
await page.waitForTimeout(800);
const todo = await page.evaluate(() => {
  const s = window.ftth.herramientas.red.state;
  const pts = [...s.elementos.values()].map((e) => e.geometry.coordinates);
  const lons = pts.map((p) => p[0]);
  const lats = pts.map((p) => p[1]);
  const cuenta = {};
  for (const e of s.elementos.values()) cuenta[e.properties.tipo] = (cuenta[e.properties.tipo] ?? 0) + 1;
  return { o: Math.min(...lons) - 0.0006, s: Math.min(...lats) - 0.0006, e: Math.max(...lons) + 0.0006, n: Math.max(...lats) + 0.0006, cuenta };
});
await page.click('#filtros-toggle');
await page.locator('#filtros-panel').getByRole('button', { name: 'Marcar una zona' }).click();
await page.waitForSelector('#modo:not([hidden])');
comprobar(/esquina|Arrastrá/.test(await texto('#modo-texto')), 'marcar una zona dice qué hacer');
await page.evaluate((t) => window.ftth.map.fitBounds([[t.o, t.s], [t.e, t.n]], { padding: 90, duration: 0 }), todo);
await page.waitForTimeout(300);
const a = await enPantalla([todo.o, todo.n]);
const b = await enPantalla([todo.e, todo.s]);
if (movil) {
  // En el teléfono: dos toques, en dos esquinas opuestas.
  await page.touchscreen.tap(a.x, a.y);
  await page.waitForTimeout(250);
  comprobar(/opuesta/.test(await texto('#modo-texto')), 'después del primer toque pide la esquina opuesta');
  await page.touchscreen.tap(b.x, b.y);
} else {
  await page.mouse.move(a.x, a.y);
  await page.mouse.down();
  await page.mouse.move((a.x + b.x) / 2, (a.y + b.y) / 2, { steps: 5 });
  comprobar(await page.evaluate(() => window.ftth.map.getSource('red-zona').serialize().data.features.length === 1), 'mientras se arrastra, se ve el rectángulo');
  await page.mouse.move(b.x, b.y, { steps: 5 });
  await page.mouse.up();
}
await page.waitForFunction(() => document.querySelector('#ficha .ficha-titulo strong')?.textContent === 'Zona', null, { timeout: 10000 });
// Las bocas y la ubicación de Wispro llegan con la señal.
await page.waitForFunction(() => /Bocas/.test(document.querySelector('#ficha')?.textContent ?? ''), null, { timeout: 30000 });
const zona = await texto('#ficha');
comprobar(zona.includes(`NAP${todo.cuenta.nap}`), `la zona cuenta las ${todo.cuenta.nap} NAP`);
comprobar(zona.includes(`Clientes${todo.cuenta.cliente}`), `y los ${todo.cuenta.cliente} clientes`);
comprobar(zona.includes(`Botellas${todo.cuenta.botella}`) && zona.includes(`Nodos${todo.cuenta.nodo}`), 'la botella y el nodo');
comprobar(/Cable tendido[\d,]+ (km|m)/.test(zona) && /Troncal/.test(zona) && /Bajada/.test(zona), 'los metros de cable, por tipo');
comprobar(/Fibra[\d,]+ (km|m) \(cada cable por sus fibras\)/.test(zona), 'y los de fibra');
comprobar(/Bocas\d+ en total · \d+ ocupadas · \d+ libres/.test(zona), 'las bocas de las NAP: en total, ocupadas y libres');
comprobar(/Splitters3 \(3 de 1x8\)/.test(zona), 'los splitters de las cartas');
comprobar(/están donde dice Wispro/.test(zona), 'y que las cajas están donde dice Wispro');
comprobar(await page.evaluate(() => window.ftth.map.getSource('red-zona').serialize().data.features.length === 1), 'la zona queda marcada en el mapa');
await page.screenshot({ path: `${CAPTURAS}filtros-zona${sufijo}.png` });
// Copiar el resumen.
await page.locator('#ficha').getByRole('button', { name: 'Copiar resumen' }).click();
await page.waitForTimeout(200);
const copiado = await page.evaluate(() => navigator.clipboard.readText()).catch(() => '');
comprobar(/^Zona de .*\nNodos: 1\n/.test(copiado) && copiado.includes('Cable tendido'), '«Copiar resumen» deja el resumen en el portapapeles');
// Una caja de la lista lleva a su ficha.
await page.locator('#ficha .zona-cajas').getByRole('button', { name: 'HP1C4' }).click();
await page.waitForFunction(() => document.querySelector('#ficha .ficha-titulo strong')?.textContent === 'HP1C4');
comprobar(await page.evaluate(() => window.ftth.map.getSource('red-zona').serialize().data.features.length === 0), 'al ir a una caja, la zona se borra del mapa');
// Lo que se ve en la pantalla.
await page.click('#filtros-toggle');
await page.locator('#filtros-panel').getByRole('button', { name: 'Lo que se ve' }).click();
await page.waitForFunction(() => document.querySelector('#ficha .ficha-titulo strong')?.textContent === 'Zona');
comprobar((await texto('#ficha')).includes('Lo que se ve en la pantalla'), '«Lo que se ve» cuenta lo que está en la pantalla');
await page.locator('#ficha').locator('.ficha-acciones').getByRole('button', { name: 'Cerrar', exact: true }).click();
comprobar(await page.evaluate(() => window.ftth.map.getSource('red-zona').serialize().data.features.length === 0), 'al cerrar, la zona se borra');
// Cancelar a mitad de camino.
await page.click('#filtros-toggle');
await page.locator('#filtros-panel').getByRole('button', { name: 'Marcar una zona' }).click();
await page.locator('#modo').getByRole('button', { name: 'Cancelar' }).click();
comprobar(await page.isHidden('#modo') && (await page.evaluate(() => window.ftth.herramientas.modo())) === 'ver', 'Cancelar deja de marcar la zona');

// --- La traza de una caja al nodo
await elegir('HP1C1');
await page.locator('#ficha').getByRole('button', { name: 'Traza al nodo' }).click();
await page.waitForFunction(() => document.querySelector('#ficha .ficha-titulo strong')?.textContent === 'Traza al nodo');
let traza = await texto('#ficha');
comprobar(/Por la fibra: [\d,]+ (m|km) desde Nodo Central, MA5800 placa 1 PON 0 · llega con ≈ −?[\d,]+ dBm/.test(traza),
  'la traza de HP1C1 sigue la fibra desde el puerto PON, con la potencia al llegar');
comprobar(/Pasa por BOT-1/.test(traza) && /T1 · F1/.test(traza) && /D-HP1C1 · F1/.test(traza), 'dice por dónde pasa y por qué cable y fibra');
comprobar(await page.evaluate(() => window.ftth.map.getSource('red-recorrido').serialize().data.features.length === 2), 'y queda marcada en el mapa, tramo por tramo');
await page.screenshot({ path: `${CAPTURAS}filtros-traza${sufijo}.png` });
await page.locator('#ficha').getByRole('button', { name: 'Copiar' }).click();
await page.waitForTimeout(200);
comprobar((await page.evaluate(() => navigator.clipboard.readText()).catch(() => '')).startsWith('Traza de HP1C1 al nodo'), '«Copiar» la deja como texto');
await page.locator('#ficha').getByRole('button', { name: 'Volver a HP1C1' }).click();
await page.waitForFunction(() => document.querySelector('#ficha .ficha-titulo strong')?.textContent === 'HP1C1');
comprobar(await page.evaluate(() => window.ftth.map.getSource('red-recorrido').serialize().data.features.length === 0), '«Volver» lleva a la ficha y la traza se borra');
// Una caja sin cables: no llega.
await elegir('HP1C2');
await page.locator('#ficha').getByRole('button', { name: 'Traza al nodo' }).click();
await page.waitForFunction(() => /no llega a ningún nodo/.test(document.querySelector('#ficha')?.textContent ?? ''));
comprobar(true, 'una caja sin cables dice que no llega a ningún nodo');
// Con un cable, pero sin las fibras unidas: por los cables.
const bot = await elementoDe('BOT-1');
const nuevo = await api('POST', 'api/cables', { red: 1, nombre: 'D-prueba-traza', tipo: 'distribucion', fibras: 12,
  coords: [bot.coords, hp2.coords], nodos: [bot.id, hp2.id] });
comprobar(nuevo.status === 201, 'se dibuja un cable de la botella a HP1C2');
await page.evaluate(() => window.ftth.herramientas.red.sondear());
await page.waitForFunction((id) => window.ftth.herramientas.red.state.cables.has(id), nuevo.data.cable.id, { timeout: 20000 });
await elegir('HP1C2');
await page.locator('#ficha').getByRole('button', { name: 'Traza al nodo' }).click();
await page.waitForFunction(() => /Por los cables/.test(document.querySelector('#ficha')?.textContent ?? ''));
traza = await texto('#ficha');
comprobar(/Por los cables: [\d,]+ m hasta Nodo Central/.test(traza) && /Pasa por BOT-1/.test(traza),
  'sin las fibras unidas, la traza va por los cables, hasta el nodo');
comprobar(/D-prueba-traza · 12 F/.test(traza), 'con cada cable');
comprobar(await page.evaluate(() => window.ftth.map.getSource('red-recorrido').serialize().data.features.length === 2), 'y se marca en el mapa');
await page.locator('#ficha').locator('.ficha-acciones').getByRole('button', { name: 'Cerrar', exact: true }).click();

// --- Al pasar el mouse sobre una NAP (solo con mouse)
if (!movil) {
  await page.evaluate((c) => window.ftth.map.jumpTo({ center: c, zoom: 17 }), hp2.coords);
  await page.waitForTimeout(500);
  const q = await enPantalla(hp2.coords);
  await page.mouse.move(q.x + 40, q.y + 40);
  await page.mouse.move(q.x, q.y, { steps: 3 });
  await page.waitForSelector('.pasar-popup .pasar', { timeout: 10000 });
  await page.waitForFunction(() => /bocas ocupadas/.test(document.querySelector('.pasar-popup')?.textContent ?? ''), null, { timeout: 30000 });
  const cartel = await texto('.pasar-popup');
  comprobar(/HP1C2NAP/.test(cartel) && /\d+ de \d+ bocas ocupadas/.test(cartel), 'al pasar el mouse por una NAP: sus bocas ocupadas');
  comprobar(/Wispro: HP1C2/.test(cartel), 'su NAP de Wispro');
  const puertos = await page.$$eval('.pasar-popup .pasar-puerto', (xs) => xs.map((x) => x.textContent));
  comprobar(puertos.length >= 2 && puertos[0] === '1' && puertos[1] === '2', 'y cada cliente con su puerto (el que tiene Wispro), en orden');
  comprobar((await page.locator('.pasar-popup .pasar-clientes .nivel').count()) >= 2, 'y su potencia, de la OLT');
  await page.screenshot({ path: `${CAPTURAS}filtros-pasar${sufijo}.png` });
  await page.mouse.move(q.x + 120, q.y + 120, { steps: 3 });
  await page.waitForTimeout(300);
  comprobar(await page.locator('.pasar-popup').count() === 0, 'al salir de la caja, el cartel se va');
  // En una NAP con la carta, el puerto sale de la salida del splitter.
  const hp1 = await elementoDe('HP1C1');
  await page.evaluate((c) => window.ftth.map.jumpTo({ center: c, zoom: 17 }), hp1.coords);
  await page.waitForTimeout(400);
  const q1 = await enPantalla(hp1.coords);
  await page.mouse.move(q1.x + 40, q1.y + 40);
  await page.mouse.move(q1.x, q1.y, { steps: 3 });
  await page.waitForFunction(() => /HP1C1/.test(document.querySelector('.pasar-popup')?.textContent ?? ''), null, { timeout: 10000 });
  const puertos1 = await page.$$eval('.pasar-popup .pasar-puerto', (xs) => xs.map((x) => x.textContent).filter((x) => x !== '·'));
  comprobar(puertos1.length >= 3, 'en una NAP con su carta, el puerto de cada cliente sale de la salida del splitter');
  await page.mouse.click(q1.x, q1.y);
  await page.waitForTimeout(300);
  comprobar(await page.locator('.pasar-popup').count() === 0 && (await tituloFicha()) === 'HP1C1', 'un clic abre la ficha y el cartel se va');
}

// --- La ubicación de la caja en Wispro
const hp4 = await elementoDe('HP1C4');
await elegir('HP1C4');
await page.waitForFunction(() => /En Wispro: HP1C4/.test(document.querySelector('#ficha')?.textContent ?? ''), null, { timeout: 30000 });
comprobar((await texto('#ficha')).includes('Está en el mismo lugar que en Wispro'), 'la ficha dice que la caja está donde dice Wispro');
// Copiar sus coordenadas, para Wispro.
await page.locator('#ficha .ficha-copiar').click();
await page.waitForTimeout(200);
const esperado = `${hp4.coords[1].toFixed(6)}, ${hp4.coords[0].toFixed(6)}`;
comprobar((await page.evaluate(() => navigator.clipboard.readText()).catch(() => '')) === esperado, `«Copiar» deja latitud y longitud (${esperado})`);
// Corrida en el mapa: se trae a la de Wispro.
const movida = await api('PUT', `api/elementos/${hp4.id}`, { lon: hp4.coords[0] + 0.0005, lat: hp4.coords[1], version: hp4.version });
comprobar(movida.status === 200, 'se corre la caja unos 50 m en el mapa');
const v1 = movida.data.elemento.properties.version;
await esperarVersion(hp4.id, v1);
await elegir('HP1C4');
await page.waitForFunction(() => /En Wispro está a/.test(document.querySelector('#ficha')?.textContent ?? ''), null, { timeout: 30000 });
comprobar(/En Wispro está a (4\d|5\d) m de acá/.test(await texto('#ficha')), 'la ficha dice a cuántos metros está la de Wispro');
await page.screenshot({ path: `${CAPTURAS}filtros-wispro${sufijo}.png` });
await page.locator('#ficha').getByRole('button', { name: 'Llevar a la ubicación de Wispro' }).click();
await esperarVersion(hp4.id, v1 + 1);
const vuelta = await elementoDe('HP1C4');
comprobar(Math.abs(vuelta.coords[0] - hp4.coords[0]) < 1e-6 && Math.abs(vuelta.coords[1] - hp4.coords[1]) < 1e-6, '«Llevar a la ubicación de Wispro» la deja donde dice Wispro');
await page.waitForFunction(() => /Está en el mismo lugar que en Wispro/.test(document.querySelector('#ficha')?.textContent ?? ''), null, { timeout: 30000 });
comprobar(true, 'y la ficha lo dice');
// Desde una zona: varias juntas.
const v2 = await elementoDe('HP1C4');
const v2b = (await api('PUT', `api/elementos/${v2.id}`, { lon: v2.coords[0], lat: v2.coords[1] + 0.0004, version: v2.version })).data.elemento.properties.version;
await esperarVersion(v2.id, v2b);
await page.evaluate((c) => {
  const [lon, lat] = c;
  window.ftth.herramientas.mostrarZona([lon - 0.002, lat - 0.002, lon + 0.002, lat + 0.002]);
}, hp4.coords);
await page.waitForFunction(() => /en otro lugar que en Wispro/.test(document.querySelector('#ficha')?.textContent ?? ''), null, { timeout: 30000 });
comprobar(/1 está en otro lugar que en Wispro/.test(await texto('#ficha')), 'la zona dice qué cajas están en otro lugar que en Wispro');
await page.locator('#ficha').getByRole('button', { name: /Llevar la que está en otro lugar/ }).click();
await page.locator('#ficha .ficha-confirmar').getByRole('button', { name: 'Sí, moverlas' }).click();
await esperarVersion(v2.id, v2b + 1);
const v3 = await elementoDe('HP1C4');
comprobar(Math.abs(v3.coords[1] - hp4.coords[1]) < 1e-6, 'y la lleva a su lugar, con confirmación');
await page.locator('#ficha').getByRole('button', { name: 'Copiar coordenadas de todas' }).click();
await page.waitForTimeout(200);
comprobar((await page.evaluate(() => navigator.clipboard.readText()).catch(() => '')).startsWith('Caja\tNAP en Wispro\tLatitud\tLongitud\n'),
  'y copia las coordenadas de las cajas como tabla');

// --- Dejar todo como estaba
const borrar = await api('DELETE', `api/cables/${nuevo.data.cable.id}?version=${nuevo.data.cable.properties.version}`);
comprobar(borrar.status === 200, 'se borra el cable de prueba');
await browser.close();
terminar(errores);
