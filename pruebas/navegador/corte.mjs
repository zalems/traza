// Lo de 0.16.0: cortar un cable en dos tocando el mapa (en un punto suelto se agrega una
// botella con las fibras empalmadas: la luz y la traza siguen), editar solo un pedazo y
// volver a unirlos; y la luz animada: en la carta, los pelos que llevan la potencia de la
// placa corren y dicen sus dBm; en el mapa, los cables con esa potencia se mueven y de
// cerca dicen con cuánto llegan. Deja todo como estaba.
//   node corte.mjs [movil] [claro]
import { abrir, CAPTURAS, comprobar, terminar } from './lib.mjs';

const movil = process.argv.includes('movil');
const claro = process.argv.includes('claro');
const { browser, page, errores } = await abrir({ ...(movil ? { ancho: 390, alto: 844, movil: true } : {}), claro });
const sufijo = `${movil ? '-movil' : ''}${claro ? '-claro' : ''}`;
const texto = (sel) => page.textContent(sel).then((t) => (t ?? '').replace(/\s+/g, ' ').trim());
const estado = () => page.evaluate(() => {
  const s = window.ftth.herramientas.red.state;
  const cables = [...s.cables.values()].map((c) => ({ id: c.id, nombre: c.properties.nombre, nodos: c.properties.nodos, coords: c.geometry.coordinates }));
  const botellas = [...s.elementos.values()].filter((e) => e.properties.tipo === 'botella').map((e) => e.properties.nombre);
  return { cables, botellas, fusiones: s.fusiones.size };
});
const elegirCable = (nombre) => page.evaluate((n) => {
  const { red, ficha } = window.ftth.herramientas;
  const c = [...red.state.cables.values()].find((x) => x.properties.nombre === n);
  red.seleccionar('cable', c.id);
  ficha.verCable(c);
  return c.id;
}, nombre);
const enPantalla = (coords) => page.evaluate((c) => {
  const p = window.ftth.map.project(c);
  const r = window.ftth.map.getCanvas().getBoundingClientRect();
  return { x: r.left + p.x, y: r.top + p.y };
}, coords);
const trazaDe = (nombre) => page.evaluate((n) => {
  const { red } = window.ftth.herramientas;
  const e = [...red.state.elementos.values()].find((x) => x.properties.nombre === n);
  window.ftth.herramientas.ficha.verElemento(e);
  return e.id;
}, nombre);
const tocar = async (p) => (movil ? page.touchscreen.tap(p.x, p.y) : page.mouse.click(p.x, p.y));

const antes = await estado();
const t1 = antes.cables.find((c) => c.nombre === 'T1');

// --- Cortar T1 en un punto suelto, a mitad de camino
await elegirCable('T1');
await page.locator('#ficha').getByRole('button', { name: 'Cortar' }).click();
await page.waitForSelector('#modo:not([hidden])');
comprobar(/donde lo querés cortar/.test(await texto('#modo-texto')), 'Cortar pide tocar el cable donde se corta');
const medio = [(t1.coords[0][0] + t1.coords[1][0]) / 2, (t1.coords[0][1] + t1.coords[1][1]) / 2];
await page.evaluate((c) => window.ftth.map.jumpTo({ center: c, zoom: 18 }), medio);
await page.waitForTimeout(300);
// Lejos del cable: no hace nada.
const lejos = await enPantalla([medio[0] + 0.0006, medio[1] + 0.0006]);
await tocar(lejos);
await page.waitForTimeout(200);
comprobar(!(await page.locator('#modo').getByRole('button', { name: 'Cortar acá' }).count()), 'tocar lejos del cable no elige nada');
await tocar(await enPantalla(medio));
await page.waitForFunction(() => /Cortar acá: se agrega la botella BOT-\d+/.test(document.querySelector('#modo-texto')?.textContent ?? ''));
comprobar(/«T1 \(2\)»/.test(await texto('#modo-texto')), 'dice qué va a pasar: una botella nueva y de ahí en adelante «T1 (2)»');
await page.screenshot({ path: `${CAPTURAS}corte-elegido${sufijo}.png` });
await page.locator('#modo').getByRole('button', { name: 'Cortar acá' }).click();
await page.waitForFunction(() => document.querySelector('#ficha .ficha-titulo strong')?.textContent === 'T1 (2)', null, { timeout: 15000 });
const despues = await estado();
const nuevaBot = despues.botellas.find((b) => !antes.botellas.includes(b));
comprobar(Boolean(nuevaBot), `se agregó la botella ${nuevaBot}`);
const a = despues.cables.find((c) => c.nombre === 'T1');
const b = despues.cables.find((c) => c.nombre === 'T1 (2)');
comprobar(a && b && a.nodos[0] === t1.nodos[0] && b.nodos.at(-1) === t1.nodos.at(-1) && a.nodos.at(-1) === b.nodos[0],
  'T1 va del nodo a la botella nueva y «T1 (2)» de ahí a BOT-1');
comprobar(despues.fusiones === antes.fusiones + 24, 'las 24 fibras quedaron empalmadas en la botella nueva');
comprobar(/Unir con el cable que sigue/.test(await texto('#ficha')), 'la ficha del pedazo nuevo ofrece volver a unirlo');
// La luz sigue: la traza de HP1C1 va por la fibra y pasa por la botella nueva.
await trazaDe('HP1C1');
await page.locator('#ficha').getByRole('button', { name: 'Traza al nodo' }).click();
await page.waitForFunction(() => /Por la fibra/.test(document.querySelector('#ficha')?.textContent ?? ''));
comprobar(new RegExp(`Pasa por ${nuevaBot}, BOT-1`).test(await texto('#ficha')), 'la traza de HP1C1 sigue por la fibra, pasando por el corte');
await page.locator('#ficha .ficha-acciones').getByRole('button', { name: 'Cerrar', exact: true }).click();

// --- Cambiar el trazado de un pedazo sin tocar el otro
const v = await page.evaluate((id) => window.ftth.herramientas.red.state.cables.get(id).properties.version, b.id);
const desvio = [(b.coords[0][0] + b.coords[1][0]) / 2 + 0.0002, (b.coords[0][1] + b.coords[1][1]) / 2];
const res = await page.evaluate(async ([id, c, ver]) => {
  const r = await fetch(`api/cables/${id}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ coords: [c.coords[0], c.desvio, c.coords[1]], nodos: [c.nodos[0], null, c.nodos[1]], version: ver }) });
  return r.status;
}, [b.id, { coords: b.coords, nodos: b.nodos, desvio }, v]);
comprobar(res === 200, 'se cambia el trazado de «T1 (2)» (un punto más) sin las uniones de T1');

// --- Volver a unir
await page.evaluate(() => window.ftth.herramientas.red.sondear());
await page.waitForFunction((id) => window.ftth.herramientas.red.state.cables.get(id)?.geometry.coordinates.length === 3, b.id);
await elegirCable('T1');
await page.locator('#ficha .cable-unir').getByRole('button', { name: new RegExp(`T1 \\(2\\) · en ${nuevaBot}`) }).click();
await page.waitForSelector('#ficha .ficha-confirmar:not([hidden])');
comprobar(/Se quitan los 24 empalmes de fibra con fibra/.test(await texto('#ficha')), 'antes de unir, dice que se quitan los 24 empalmes');
await page.screenshot({ path: `${CAPTURAS}corte-unir${sufijo}.png` });
await page.locator('#ficha .ficha-confirmar').getByRole('button', { name: 'Sí, unirlos' }).click();
await page.waitForFunction((id) => !window.ftth.herramientas.red.state.cables.has(id), b.id, { timeout: 15000 });
const unido = await estado();
const t1u = unido.cables.find((c) => c.nombre === 'T1');
comprobar(!unido.botellas.includes(nuevaBot), 'la botella del corte, vacía, se quitó');
comprobar(t1u.coords.length === 4 && t1u.nodos[2] === null && t1u.nodos[0] === t1.nodos[0] && t1u.nodos.at(-1) === t1.nodos.at(-1),
  'T1 vuelve a ir del nodo a BOT-1, con el trazado nuevo del pedazo (y el punto del corte, suelto)');
comprobar(unido.fusiones === antes.fusiones, 'y las uniones son las de antes');
await trazaDe('HP1C1');
await page.locator('#ficha').getByRole('button', { name: 'Traza al nodo' }).click();
await page.waitForFunction(() => /Por la fibra/.test(document.querySelector('#ficha')?.textContent ?? ''));
comprobar(/Pasa por BOT-1\./.test(await texto('#ficha')), 'la traza de HP1C1 vuelve a pasar solo por BOT-1');
await page.locator('#ficha .ficha-acciones').getByRole('button', { name: 'Cerrar', exact: true }).click();
// El trazado como estaba.
const v2 = await page.evaluate((id) => window.ftth.herramientas.red.state.cables.get(id).properties.version, t1.id);
await page.evaluate(async ([id, c, ver]) => fetch(`api/cables/${id}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ coords: c.coords, nodos: c.nodos, version: ver }) }), [t1.id, t1, v2]);

// --- La luz animada en la carta
await page.evaluate(() => {
  const { red } = window.ftth.herramientas;
  const e = [...red.state.elementos.values()].find((x) => x.properties.nombre === 'BOT-1');
  window.ftth.herramientas.carta.abrir(e.id);
});
await page.waitForSelector('#carta:not([hidden]) .carta-luz');
const luzBtn = page.locator('#carta .carta-luz');
if ((await luzBtn.getAttribute('aria-pressed')) === 'true') await luzBtn.click();
comprobar(!(await page.evaluate(() => document.querySelector('#carta').classList.contains('ver-luz'))), 'la carta arranca sin la animación');
await luzBtn.click();
await page.waitForFunction(() => document.querySelector('#carta').classList.contains('ver-luz'));
const flujos = await page.$$eval('#carta .carta-lineas .flujo', (xs) => xs.filter((x) => getComputedStyle(x).display !== 'none').length);
comprobar(flujos >= 3, `con «Luz», los pelos con potencia de la placa corren (${flujos})`);
const anim = await page.$eval('#carta .carta-lineas .flujo', (x) => getComputedStyle(x).animationName);
comprobar(anim === 'carta-flujo', 'con rayas que avanzan');
const dbm = await page.$$eval('#carta .flujo-dbm', (xs) => xs.map((x) => x.textContent));
comprobar(dbm.length >= 3 && dbm.every((x) => /^[−+]?\d+,\d dBm$/.test(x)), `y dicen sus dBm (${dbm.slice(0, 3).join(', ')})`);
comprobar(await page.$eval('#carta .carta-lineas .flujo', (x) => {
  // La luz entra por T1 (a la izquierda) y sale por las D: el trazo empieza del lado de T1.
  const m = x.getAttribute('d').match(/^M([\d.]+),[\d.]+.*C[^C]* ([\d.]+),[\d.]+$/);
  return m && Number(m[1]) < Number(m[2]);
}), 'en el sentido de la luz');
await page.screenshot({ path: `${CAPTURAS}corte-luz-carta${sufijo}.png` });
await page.reload();
await page.waitForFunction(() => window.ftth?.herramientas?.red?.state?.cargada === true);
await page.evaluate(() => {
  const { red } = window.ftth.herramientas;
  const e = [...red.state.elementos.values()].find((x) => x.properties.nombre === 'BOT-1');
  window.ftth.herramientas.carta.abrir(e.id);
});
await page.waitForSelector('#carta:not([hidden]) .carta-luz');
comprobar(await page.evaluate(() => document.querySelector('#carta').classList.contains('ver-luz')), '«Luz» se recuerda en el navegador');
await page.locator('#carta .carta-luz').click();
await page.keyboard.press('Escape');
await page.waitForSelector('#carta', { state: 'hidden' }).catch(() => {});

// --- En el mapa
await page.evaluate(() => window.ftth.herramientas.verTodaLaRed());
await page.click('.senal-boton:not(.olt-boton)');
await page.waitForFunction(() => (window.ftth.map.getSource('senal')?.serialize().data.features ?? []).some((f) => Number.isFinite(f.properties.potencia)), null, { timeout: 20000 });
const conPot = await page.evaluate(() => window.ftth.map.getSource('senal').serialize().data.features.filter((f) => Number.isFinite(f.properties.potencia)));
comprobar(conPot.length >= 4 && conPot.every((f) => / dBm · \d+ pelos?$/.test(f.properties.rotulo)), 'en el mapa, los tramos con la potencia de la placa la llevan, con su rótulo');
comprobar(await page.evaluate(() => JSON.stringify(window.ftth.map.getFilter('senal-flujo')).includes('potencia')), 'y se mueven (la capa del flujo los incluye)');
await page.evaluate((c) => window.ftth.map.jumpTo({ center: c, zoom: 17 }), medio);
await page.waitForTimeout(800);
const rotulos = await page.evaluate(() => window.ftth.map.queryRenderedFeatures({ layers: ['senal-dbm'] }).length);
comprobar(rotulos >= 1, 'de cerca se lee con cuánto llega');
comprobar(/Rayas que corren/.test(await texto('.senal-leyenda').catch(() => '')) || movil, 'la leyenda lo explica');
await page.screenshot({ path: `${CAPTURAS}corte-luz-mapa${sufijo}.png` });
await page.click('.senal-boton:not(.olt-boton)');

await browser.close();
terminar(errores);
