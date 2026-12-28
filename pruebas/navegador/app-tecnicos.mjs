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
  reclamos: [{ id: 'r7', numero: 7, titulo: 'Sin <b>internet</b>', descripcion: '<img src=x onerror="window.roto=1">', estado: 'assigned',
    creado: enHoras(-20), tecnico_id: 'n', tecnico: 'Nino', cliente: luis }] };
const CAIDAS = { errores: [], cuentas: { ahora: 1 }, ahora: [{ sn: 'S1', motivo: 'fibra', inicio: enHoras(-2), nombre: 'Pereyra Luis',
  contrato: 392, direccion: 'Belgrano 523', nap: 'NAP-044', interfaz: '0/13/2', ont_id: 4, larga: false, cortes_24h: 3 }] };

const browser = await chromium.launch();
const errores = [];
let sesion = true;
let falla = false;
const metodos = new Set();
async function pagina(ancho = 390, claro = false) {
  const ctx = await browser.newContext({ viewport: { width: ancho, height: 844 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2, locale: 'es-AR' });
  if (claro) await ctx.addInitScript(() => localStorage.setItem('ftth.tema', 'claro'));
  await ctx.route((u) => /^\/(api|auth)\//.test(u.pathname), (route) => {
    const u = new URL(route.request().url());
    metodos.add(route.request().method());
    const json = (status, body) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) });
    if (!sesion) return json(401, { error: 'sin sesión' });
    if (u.pathname === '/auth/session') return json(200, { usuario: 'franco' });
    if (u.pathname === '/api/redes') return json(200, { redes: [{ id: 2, nombre: 'CARCARAÑA' }] });
    if (falla) return json(502, { error: 'No se pudo leer el otro sistema.' });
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
comprobar((await page.textContent('article h3')) === 'Sin <b>internet</b>' && !(await page.evaluate(() => window.roto)), 'el texto de Wispro no entra como HTML');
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
await page.waitForURL(`${BASE}/app/`);
comprobar(true, 'sin sesión va a la entrada y con sesión vuelve a la app');
await page.goto(`${BASE}/login.html?volver=https://otro.ejemplo/`);
await page.waitForURL(`${BASE}/`);
comprobar(true, 'no vuelve a una dirección de afuera');
comprobar([...metodos].join() === 'GET', 'la app solo consulta');
await browser.close();
servidor.close();
terminar(errores.filter((e) => /app\//.test(e) || !/maplibre|webgl/i.test(e)));
