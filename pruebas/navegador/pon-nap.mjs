// Lo de 0.20.0: a qué puerto PON pega cada NAP. La ficha lo dice (según sus ONTs, anotado a mano o
// según Wispro), el cartel al pasar el mouse también, el buscador con "0/1/0" lleva a las NAP de
// ese puerto y el filtro de clientes las nombra. Una NAP sin clientes se anota a mano desde el
// formulario (con la forma 0/15/0). Deja todo como estaba.
//   node pon-nap.mjs [movil] [claro]
import { abrir, comprobar, terminar } from './lib.mjs';

const movil = process.argv.includes('movil');
const claro = process.argv.includes('claro');
const { browser, page, errores } = await abrir({ ...(movil ? { ancho: 390, alto: 844, movil: true } : {}), claro, senal: true });
const texto = (sel) => page.textContent(sel).then((t) => (t ?? '').replace(/\s+/g, ' ').trim());
const elegir = (nombre) => page.evaluate((n) => {
  const { red, ficha } = window.ftth.herramientas;
  const e = [...red.state.elementos.values()].find((x) => x.properties.nombre === n);
  red.seleccionar('elemento', e.id);
  ficha.verElemento(e);
  return e.id;
}, nombre);
const limpiarBuscador = async () => {
  await page.keyboard.press('Escape');
  await page.evaluate(() => { document.querySelector('#search-input').value = ''; document.activeElement?.blur(); });
  await page.waitForTimeout(200);
};
const soltar = () => page.evaluate(() => { window.ftth.herramientas.ficha.cerrar(); window.ftth.herramientas.red.seleccionar(null); });

// Las lecturas de la OLT y de Wispro.
await page.waitForFunction(() => window.ftth.herramientas.senal.pones().get(
  [...window.ftth.herramientas.red.state.elementos.values()].find((x) => x.properties.nombre === 'HP1C3').id)?.fuente === 'onts',
null, { timeout: 30000 });

// --- La ficha de la NAP
await elegir('HP1C3');
await page.waitForSelector('#ficha .ficha-datos');
let ficha = await texto('#ficha .ficha-datos');
comprobar(ficha.includes('Puerto PON0/1/1 · según 7 ONTs'), 'la ficha de HP1C3 dice a qué puerto PON pega, según sus ONTs');
comprobar(!ficha.includes('Puerto PON (anotado)'), 'sin anotar a mano no aparece el campo anotado');
await soltar();

// --- El buscador: un puerto PON lleva a sus NAP
if (movil) await page.click('#search-go');
await page.fill('#search-input', '0/1/0');
await page.keyboard.press('Enter');
await page.waitForSelector('#search-results:not([hidden]) li button');
const resultados = await page.$$eval('#search-results li', (li) => li.map((x) => x.textContent.replace(/\s+/g, ' ').trim()));
comprobar(resultados.length >= 2 && /^HP1C1/.test(resultados[0]) && /^HP1C2/.test(resultados[1]),
  `buscar 0/1/0 muestra primero HP1C1 y HP1C2 (${resultados.slice(0, 3).join(' | ')})`);
comprobar(/PON 0\/1\/0/.test(resultados[0]), 'el resultado de la NAP dice su PON');
await limpiarBuscador();

// --- El filtro de clientes con un puerto nombra las NAP de ese puerto
await page.evaluate(() => window.ftth.herramientas.filtrarClientes('0/1/1'));
await page.waitForFunction(() => /NAP en 0\/1\/1/.test(document.querySelector('.caidos-panel')?.textContent ?? ''), null, { timeout: 10000 }).catch(() => {});
const panel = await texto('.caidos-panel');
comprobar(/NAP en 0\/1\/1: HP1C3, HP1C4/.test(panel), 'el filtro con 0/1/1 dice qué NAP pegan en ese puerto');
await page.evaluate(() => document.querySelector('.caidos-panel button.caidos-quitar, .caidos-panel [data-quitar]')?.click());

// --- Una NAP sin clientes: se anota a mano (antes, lo que haya dejado una prueba cortada)
const borrarPrueba = () => page.evaluate(async () => {
  const { red } = window.ftth.herramientas;
  for (const e of [...red.state.elementos.values()].filter((x) => x.properties.nombre === 'NAP-PRUEBA-PON')) {
    await fetch(`api/elementos/${e.id}?version=${e.properties.version}`, { method: 'DELETE' });
  }
  await red.recargar();
});
await borrarPrueba();
const nueva = await page.evaluate(async () => {
  const { red } = window.ftth.herramientas;
  const base = [...red.state.elementos.values()].find((x) => x.properties.nombre === 'HP1C1').geometry.coordinates;
  const r = await fetch('api/elementos', { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ red: red.state.red, tipo: 'nap', nombre: 'NAP-PRUEBA-PON', estado: 'instalado', lon: base[0] + 0.004, lat: base[1] + 0.004, datos: {} }) });
  await red.recargar?.();
  return (await r.json()).elemento.id;
});
await page.waitForFunction((id) => window.ftth.herramientas.red.state.elementos.has(id), nueva, { timeout: 10000 });
await elegir('NAP-PRUEBA-PON');
await page.waitForSelector('#ficha .ficha-datos');
comprobar((await texto('#ficha .ficha-datos')).includes('Puerto PONsin dato: anotalo al editar la NAP'), 'una NAP sin clientes ni dato lo dice');

const editar = async (valor) => {
  await page.locator('#ficha').getByRole('button', { name: 'Editar' }).first().click();
  await page.waitForSelector('#ficha form.ficha-form');
  await page.fill('#ficha form.ficha-form [name="pon"]', valor);
  await page.locator('#ficha form.ficha-form').getByRole('button', { name: 'Guardar' }).click();
};
await editar('NAP-089');
await page.waitForTimeout(400);
comprobar(/0\/15\/0 \(marco\/placa\/puerto\)/.test(await texto('#ficha')), 'algo que no es un puerto no se guarda: lo explica');
await page.fill('#ficha form.ficha-form [name="pon"]', 'GPON 0/15/0');
await page.locator('#ficha form.ficha-form').getByRole('button', { name: 'Guardar' }).click();
await page.waitForFunction((id) => window.ftth.herramientas.red.state.elementos.get(id)?.properties.datos?.pon === '0/15/0', nueva, { timeout: 10000 })
  .catch(async (e) => { console.log('  ficha:', await texto('#ficha')); throw e; });
comprobar(true, 'se guarda normalizado: 0/15/0');
await elegir('NAP-PRUEBA-PON');
await page.waitForSelector('#ficha .ficha-datos');
ficha = await texto('#ficha .ficha-datos');
comprobar(ficha.includes('Puerto PON0/15/0 · anotado'), 'la ficha muestra el puerto anotado');
await soltar();

// Buscar 0/15/0 lleva directo a esa NAP.
if (movil) await page.click('#search-go');
await page.fill('#search-input', '0/15/0');
await page.keyboard.press('Enter');
await page.waitForSelector('#search-results:not([hidden]) li button');
comprobar(/^NAP-PRUEBA-PON/.test(await texto('#search-results li')), 'buscar 0/15/0 encuentra la NAP anotada');
await limpiarBuscador();

// Se deja todo como estaba.
await borrarPrueba();

await browser.close();
terminar(errores);
