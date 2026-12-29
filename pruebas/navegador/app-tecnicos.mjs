// La app de los técnicos (web/app/) en un teléfono. No necesita una instalación: sirve web/ y
// contesta la API con datos fijos.   node pruebas/navegador/app-tecnicos.mjs
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium, comprobar, terminar, CAPTURAS } from './lib.mjs';

const WEB = fileURLToPath(new URL('../../web/', import.meta.url));
const TIPO = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png', '.webmanifest': 'application/manifest+json' };
const servidor = createServer(async (req, res) => {
  let ruta = normalize(decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (ruta.endsWith('/')) ruta += 'index.html';
  try {
    const cuerpo = await readFile(join(WEB, ruta));
    res.writeHead(200, { 'Content-Type': TIPO[extname(ruta)] ?? 'application/octet-stream' }).end(cuerpo);
  } catch { res.writeHead(404).end(); }
});
await new Promise((ok) => servidor.listen(0, '127.0.0.1', ok));
const BASE = `http://127.0.0.1:${servidor.address().port}`;

const enHoras = (h) => new Date(Date.now() + h * 36e5).toISOString();
const ana = { nombre: 'Gómez, Ana', contrato: 391, estado: 'enabled', direccion: 'San Martín 101', telefono: '+54 9 3476 15-123456',
  ubicacion: [-61.15, -32.85], nap: 'NAP-012', puerto: 3, sn: 'HWTC90BCF28A', ont: { nivel: 'bien', rx: -21.3, interfaz: '0/15/0' } };
const luis = { nombre: 'Pereyra Luis', contrato: 392, estado: 'enabled', direccion: 'Belgrano 523', telefono: null, ubicacion: null,
  nap: 'NAP-044', puerto: null, sn: null, ont: { nivel: 'caida', rx: null, motivo: 'energia', interfaz: '0/13/2' } };
const carla = { prospecto: true, nombre: 'Suárez Carla', contrato: null, estado: null, direccion: null, telefono: '3476 400111',
  ubicacion: [-61.16, -32.86], nap: null, puerto: null, sn: null, ont: null };
const orden = (n, extra) => ({ id: `o${n}`, numero: n, tipo: 'technical', estado: 'pending', inicio: enHoras(0), fin: null,
  tecnico_id: 'f', tecnico: 'Franco', descripcion: `Orden ${n}`, reclamo: null, cliente: null, ...extra });
const AGENDA = { configurada: { wispro: true, panel: true }, errores: [], leido: enHoras(0),
  empleados: [{ id: 'f', nombre: 'Franco' }, { id: 'n', nombre: 'Nino' }],
  ordenes: [orden(1, { tipo: 'installation', cliente: ana }), orden(2, { tecnico_id: 'n', tecnico: 'Nino', cliente: luis, reclamo: 7 }),
    orden(3, { inicio: null, tipo: 'installation', cliente: carla })],
  reclamos: [{ id: 'r8', numero: 8, titulo: 'Lento', descripcion: 'Anda lento', estado: 'finalized', creado: enHoras(-30), tecnico_id: 'n', tecnico: 'Nino', cliente: ana },
    { id: 'r7', numero: 7, titulo: 'Sin <b>internet</b>', descripcion: '<img src=x onerror="window.roto=1">', estado: 'assigned',
    creado: enHoras(-20), tecnico_id: 'n', tecnico: 'Nino', cliente: luis }] };
const CAIDAS = { errores: [], cuentas: { ahora: 1 }, ahora: [{ sn: 'S1', motivo: 'fibra', inicio: enHoras(-2), nombre: 'Pereyra Luis',
  contrato: 392, direccion: 'Belgrano 523', nap: 'NAP-044', interfaz: '0/13/2', ont_id: 4, larga: false, cortes_24h: 3 }] };

const browser = await chromium.launch();
const errores = [];
let sesion = true;
let falla = false;
let sinSenal = false;
const [fotos, subidas, escritos] = [[], [], []];
let altas = { habilitado: false, altas: [], errores: [] };
let wifi = { estado: 'sin_ont', espera: null, solo: null, reglas: 'Clave de 8 a 63 letras y números.', redes: [], una_sola: false, haciendo: false, falla: null, confirmado: null };
let contrato = null; // lo que contesta el servidor del interesado de la orden 3
let respuestas = []; // y lo que contesta al cargarlo
let alta = null; // lo que contesta el servidor del contrato 957
async function pagina(ancho = 390, claro = false) {
  const ctx = await browser.newContext({ viewport: { width: ancho, height: 844 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2, locale: 'es-AR' });
  if (claro) await ctx.addInitScript(() => localStorage.setItem('ftth.tema', 'claro'));
  await ctx.route((u) => /^\/(api|auth)\//.test(u.pathname), (route) => {
    const u = new URL(route.request().url());
    const metodo = route.request().method();
    const json = (status, body) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) });
    if (!sesion) return json(401, { error: 'sin sesión' });
    if (u.pathname === '/auth/session') return json(200, { usuario: 'franco' });
    if (u.pathname === '/api/redes') return json(200, { redes: [{ id: 2, nombre: 'CARCARAÑA' }] });
    if (falla) return json(502, { error: 'No se pudo leer el otro sistema.' });
    if (u.pathname === '/api/tecnicos/orden') return json(200, { errores: [], abierta: true, notas: [{ id: 'n1', texto: 'Fui y no había nadie', cuando: enHoras(-3) }], fotos });
    if (u.pathname === '/api/tecnicos/foto' && metodo === 'POST') {
      if (sinSenal) return route.abort();
      const cuerpo = route.request().postDataBuffer();
      subidas.push({ tipo: route.request().headers()['content-type'], cuerpo });
      const foto = { id: `f${subidas.length}`, cuando: enHoras(0), usuario: 'nino' };
      fotos.push(foto);
      return json(201, { foto });
    }
    if (u.pathname === '/api/tecnicos/foto' && metodo === 'DELETE') { fotos.splice(0, 1); return json(200, { ok: true }); }
    if (u.pathname === '/api/tecnicos/foto') return route.fulfill({ status: 200, contentType: 'image/jpeg', body: subidas[0].cuerpo });
    if (['/api/tecnicos/nota', '/api/tecnicos/terminar'].includes(u.pathname) && metodo === 'POST') {
      escritos.push([u.pathname, route.request().postDataJSON()]);
      return json(200, { ok: true });
    }
    if (u.pathname === '/api/tecnicos/altas') return json(200, altas);
    if (u.pathname === '/api/tecnicos/contrato' && metodo === 'POST') {
      escritos.push([u.pathname, route.request().postDataJSON()]);
      return json(...respuestas.shift());
    }
    if (u.pathname === '/api/tecnicos/contrato') return json(200, contrato);
    if (u.pathname === '/api/tecnicos/wifi' && metodo === 'POST') {
      escritos.push([u.pathname, route.request().postDataJSON()]);
      const d = escritos.at(-1)[1];
      if (wifi.estado === 'listo') wifi = { ...wifi, haciendo: true, falla: null, solo: null };
      else wifi = { ...wifi, espera: d.cancelar ? null : { nombre: d.nombre, nombre5: d.nombre5 ?? d.nombre, desde: 1 } };
      return json(202, { haciendo: true });
    }
    if (u.pathname === '/api/tecnicos/wifi') return json(200, wifi);
    if (u.pathname === '/api/tecnicos/alta/onts') return json(200, { onts: [{ serie: 'HWTC11112222', interfaz: '0/15/0' }, { serie: 'HWTC33334444', interfaz: '0/13/2' }] });
    if (u.pathname === '/api/tecnicos/alta/nap') { escritos.push([u.pathname, route.request().postDataJSON()]); alta.nap = 'NAP-089'; return json(200, { ok: true }); }
    if (u.pathname === '/api/tecnicos/alta' && metodo === 'POST') {
      escritos.push([u.pathname, route.request().postDataJSON()]);
      Object.assign(alta, { haciendo: alta.paso, falla: null });
      return json(202, { haciendo: alta.paso });
    }
    if (u.pathname === '/api/tecnicos/alta') return json(200, alta);
    if (u.pathname === '/api/tecnicos/agenda') return json(200, AGENDA);
    if (u.pathname === '/api/olt/caidas') return json(200, CAIDAS);
    if (u.pathname === '/api/tecnicos/clientes') return json(200, { errores: [], mas: false, clientes: /gomez|391/i.test(u.searchParams.get('q')) ? [ana] : u.searchParams.get('q') === '#392' ? [{ ...luis, telefono: '0341 555555' }] : [] });
    return json(404, { error: 'No existe esa ruta.' });
  });
  const page = await ctx.newPage();
  page.on('pageerror', (e) => errores.push(e.message));
  return page;
}
const entra = (page) => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth);

const page = await pagina();
await page.goto(`${BASE}/app/`);
await page.waitForSelector('article');
comprobar(await page.locator('article').count() === 3, 'las tres órdenes');
comprobar((await page.locator('h2').allTextContents()).join() === 'Hoy (2),Sin fecha (1)', 'agrupadas por día');
comprobar(await page.locator('a[href="tel:+5493476123456"]').count() === 1, 'llamar al cliente');
comprobar(await page.locator('a[href="https://wa.me/5493476123456"]').count() === 1, 'WhatsApp de ese cliente');
comprobar(await page.locator('a[href*="destination=-32.85,-61.15"]').count() === 1, 'cómo llegar');
comprobar(/Suárez Carla.*Cliente nuevo, todavía sin contrato/.test(await page.locator('article').last().textContent()), 'el alta muestra al interesado');
comprobar(!/null|undefined|false|NaN/.test(await page.textContent('main')), 'sin valores sueltos en las tarjetas');
comprobar(await entra(page), 'entra en 390 px');
await page.screenshot({ path: `${CAPTURAS}app-ordenes.png` });

await page.selectOption('#quien', 'f');
comprobar(await page.locator('article').count() === 2, 'solo las de Franco');
await page.reload();
await page.waitForSelector('article');
comprobar(await page.locator('article').count() === 2 && await page.inputValue('#quien') === 'f', 'se recuerda quién es');
await page.selectOption('#quien', '');

// Tocar la tarjeta (no solo el título) abre la orden, con todo; atrás vuelve al mismo lugar.
await page.evaluate(() => scrollTo(0, 150));
const antes = await page.evaluate(() => scrollY);
await page.locator('article').nth(1).locator('.texto').click({ force: true });
await page.waitForSelector('#volver:visible');
const detalle = await page.textContent('main');
comprobar(/Orden 2/.test(await page.textContent('h1')) && ['Pereyra Luis', '#392', 'Orden 2', 'Nino', 'NAP-044', '0/13/2', 'Belgrano 523'].every((t) => detalle.includes(t)), 'la orden abierta muestra todo');
comprobar(!/null|undefined|false|NaN/.test(detalle) && await entra(page), 'el detalle, sin valores sueltos y entra');
await page.screenshot({ path: `${CAPTURAS}app-orden.png`, fullPage: true });
await page.click('main a[href="#reclamos/r7"]');
await page.waitForFunction(() => document.querySelector('h1').textContent === 'Reclamo 7');
comprobar(await page.locator('main a[href="#ordenes/o2"]').count() === 1, 'del reclamo se llega a su orden');
await page.click('#volver');
await page.waitForFunction(() => document.querySelector('h1').textContent === 'Orden 2');
await page.goBack();
await page.waitForFunction(() => document.querySelector('h1').textContent === 'Órdenes');
comprobar(await page.evaluate(() => scrollY) === antes && antes > 0, 'atrás vuelve a la lista, en el mismo lugar');
await page.goto(`${BASE}/app/#ordenes/o1`);
await page.reload();
await page.waitForSelector('dl');
await page.click('#volver');
await page.waitForFunction(() => document.querySelector('h1').textContent === 'Órdenes');
comprobar(true, 'una orden recargada también vuelve a la lista');
await page.goto(`${BASE}/app/#ordenes/ya-no`);
await page.waitForFunction(() => /ya no está/i.test(document.querySelector('main').textContent));
comprobar(true, 'dice cuando la orden ya no está');
await page.click('[data-ir=reclamos]');
await page.waitForFunction(() => document.querySelector('h1').textContent === 'Reclamos');
comprobar((await page.locator('article h3').last().textContent()) === 'Sin <b>internet</b>' && !(await page.evaluate(() => window.roto)), 'el texto de Wispro no entra como HTML');
await page.screenshot({ path: `${CAPTURAS}app-reclamos.png` });

await page.click('[data-ir=caidas]');
await page.waitForFunction(() => document.querySelector('h1').textContent === 'Caídas');
comprobar(/Pereyra Luis · #392/.test(await page.textContent('article')) && /3 cortes en 24 h/.test(await page.textContent('article')), 'la caída con su cliente');
await page.screenshot({ path: `${CAPTURAS}app-caidas.png` });

await page.locator('article').first().click();
await page.waitForSelector('main a[href="tel:0341555555"]');
comprobar(/NAP-044/.test(await page.textContent('main')), 'la caída abierta trae la ficha y el teléfono');
await page.screenshot({ path: `${CAPTURAS}app-caida.png`, fullPage: true });

await page.click('[data-ir=clientes]');
await page.fill('#texto', 'gomez');
await page.waitForSelector('article');
comprobar(/-21,3 dBm/.test(await page.textContent('article')), 'la ficha con su potencia');
await page.screenshot({ path: `${CAPTURAS}app-clientes.png` });
await page.locator('article h3').click({ force: true });
await page.waitForSelector('dl');
comprobar(/HWTC90BCF28A/.test(await page.textContent('main')), 'el cliente abierto');
await page.click('#volver');
await page.fill('#texto', 'nadie');
await page.waitForFunction(() => /No encontré/.test(document.querySelector('main').textContent));
comprobar(true, 'dice cuando no encuentra');

await page.click('[data-ir=ordenes]');
falla = true;
await page.click('#actualizar');
await page.waitForSelector('.aviso');
comprobar(await page.locator('article').count() === 3, 'si falla la lectura, avisa y deja lo que había');
falla = false;

const chico = await pagina(320, true);
await chico.goto(`${BASE}/app/`);
await chico.waitForSelector('article');
comprobar(await entra(chico), 'entra en 320 px');
await chico.screenshot({ path: `${CAPTURAS}app-claro.png` });

sesion = false;
await page.reload();
await page.waitForURL(/login\.html\?volver=/);
sesion = true;
await page.reload();
await page.waitForURL(`${BASE}/app/#ordenes`); // a donde estaba
comprobar(true, 'sin sesión va a la entrada y con sesión vuelve a la app');
await page.goto(`${BASE}/login.html?volver=https://otro.ejemplo/`);
await page.waitForURL(`${BASE}/`);
comprobar(true, 'no vuelve a una dirección de afuera');


// Completar y cerrar una orden.
const t = await pagina();
await t.goto(`${BASE}/app/#ordenes/o2`);
await t.waitForSelector('#trabajo textarea');
await t.waitForFunction(() => /no había nadie/.test(document.querySelector('#trabajo').textContent));
comprobar(true, 'se ven las notas que ya tiene');
await t.fill('#trabajo textarea', 'Cambié el conector');
await t.evaluate(() => document.dispatchEvent(new Event('visibilitychange'))); // vuelve a leer y a dibujar
await t.waitForTimeout(400);
comprobar(await t.evaluate(() => document.activeElement?.tagName === 'TEXTAREA' && document.activeElement.value === 'Cambié el conector'), 'actualizar no corta lo que se escribe');
await t.reload();
await t.waitForSelector('#trabajo textarea');
comprobar(await t.inputValue('#trabajo textarea') === 'Cambié el conector', 'el borrador queda si la app se cierra');
// Una foto grande, como las de la cámara.
const grande = Buffer.from(await t.evaluate(async () => {
  const c = new OffscreenCanvas(4000, 3000);
  const x = c.getContext('2d');
  for (let i = 0; i < 3000; i++) { x.fillStyle = `hsl(${i * 37 % 360} 80% 50%)`; x.fillRect(i * 911 % 4000, i * 577 % 3000, 300, 200); }
  return [...new Uint8Array(await (await c.convertToBlob({ type: 'image/jpeg', quality: 0.95 })).arrayBuffer())];
}));
sinSenal = true;
await t.setInputFiles('#elegir', [{ name: 'a.jpg', mimeType: 'image/jpeg', buffer: grande }]);
await t.waitForSelector('#reintentar:visible');
comprobar(subidas.length === 0, 'sin señal, la imagen queda para reintentar');
sinSenal = false;
await t.click('#reintentar');
await t.waitForSelector('#fotos img');
const { tipo, cuerpo } = subidas[0];
const medida = await t.evaluate(async (b) => { const m = await createImageBitmap(new Blob([new Uint8Array(b)])); return [m.width, m.height]; }, [...cuerpo]);
comprobar(tipo === 'image/jpeg' && cuerpo.length < 1e6 && medida.join() === '1600,1200', 'la imagen se achica antes de mandarla');
await t.setInputFiles('#sacar', [{ name: 'b.txt', mimeType: 'text/plain', buffer: Buffer.from('hola') }]);
await t.waitForFunction(() => /no se pudo abrir/i.test(document.querySelector('#aviso-trabajo').textContent));
comprobar(subidas.length === 1, 'lo que no es una imagen no se manda');
comprobar(await entra(t), 'el formulario entra en 390 px');
await t.screenshot({ path: `${CAPTURAS}app-completar.png`, fullPage: true });
await t.click('#guardar');
await t.waitForFunction(() => /guardada/i.test(document.querySelector('#aviso-trabajo').textContent));
comprobar(escritos[0][0] === '/api/tecnicos/nota' && escritos[0][1].texto === 'Cambié el conector' && escritos[0][1].tecnico === 'n' && await t.inputValue('#trabajo textarea') === '', 'la nota se guarda y el borrador se vacía');
await t.click('#cerrar');
comprobar(await t.locator('#cierre').isHidden() && /qué se hizo/i.test(await t.textContent('#aviso-trabajo')), 'no se cierra sin decir qué se hizo');
await t.fill('#trabajo textarea', 'Quedó andando');
await t.click('#cerrar');
await t.click('#confirmar');
comprobar(escritos.length === 1, 'no se cierra sin decir si se resolvió');
await t.click('text=Se resolvió');
await t.screenshot({ path: `${CAPTURAS}app-cerrar.png`, fullPage: true });
await t.click('#confirmar');
await t.waitForFunction(() => document.querySelector('h1').textContent === 'Órdenes');
comprobar(escritos[1][0] === '/api/tecnicos/terminar' && escritos[1][1].resultado === 'success' && escritos[1][1].texto === 'Quedó andando', 'el cierre');
comprobar(/Orden 2 cerrada/.test(await t.textContent('main')) && await t.locator('a[href="#ordenes/o2"]').count() === 0, 'la orden cerrada sale de la lista');
// El reclamo con una orden abierta manda a cerrarla; el finalizado se cierra.
await t.goto(`${BASE}/app/#reclamos/r7`);
await t.waitForFunction(() => document.querySelector('h1').textContent === 'Reclamo 7');
await t.waitForSelector('#trabajo textarea');
comprobar(await t.textContent('#titulo-trabajo') === 'Completar el reclamo' && await t.textContent('#cerrar') === 'Cerrar reclamo', 'el reclamo se completa como la orden');
await t.click('[data-ir=reclamos]');
await t.waitForFunction(() => document.querySelector('h1').textContent === 'Reclamos');
comprobar(/Finalizado, falta cerrarlo/.test(await t.textContent('main')), 'dice cuáles falta cerrar');
await t.locator('a[href="#reclamos/r8"]').click();
await t.fill('#trabajo textarea', 'Quedó bien');
await t.click('#cerrar');
comprobar(await t.locator('text=Se resolvió').isHidden(), 'un reclamo no pide resultado');
await t.screenshot({ path: `${CAPTURAS}app-cerrar-reclamo.png` });
await t.click('#confirmar');
await t.waitForFunction(() => document.querySelector('h1').textContent === 'Reclamos');
const [rutaR, r8] = escritos.at(-1);
comprobar(rutaR === '/api/tecnicos/terminar' && r8.reclamo === 'r8' && !('orden' in r8) && !('resultado' in r8) && r8.texto === 'Quedó bien', 'el cierre del reclamo');
comprobar(/Reclamo 8 cerrado/.test(await t.textContent('main')) && await t.locator('a[href="#reclamos/r8"]').count() === 0, 'el reclamo cerrado sale de la lista');
// Si se reabre en Wispro, vuelve a aparecer aunque la app siga abierta.
await t.evaluate(() => { const ahora = Date.now; Date.now = () => ahora() + 180000; });
await t.click('#actualizar');
await t.waitForSelector('a[href="#reclamos/r8"]');
await t.goto(`${BASE}/app/#ordenes/ya-no/1`);
await t.waitForSelector('#fotos img');
comprobar(await t.locator('#trabajo textarea').isHidden(), 'el enlace de Wispro muestra las imágenes de una orden cerrada, sin poder cargar');

// Dar un alta. Quien no la puede dar no la ve.
comprobar(await t.locator('a[href="#altas"]').count() === 0, 'sin permiso no aparecen las altas');
altas = { habilitado: true, errores: [], altas: [{ contrato: 957, nombre: 'Ríos Marta', direccion: 'Rivadavia 880', paso: 'ont' }, { contrato: 391, nombre: 'Gómez, Ana', direccion: 'San Martín 101', paso: 'mac', vieja: true }] };
alta = { paso: 'ont', faltan: [], haciendo: null, falla: null, ont: null, mac: null, ip: '10.46.0.9', nap: null, naps: [{ id: 'nap89', nombre: 'NAP-089', metros: 42 }, { id: 'nap90', nombre: 'NAP-090', metros: 130 }],
  cliente: { ...ana, nombre: 'Ríos Marta', contrato: 957, sn: null, ont: null, nap: null, puerto: null } };
AGENDA.ordenes.push(orden(9, { tipo: 'installation', cliente: alta.cliente }));
const v = await pagina();
contrato = { contrato: null, impide: null, planes: [{ id: 'p20', nombre: 'PLAN FULL 20 M' }, { id: 'p50', nombre: 'PLAN PREMIUM 50 M' }],
  datos: { nombre: 'Suárez Carla', documento: '', telefono: '3476 400111', calle: 'Belgrano', numero: '1250', ciudad: 'Carcarañá', plan: 'p50' } };
await v.goto(`${BASE}/app/#ordenes/o3`);
await v.click('a[href="#cargar/o3"]');
await v.waitForSelector('#form-contrato');
comprobar(await v.inputValue('#c-nombre') === 'Suárez Carla' && await v.inputValue('#c-plan') === 'p50' && await entra(v), 'el contrato de un interesado, con lo que ya se sabe');
await v.click('#cargar-contrato');
comprobar(!escritos.some(([r]) => r === '/api/tecnicos/contrato') && /DNI/.test(await v.textContent('#aviso-nuevo')), 'sin el documento no se manda');
await v.fill('#c-documento', '30111222');
await v.click('#actualizar');
await v.waitForTimeout(400);
comprobar(await v.inputValue('#c-documento') === '30111222', 'actualizar no borra lo escrito');
await v.screenshot({ path: `${CAPTURAS}app-contrato.png`, fullPage: true });
respuestas = [[502, { error: 'Wispro respondió 500. Se puede repetir: sigue desde donde quedó.' }],
  [200, { parecidos: [{ id: 'c1', nombre: 'Suárez, Carla Beatriz', por: 'teléfono', contratos: [120] }] }], [201, { contrato: 968, avisos: ['Wispro no lo vinculó con el interesado.'] }]];
await v.click('#cargar-contrato');
await v.waitForFunction(() => /Se puede repetir/.test(document.querySelector('#aviso-nuevo').textContent));
comprobar(await v.inputValue('#c-documento') === '30111222', 'si falla, no hay que escribir todo de nuevo');
await v.click('#cargar-contrato');
await v.waitForSelector('#es-otra');
comprobar(/Mismo teléfono, contrato #120/.test(await v.textContent('#nuevo')), 'avisa si ya hay alguien parecido');
await v.screenshot({ path: `${CAPTURAS}app-contrato-parecido.png`, fullPage: true });
await v.click('#es-otra');
await v.waitForSelector('#nuevo a[href="#altas/968"]');
comprobar(escritos.at(-1)[1].cliente === 'nuevo' && escritos.at(-1)[1].documento === '30111222' && escritos.at(-1)[1].orden === 'o3', 'lo carga como cliente nuevo');
comprobar(/no lo vinculó/.test(await v.textContent('#nuevo')) && !/null|undefined|false|NaN/.test(await v.textContent('#nuevo')), 'y de ahí a la ONT, con lo que haya que revisar');
await v.screenshot({ path: `${CAPTURAS}app-contrato-listo.png`, fullPage: true });
contrato = { ...contrato, impide: 'El interesado no tiene la ubicación cargada en Wispro.' };
await v.reload();
await v.waitForFunction(() => /no tiene la ubicación/.test(document.querySelector('#nuevo').textContent));
comprobar(await v.locator('#form-contrato').count() === 0, 'si no se puede cargar desde la app, dice por qué');
await v.goto(`${BASE}/app/#ordenes/o9`);
await v.waitForSelector('a[href="#altas/957"]');
comprobar(/Dar el alta/.test(await v.textContent('a[href="#altas/957"]')), 'de la orden se llega al alta');
await v.goto(`${BASE}/app/#ordenes`);
await v.waitForSelector('a[href="#altas"]');
comprobar(/Altas pendientes \(1\)/.test(await v.textContent('main')), 'las altas pendientes, arriba de las órdenes');
await v.screenshot({ path: `${CAPTURAS}app-altas-inicio.png` });
await v.locator('a[href="#altas"]').click();
await v.waitForFunction(() => document.querySelector('h1').textContent === 'Altas');
comprobar(/Falta autorizar la ONT/.test(await v.textContent('main')) && await v.locator('article').count() === 2, 'cada alta dice qué le falta');
comprobar(await v.locator('a[href="#cargar/nueva"]').count() === 1, 'desde las altas también se da una nueva');
await v.screenshot({ path: `${CAPTURAS}app-altas.png` });
comprobar(/Contratos viejos sin ONT \(1\)/.test(await v.textContent('main')), 'los contratos viejos van aparte');
await v.locator('a[href="#altas/957"]').click();
await v.waitForSelector('#alta ol');
comprobar(await v.locator('#alta li[data-estado=hecho]').count() === 1, 'los datos del contrato ya están');
await v.click('text=Buscar la ONT');
await v.waitForSelector('text=HWTC11112222');
comprobar(await v.locator('#seguir').count() === 0, 'sin elegir la ONT no se puede empezar');
await v.click('label:has-text("HWTC11112222")');
await v.evaluate(() => document.dispatchEvent(new Event('visibilitychange'))); // la relectura no borra lo elegido
await v.waitForTimeout(400);
comprobar(await v.locator('#alta input[type=radio]:checked').count() === 1 && await entra(v), 'la ONT elegida queda elegida');
await v.screenshot({ path: `${CAPTURAS}app-alta-ont.png`, fullPage: true });
await v.click('#seguir');
await v.waitForSelector('#alta li[data-estado=haciendo]');
const pedida = escritos.at(-1);
comprobar(pedida[0] === '/api/tecnicos/alta' && pedida[1].contrato === 957 && pedida[1].serie === 'HWTC11112222' && pedida[1].interfaz === '0/15/0' && !('mac' in pedida[1]), 'manda la ONT elegida');
comprobar(await v.locator('#seguir').count() === 0 && await v.locator('#su-orden a').count() === 0, 'mientras trabaja no se puede tocar otra vez ni cerrar la orden');
await v.fill('#wifi-nombre', 'Casa');
await v.fill('#wifi-clave', 'Clave12');
comprobar(!/WisproBOX/.test(await v.textContent('#wifi')), 'el WiFi ya se puede ir cargando durante el alta');
Object.assign(alta, { paso: 'mac', haciendo: 'mac', ont: { serie: 'HWTC11112222', interfaz: '0/15/0', numero: '7' } });
await v.waitForFunction(() => document.querySelectorAll('#alta li[data-estado=hecho]').length === 2, null, { timeout: 12000 });
comprobar(!/null|undefined|false|NaN/.test(await v.textContent('#alta')), 'el avance se ve solo');
await v.screenshot({ path: `${CAPTURAS}app-alta-espera.png`, fullPage: true });
Object.assign(alta, { haciendo: null, falla: 'Wispro todavía no trajo la MAC de la WAN.' });
await v.waitForSelector('#mac', { timeout: 12000 });
comprobar(/todavía no trajo la MAC/.test(await v.textContent('#alta')), 'dice por qué paró');
Object.assign(alta, { falla: 'La MAC 48:27:C5:D3:6F:E8 ya está en el contrato #120.', mac_en: { mac: '48:27:C5:D3:6F:E8', contrato: 120, nombre: 'López Ana', estado: 'activo', se_puede: true } });
await v.click('#actualizar');
await v.waitForSelector('#sacar-mac');
comprobar(/quedó en el contrato #120, de López Ana/.test(await v.textContent('#alta')) && await entra(v), 'una ONT reutilizada: dice en qué contrato quedó su MAC');
await v.screenshot({ path: `${CAPTURAS}app-alta-reutilizada.png`, fullPage: true });
await v.click('#sacar-mac');
await v.waitForSelector('#alta li[data-estado=haciendo]');
comprobar(JSON.stringify(escritos.at(-1)[1]) === JSON.stringify({ red: 2, contrato: 957, sacar_de: 120 }), 'y se saca de ahí con un toque');
Object.assign(alta, { haciendo: null, falla: 'Ni la OLT ni Wispro muestran todavía la MAC de la WAN.', mac_en: null });
await v.waitForSelector('#mac', { timeout: 12000 });
await v.fill('#mac', '4827-c5d3');
await v.click('#seguir');
comprobar(escritos.at(-1)[1].sacar_de === 120 && /12/.test(await v.textContent('#aviso-alta')), 'una MAC incompleta no se manda');
await v.fill('#mac', '4827-c5d3-6fe8');
await v.screenshot({ path: `${CAPTURAS}app-alta-mac.png`, fullPage: true });
await v.click('#seguir');
await v.waitForSelector('#alta li[data-estado=haciendo]');
comprobar(escritos.at(-1)[1].mac === '4827-c5d3-6fe8', 'la MAC cargada a mano');
Object.assign(alta, { paso: 'listo', haciendo: null, falla: null, mac: '48:27:C5:D3:6F:E8' });
await v.waitForFunction(() => /navega/.test(document.querySelector('#alta').textContent), null, { timeout: 12000 });
comprobar(await v.locator('#alta li[data-estado=hecho]').count() === 4 && await v.locator('#seguir').count() === 0, 'el alta terminada');
await v.selectOption('#nap', 'nap89');
await v.click('#guardar-nap');
await v.waitForFunction(() => /Caja NAP: NAP-089/.test(document.querySelector('#alta').textContent));
comprobar(escritos.at(-1)[1].nap === 'nap89', 'la caja NAP');
alta.tomo_la_ip = true;
await v.click('#actualizar');
await v.waitForFunction(() => /ya tomó su IP\. Comprobá/.test(document.querySelector('#alta').textContent));
comprobar(true, 'dice si la ONT ya tomó la IP');
await v.screenshot({ path: `${CAPTURAS}app-alta-lista.png`, fullPage: true });
comprobar(!/null|undefined|false|NaN/.test(await v.textContent('body')), 'sin valores sueltos en el alta');

// El WiFi, al terminar el alta.
wifi = { ...wifi, estado: 'no_esta', reglas: 'Clave de 8 a 63 letras y números, con una mayúscula, una minúscula y un número.' };
await v.click('#actualizar');
await v.waitForFunction(() => /asignale el WisproBOX/.test(document.querySelector('#wifi').textContent));
comprobar(await v.inputValue('#wifi-nombre') === 'Casa' && await v.inputValue('#wifi-clave') === 'Clave12', 'lo escrito durante el alta sigue ahí, y dice cómo poner la ONT en el ACS');
await v.screenshot({ path: `${CAPTURAS}app-wifi-falta.png`, fullPage: true });
await v.fill('#wifi-clave', 'Clave1234');
await v.click('#cambiar-wifi');
await v.waitForSelector('#cancelar-wifi');
comprobar(JSON.stringify(escritos.at(-1)[1]) === JSON.stringify({ red: 2, contrato: 957, nombre: 'Casa', clave: 'Clave1234' }) && /podés cerrar la app/.test(await v.textContent('#wifi')) && !/Clave1234/.test(await v.content()), 'el WiFi queda cargado para cuando aparezca');
await v.screenshot({ path: `${CAPTURAS}app-wifi-espera.png`, fullPage: true });
await v.click('text=Corregirlo');
comprobar(await v.inputValue('#wifi-nombre') === 'Casa' && await v.inputValue('#wifi-clave') === '', 'se puede corregir');
await v.click('#wifi >> text=Volver');
await v.click('#cancelar-wifi');
await v.waitForSelector('#wifi-nombre');
comprobar(escritos.at(-1)[1].cancelar === true, 'o sacarlo');
wifi = { ...wifi, estado: 'listo', solo: { nombre: 'Casa', falla: null, confirmado: true, cuando: Math.floor(Date.now() / 1000) }, reglas: 'De 8 a 63 caracteres, con un número y una mayúscula.', ont: { en_linea: true, visto: enHoras(0), tomo_la_ip: true }, redes: [{ banda: '2.4', nombre: 'HUAWEI-1', activa: true, principal: true }, { banda: '2.4', nombre: 'Visitas', activa: false, principal: false },
  { banda: '5', nombre: 'HUAWEI-1-5G', activa: true, principal: true }] };
await v.click('#actualizar');
await v.waitForFunction(() => /se puso solo/.test(document.querySelector('#wifi').textContent));
await v.screenshot({ path: `${CAPTURAS}app-wifi-solo.png`, fullPage: true });
comprobar(/HUAWEI-1-5G/.test(await v.textContent('#wifi')) && !/Visitas/.test(await v.textContent('#wifi')), 'las redes prendidas de la ONT');
await v.fill('#wifi-nombre', 'Casa Ríos');
await v.fill('#wifi-clave', 'corta');
await v.click('#cambiar-wifi');
comprobar(escritos.at(-1)[1].cancelar === true && /de 8 a 63/.test(await v.textContent('#aviso-wifi')), 'una clave corta no se manda');
await v.fill('#wifi-clave', 'Clave1234');
await v.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
await v.waitForTimeout(400);
comprobar(await v.inputValue('#wifi-clave') === 'Clave1234', 'la relectura no borra lo que se escribe');
comprobar(await v.isChecked('#wifi-aparte') && /ya tomó su IP/.test(await v.textContent('#wifi')), 'la de 5 GHz sigue con su nombre aparte y se ve si tomó la IP');
comprobar(await entra(v), 'el WiFi entra en 390 px');
await v.screenshot({ path: `${CAPTURAS}app-wifi.png`, fullPage: true });
await v.click('#cambiar-wifi');
await v.waitForFunction(() => /Cambiando el WiFi/.test(document.querySelector('#wifi').textContent));
comprobar(JSON.stringify(escritos.at(-1)[1]) === JSON.stringify({ red: 2, contrato: 957, nombre: 'Casa Ríos', clave: 'Clave1234', nombre5: 'Casa Ríos-5G' }), 'manda el nombre y la clave');
wifi = { ...wifi, haciendo: false, confirmado: true, redes: wifi.redes.map((r) => ({ ...r, nombre: 'Casa Ríos' })) };
await v.waitForFunction(() => /ya tiene el WiFi nuevo/.test(document.querySelector('#wifi').textContent), null, { timeout: 12000 });
comprobar(!/Clave1234/.test(await v.content()) && !(await v.evaluate(() => JSON.stringify({ ...localStorage }))).includes('Clave1234'), 'la clave no queda en la pantalla ni en el teléfono');
await v.screenshot({ path: `${CAPTURAS}app-wifi-listo.png`, fullPage: true });
// De ahí a cerrar la orden, y de la orden otra vez al alta aunque ya no esté pendiente.
altas = { ...altas, altas: altas.altas.filter((a) => a.contrato !== 957) };
Object.assign(alta.cliente, { sn: 'HWTC11112222', ip: '10.46.0.9' });
await v.click('#actualizar');
await v.click('#su-orden a[href="#ordenes/o9"]');
await v.waitForFunction(() => /Ver el alta y el WiFi/.test(document.querySelector('a[href="#altas/957"]')?.textContent ?? ''));
comprobar(await v.isVisible('#trabajo') && !(await v.isVisible('#su-orden')), 'terminada el alta se pasa a cerrar la orden, y se puede volver');
await v.screenshot({ path: `${CAPTURAS}app-alta-orden.png`, fullPage: true });
// Un toque cierra la orden del alta hecha.
await v.goto(`${BASE}/app/#ordenes`);
await v.waitForFunction(() => /Alta hecha: falta cerrar la orden/.test(document.querySelector('main').textContent));
comprobar(await v.locator('text=Alta hecha: falta cerrar').count() === 1, 'la lista dice qué altas ya están hechas');
await v.screenshot({ path: `${CAPTURAS}app-alta-hecha-lista.png` });
await v.click('a[href="#ordenes/o9"]');
await v.waitForSelector('.cierre-alta button');
await v.screenshot({ path: `${CAPTURAS}app-alta-cerrar.png`, fullPage: true });
await v.click('.cierre-alta button');
await v.waitForFunction(() => /Orden 9 cerrada/.test(document.querySelector('main').textContent));
const alTerminar = escritos.at(-1);
comprobar(alTerminar[0] === '/api/tecnicos/terminar' && alTerminar[1].orden === 'o9' && alTerminar[1].resultado === 'success' && /Alta hecha\. Contrato #957/.test(alTerminar[1].texto) && !/null|undefined/.test(alTerminar[1].texto), 'cierra la orden con lo que se hizo');
comprobar(await v.locator('a[href="#ordenes/o9"]').count() === 0, 'y sale de las pendientes');
await v.goto(`${BASE}/app/#clientes/391`);
await v.waitForSelector('#wifi-nombre');
comprobar(await v.locator('#wifi .aviso').count() === 0, 'también desde la ficha del cliente, sin avisos de antes');
wifi = { ...wifi, ont: { en_linea: false, visto: enHoras(-50), tomo_la_ip: false } };
await v.click('#actualizar');
await v.waitForFunction(() => /no se comunica con el ACS desde/.test(document.querySelector('#wifi').textContent));
comprobar(true, 'avisa si la ONT no se comunica');
wifi = { ...wifi, estado: 'sin_acs', redes: [] };
await v.goto(`${BASE}/app/#clientes/392`);
await v.waitForFunction(() => /Pereyra/.test(document.querySelector('main').textContent) && !document.querySelector('#wifi').textContent);
comprobar(true, 'sin ACS no aparece');

// Un alta desde cero: cliente, facturación, ubicación y contrato, sin orden ni interesado.
const z = await pagina();
await z.context().grantPermissions(['geolocation']);
await z.context().setGeolocation({ latitude: -32.8571, longitude: -61.154, accuracy: 9 });
const buscadas = [];
await z.context().route('https://nominatim.openstreetmap.org/**', (r) => { buscadas.push(new URL(r.request().url()).searchParams.get('q'));
  return r.fulfill({ status: 200, contentType: 'application/json', headers: { 'Access-Control-Allow-Origin': '*' }, body: JSON.stringify([{ lat: '-32.85', lon: '-61.15', display_name: 'Belgrano, Carcarañá' }]) }); });
contrato = { contrato: null, impide: null, planes: [{ id: 'p20', nombre: 'PLAN FULL 20 M' }, { id: 'p50', nombre: 'PLAN PREMIUM 50 M' }],
  opciones: { persona: ['other', 'physical'], iva: ['fantasy'] },
  datos: { nombre: '', documento: '', telefono: '', correo: '', calle: '', numero: '', ciudad: 'Carcarañá', plan: null, persona: 'other', iva: 'fantasy' } };
await z.goto(`${BASE}/app/#ordenes`);
await z.waitForSelector('a[href="#cargar/nueva"]');
await z.screenshot({ path: `${CAPTURAS}app-ordenes-nueva-alta.png` });
await z.click('a[href="#cargar/nueva"]');
await z.waitForSelector('#form-contrato');
comprobar(await z.textContent('#titulo') === 'Nueva alta' && await z.inputValue('#c-persona') === 'other' && await z.locator('#c-iva').count() === 0 && await entra(z), 'un alta desde cero: lo que es igual en todos no se pregunta');
comprobar(/Persona física/.test(await z.textContent('#c-persona')), 'las opciones en castellano');
const antesNueva = escritos.length;
for (const [k, valor] of [['nombre', 'Nieto Rosa'], ['documento', '28333444'], ['telefono', '3476 400222'], ['calle', 'Belgrano'], ['numero', '77']]) await z.fill(`#c-${k}`, valor);
await z.selectOption('#c-plan', 'p20');
await z.click('#cargar-contrato');
comprobar(escritos.length === antesNueva && /ubicación/.test(await z.textContent('#aviso-nuevo')), 'sin la ubicación no se manda');
await z.click('#c-buscar');
await z.waitForFunction(() => /Encontré: Belgrano/.test(document.querySelector('#c-lugar').textContent));
comprobar(buscadas.length === 1 && buscadas[0] === 'Belgrano 77, Carcarañá', 'al buscador va solo la dirección');
await z.click('#c-aca');
await z.waitForFunction(() => /error de 9 m/.test(document.querySelector('#c-lugar').textContent));
comprobar(await z.getAttribute('#nuevo a[target=_blank]', 'href') === 'https://www.google.com/maps/search/?api=1&query=-32.8571,-61.154' && await z.inputValue('#c-nombre') === 'Nieto Rosa', 'la ubicación del teléfono, sin perder lo escrito');
await z.click('nav [data-ir=clientes]');
await z.goBack();
await z.waitForSelector('#form-contrato');
comprobar(await z.inputValue('#c-documento') === '28333444' && /9 m/.test(await z.textContent('#c-lugar')), 'mirar otra cosa no borra el alta a medio escribir');
await z.screenshot({ path: `${CAPTURAS}app-nueva-alta.png`, fullPage: true });
respuestas = [[201, { contrato: 970, avisos: [] }]];
await z.click('#cargar-contrato');
await z.waitForSelector('#nuevo a[href="#altas/970"]');
const alCrear = escritos.at(-1)[1];
comprobar(alCrear.nueva === true && !('orden' in alCrear) && alCrear.latitud === -32.8571 && alCrear.iva === 'fantasy' && alCrear.plan === 'p20', 'lo que se manda');
comprobar(await z.locator('#version').isHidden(), 'sin versión nueva no avisa');
await z.click('nav [data-ir=ordenes]');
await z.click('a[href="#cargar/nueva"]');
await z.waitForSelector('#form-contrato');
comprobar(await z.inputValue('#c-nombre') === '' && /sin marcar/.test(await z.textContent('#c-lugar')), 'la siguiente empieza vacía');

await browser.close();
servidor.close();
terminar(errores.filter((e) => /app\//.test(e) || !/maplibre|webgl/i.test(e)));
