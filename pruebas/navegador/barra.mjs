// La barra de arriba y el aspecto de la página: la red, el buscador, la señal y la OLT, las capas,
// «Editar red» (las herramientas se muestran o se guardan), la sesión con el aspecto oscuro o claro,
// y que todo entre en la pantalla y se pueda tocar, también en un teléfono angosto.
//   node barra.mjs [movil]
import { abrir, BASE, chromium, comprobar, terminar } from './lib.mjs';

const movil = process.argv.includes('movil');
const opciones = movil ? { ancho: 390, alto: 844, movil: true, senal: true } : { senal: true };
const { browser, ctx, page, errores } = await abrir(opciones);
const todos = [errores];
const texto = (sel) => page.textContent(sel).then((t) => (t ?? '').replace(/\s+/g, ' ').trim());
const caja = (sel) => page.evaluate((s) => {
  const el = document.querySelector(s);
  if (!el) return null;
  const r = el.getBoundingClientRect();
  return { x: r.left, y: r.top, w: r.width, h: r.height, der: r.right, abajo: r.bottom, oculto: el.hidden || getComputedStyle(el).display === 'none' };
}, sel);
const elegir = (nombre) => page.evaluate((n) => {
  const { red, ficha } = window.ftth.herramientas;
  const e = [...red.state.elementos.values()].find((x) => x.properties.nombre === n);
  window.ftth.map.jumpTo({ center: e.geometry.coordinates, zoom: 17 });
  red.seleccionar('elemento', e.id);
  ficha.verElemento(e);
  return e.id;
}, nombre);
const soltar = () => page.evaluate(() => { window.ftth.herramientas.ficha.cerrar(); window.ftth.herramientas.red.seleccionar(null); });
const esperarRed = (p = page) => p.waitForFunction(() => window.ftth?.herramientas?.red?.state?.cargada === true, null, { timeout: 30000 });
// Lo que hay en el centro de un elemento es ese elemento (nada lo tapa).
const alFrente = (sel) => page.evaluate((s) => {
  const el = document.querySelector(s);
  const r = el.getBoundingClientRect();
  const arriba = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  return el === arriba || el.contains(arriba);
}, sel);

await page.waitForSelector('#barra .senal-boton');

// --- La barra: una fila arriba, con todo adentro de la pantalla
const barra = await caja('#barra');
const ancho = await page.evaluate(() => window.innerWidth);
comprobar(barra.y >= 0 && barra.y < 20 && barra.x >= 0 && barra.der <= ancho && barra.h <= (movil ? 50 : 44),
  `la barra va arriba, en una fila de ${Math.round(barra.h)} px, adentro de la pantalla`);
comprobar(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth && document.body.scrollHeight <= window.innerHeight),
  'la página no se desplaza ni a lo ancho ni a lo alto');
const letra = await page.evaluate(() => getComputedStyle(document.documentElement).fontSize);
comprobar(letra === (movil ? '13.5px' : '12.5px'), `la letra base es chica (${letra})`);
const botones = await page.evaluate(() => [...document.querySelectorAll('#barra .bt, #barra #search-go, #herramientas .tool')]
  .filter((b) => !b.hidden && b.offsetParent !== null)
  .map((b) => { const r = b.getBoundingClientRect(); return { n: b.id || b.textContent.trim() || b.className, w: Math.round(r.width), h: Math.round(r.height), der: r.right, x: r.left }; }));
comprobar(botones.length >= 14 && botones.every((b) => b.x >= 0 && b.der <= ancho), `los ${botones.length} botones de las dos barras entran en la pantalla`);
if (movil) {
  const chicos = botones.filter((b) => b.h < 36 || b.w < 34);
  comprobar(chicos.length === 0, `en el teléfono, cada botón se puede tocar con el dedo (36 px o más)${chicos.length ? `: ${JSON.stringify(chicos)}` : ''}`);
} else {
  const altos = botones.filter((b) => b.h > 32);
  comprobar(altos.length === 0, `con mouse, los botones son bajos (30 px o menos)${altos.length ? `: ${JSON.stringify(altos)}` : ''}`);
  comprobar(/Señal/.test(await texto('#barra .senal-boton:not(.olt-boton)')) && /OLT/.test(await texto('#barra .olt-boton'))
    && /Capas/.test(await texto('#more-toggle')) && /Editar red/.test(await texto('#editar-toggle')), 'en pantalla ancha cada botón dice su nombre');
}
comprobar(/Formosa prueba/.test(await texto('#red-chip')) && (await caja('#red-chip')).w > 60, 'el botón de la red dice en cuál se está');
comprobar((await texto('#cuenta-nombre')) === 'prueba' || movil, 'y el de la sesión, quién entró');
comprobar(await page.evaluate(() => getComputedStyle(document.querySelector('#barra')).borderTopWidth === '1px'), 'los paneles llevan borde de un pixel');

// --- El punto medio que separa datos («6 clientes · 5 en línea») ocupa su lugar: la letra de la
// interfaz lo trae como un signo sin ancho y quedaba pegado a lo que sigue.
await page.waitForFunction(() => [...document.fonts].some((f) => /U\+B7/i.test(f.unicodeRange) && f.status === 'loaded'), null, { timeout: 8000 }).catch(() => {});
const punto = await page.evaluate(() => {
  const s = document.createElement('span');
  s.style.cssText = 'position:fixed;left:0;top:0;white-space:pre;visibility:hidden';
  document.body.append(s);
  const medir = (t) => { s.textContent = t; return s.getBoundingClientRect().width; };
  const r = { punto: medir('·'), espacio: medir(' '), entre: medir('a · b') - medir('a') - medir('b'),
    cargada: [...document.fonts].some((f) => /U\+B7/i.test(f.unicodeRange) && f.status === 'loaded') };
  s.remove();
  return r;
});
comprobar(punto.cargada && punto.punto > 2 && punto.punto < 2 * punto.espacio && Math.abs(punto.entre - punto.punto - 2 * punto.espacio) < 0.6,
  `el punto medio que separa datos tiene su ancho (${punto.punto.toFixed(1)} px, entre dos espacios de ${punto.espacio.toFixed(1)})`);

// --- Las fuentes del mapa y la escala, abajo
const pie = () => page.evaluate(() => {
  const a = document.querySelector('.maplibregl-ctrl-attrib');
  const e = document.querySelector('.maplibregl-ctrl-scale');
  const ra = a.getBoundingClientRect();
  const re = e.getBoundingClientRect();
  return { texto: a.textContent, abierta: a.classList.contains('maplibregl-compact-show'), escala: getComputedStyle(e).visibility,
    separadas: re.right <= ra.left || re.bottom <= ra.top, adentro: ra.left >= 0 && ra.right <= window.innerWidth && re.left >= 0 };
});
const fuentes = await pie();
comprobar(/MapLibre/.test(fuentes.texto) && /Geográfico|OpenStreetMap|Esri/.test(fuentes.texto) && fuentes.abierta && fuentes.adentro,
  'al abrir, las fuentes del mapa están a la vista, con la mención de MapLibre');
if (movil) {
  comprobar(fuentes.escala === 'hidden', 'en el teléfono ocupan el renglón de abajo, y mientras tanto la escala les deja el lugar');
  await page.click('.maplibregl-ctrl-attrib-button');
  const plegadas = await pie();
  comprobar(!plegadas.abierta && plegadas.escala === 'visible' && plegadas.separadas, 'al plegarlas vuelve la escala, sin pisarse con su botón');
} else {
  comprobar(fuentes.escala === 'visible' && fuentes.separadas, 'en pantalla ancha entran las dos: la escala a la izquierda y las fuentes a la derecha');
}

// --- «Mouse encima» solo donde hay mouse: en una pantalla táctil lo tocado quedaba con ese fondo
// (un botón recién apagado parecía prendido); ahí se marca mientras se lo aprieta.
const SOBRE = 'rgb(27, 39, 56)'; // --paper-dim, el fondo de «mouse encima» y de «apretado»
const fondoDe = (sel) => page.evaluate((s) => getComputedStyle(document.querySelector(s)).backgroundColor, sel);
const SENAL = '#barra .senal-boton:not(.olt-boton)';
if (movil) {
  comprobar(await page.evaluate(() => matchMedia('(hover: none)').matches), 'el teléfono es una pantalla sin «mouse encima»');
  await page.click(SENAL);
  await page.waitForFunction((s) => document.querySelector(s).getAttribute('aria-pressed') === 'false', SENAL);
  comprobar((await fondoDe(SENAL)) === 'rgba(0, 0, 0, 0)', 'un botón recién apagado con el dedo no queda marcado');
  await page.click(SENAL); // la señal queda prendida, como estaba
  await page.waitForFunction((s) => document.querySelector(s).getAttribute('aria-pressed') === 'true', SENAL);
  // «Nodo» apretado y sin soltarlo encima (así no se elige). Se aprieta con el puntero: acá no vale
  // «mouse encima», así que el fondo sale de la regla de lo apretado.
  const nodo = await page.evaluate(() => {
    const r = [...document.querySelectorAll('#herramientas .tool')].find((b) => /Nodo/.test(b.textContent)).getBoundingClientRect();
    return { x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2) };
  });
  const fondoNodo = () => page.evaluate(() => getComputedStyle([...document.querySelectorAll('#herramientas .tool')].find((b) => /Nodo/.test(b.textContent))).backgroundColor);
  await page.mouse.move(nodo.x, nodo.y);
  const encima = await fondoNodo();
  await page.mouse.down();
  const apretado = await fondoNodo();
  await page.mouse.move(nodo.x, 420);
  await page.mouse.up();
  comprobar(encima === 'rgba(0, 0, 0, 0)' && apretado === SOBRE && (await fondoNodo()) === 'rgba(0, 0, 0, 0)' && await page.evaluate(() => window.ftth.herramientas.modo() === 'ver'),
    'y mientras se lo aprieta, se marca');
} else {
  comprobar(await page.evaluate(() => matchMedia('(hover: hover)').matches), 'con mouse hay «mouse encima»');
  await page.hover('#barra .olt-boton');
  comprobar((await fondoDe('#barra .olt-boton')) === SOBRE, 'y el botón sobre el que está el mouse se marca');
  const medio = await caja('#barra .olt-boton');
  await page.mouse.move(medio.x + medio.w / 2, medio.y + medio.h / 2);
  await page.mouse.move(Math.round(ancho / 2), 400);
  comprobar((await fondoDe('#barra .olt-boton')) === 'rgba(0, 0, 0, 0)', 'al salir, deja de estarlo');
}

// --- Las herramientas: con «Editar red» se muestran o se guardan, y se recuerda
comprobar((await page.getAttribute('#editar-toggle', 'aria-pressed')) === 'true' && !(await caja('#herramientas')).oculto
  && await page.evaluate(() => document.body.classList.contains('editando')), 'al entrar, las herramientas de carga están a la vista');
const herr = await caja('#herramientas');
comprobar(herr.y >= barra.abajo && herr.der <= ancho && await page.evaluate(() => { const t = document.querySelector('#herramientas'); return t.scrollWidth <= t.clientWidth + 1; }),
  'van en una fila debajo de la barra, enteras');
comprobar((await page.locator('#herramientas .tool').count()) === 9, 'son nueve: ver, los siete elementos y el cable');
await page.locator('#herramientas .tool').filter({ hasText: 'Cable' }).click();
comprobar(await page.evaluate(() => window.ftth.herramientas.modo() === 'cable'), 'se elige «Cable»');
await page.click('#editar-toggle');
comprobar((await caja('#herramientas')).oculto && (await page.getAttribute('#editar-toggle', 'aria-pressed')) === 'false'
  && await page.evaluate(() => !document.body.classList.contains('editando') && window.ftth.herramientas.modo() === 'ver'),
'«Editar red» guarda las herramientas y deja de dibujar');
await page.reload();
await esperarRed();
await page.waitForSelector('#barra .senal-boton');
comprobar((await caja('#herramientas')).oculto && (await page.getAttribute('#editar-toggle', 'aria-pressed')) === 'false', 'al volver a entrar siguen guardadas');
// Con las herramientas guardadas se sigue pudiendo abrir una ficha y moverlo desde ella.
await elegir('HP1C1');
await page.waitForSelector('#ficha .ficha-titulo');
comprobar((await page.locator('#ficha').getByRole('button', { name: 'Editar' }).count()) >= 1, 'con ellas guardadas, la ficha se sigue pudiendo editar');
await soltar();
await page.click('#editar-toggle');
comprobar(!(await caja('#herramientas')).oculto && await page.evaluate(() => document.body.classList.contains('editando')), 'y con otro toque vuelven');

// --- La ficha: debajo de la barra; no tapa los botones del mapa
await elegir('HP1C1');
await page.waitForSelector('#ficha .ficha-titulo');
const ficha = await caja('#ficha');
if (movil) {
  comprobar(ficha.abajo >= (await page.evaluate(() => window.innerHeight)) - 1 && ficha.y > 200, 'en el teléfono la ficha es una hoja que sube desde abajo');
  const zoom = await caja('.maplibregl-ctrl-top-right');
  comprobar(zoom.y >= herr.abajo, 'y los botones del zoom quedan arriba, debajo de las barras');
} else {
  comprobar(ficha.y >= barra.abajo && ficha.der <= ancho && ficha.w <= 340, `la ficha queda debajo de la barra, a la derecha (${Math.round(ficha.w)} px de ancho)`);
  const zoom = await page.evaluate(() => { const r = document.querySelector('.maplibregl-ctrl-zoom-in').getBoundingClientRect(); return { der: r.right, abajo: r.bottom }; });
  comprobar(zoom.der <= ficha.x && zoom.abajo > 600, 'y los botones del zoom, abajo, se corren a su izquierda');
}
comprobar(await alFrente('#ficha .ficha-cerrar'), 'su botón de cerrar queda a mano');
await soltar();

// --- Los avisos no tapan los menús ni la leyenda
await page.evaluate(() => { document.getElementById('notice-text').textContent = 'Aviso de prueba para ver que no tape nada.'; document.getElementById('notice').hidden = false; });
await page.waitForTimeout(200);
const aviso = await caja('#notice');
comprobar(aviso.y >= herr.abajo && aviso.x >= 0 && aviso.der <= ancho, 'un aviso sale debajo de las barras');
await page.waitForSelector('.senal-leyenda:not([hidden])');
if (movil) {
  const leyenda = await caja('.senal-leyenda');
  comprobar(leyenda.y >= aviso.abajo, 'en el teléfono, la leyenda de la señal baja debajo del aviso');
} else {
  const leyenda = await caja('.senal-leyenda');
  comprobar(leyenda.y >= herr.abajo && leyenda.x < 30 && (leyenda.der <= aviso.x || leyenda.y >= aviso.abajo), 'la leyenda de la señal va a la izquierda, debajo de las barras, sin pisarse con el aviso');
}

// --- El menú de capas
await page.click('#more-toggle');
await page.waitForSelector('#more-panel:not([hidden])');
const capas = await caja('#more-panel');
comprobar(capas.x >= 0 && capas.der <= ancho && capas.y >= barra.abajo, 'el menú de capas se abre debajo de su botón, adentro de la pantalla');
comprobar(await alFrente('#base-options'), 'y queda por encima del aviso');
comprobar((await page.locator('#base-options input').count()) === 4, 'trae los cuatro mapas de base');
await page.locator('#base-options .segment').filter({ hasText: 'Satélite' }).click();
comprobar(await page.evaluate(() => window.ftth.state.base === 'imagery'), 'se elige Satélite');
await page.locator('#base-options .segment').filter({ hasText: 'IGN' }).click();
comprobar(await page.evaluate(() => window.ftth.state.base === 'ign'), 'y se vuelve a IGN');
// Un menú por vez.
await page.click('#cuenta-toggle');
comprobar((await caja('#more-panel')).oculto && !(await caja('#cuenta-panel')).oculto, 'al abrir el menú de la sesión, el de capas se cierra');
comprobar(await alFrente('#logout') && (await caja('#cuenta-panel')).der <= ancho && (await caja('#cuenta-panel')).x >= 0, 'el de la sesión también entra en la pantalla, por encima del aviso');
await page.focus('#logout');
await page.keyboard.press('Escape');
comprobar((await caja('#cuenta-panel')).oculto && await page.evaluate(() => document.activeElement?.id === 'cuenta-toggle'), 'Escape lo cierra y deja el foco en su botón');
await page.click('#cuenta-toggle');
await page.mouse.click(Math.round(ancho / 2), 500);
comprobar((await caja('#cuenta-panel')).oculto, 'y tocar el mapa también lo cierra');
await page.evaluate(() => { document.getElementById('notice-close').click(); });

// --- El aspecto: oscuro al abrir, claro si se elige; se recuerda
const fondo = () => page.evaluate(() => getComputedStyle(document.querySelector('#barra')).backgroundColor);
const tinta = () => page.evaluate(() => getComputedStyle(document.body).color);
comprobar(await page.evaluate(() => document.documentElement.dataset.tema === 'oscuro') && (await fondo()) === 'rgb(17, 26, 40)', 'al abrir, la página es oscura');
await page.click('#cuenta-toggle');
await page.locator('#tema-opciones .segment').filter({ hasText: 'Claro' }).click();
comprobar(await page.evaluate(() => document.documentElement.dataset.tema === 'claro') && (await fondo()) === 'rgb(255, 255, 255)' && (await tinta()) === 'rgb(22, 33, 44)',
  'con «Claro», los paneles pasan a blanco con letra oscura');
comprobar(await page.evaluate(() => document.querySelector('meta[name="theme-color"]').content === '#ffffff'), 'y el color del navegador acompaña');
await page.reload();
await esperarRed();
await page.waitForSelector('#barra .senal-boton');
comprobar(await page.evaluate(() => document.documentElement.dataset.tema === 'claro') && (await fondo()) === 'rgb(255, 255, 255)', 'al volver a entrar sigue claro');
comprobar(await page.evaluate(() => document.querySelector('#tema-opciones input[value="claro"]').checked), 'y el menú lo muestra elegido');
await page.screenshot({ path: `${process.env.FTTH_CAPTURAS ?? '/tmp/traza-capturas'}/barra-${movil ? '390' : '1280'}-claro.png` }).catch(() => {});
// La carta de un nodo, en claro: la bandeja clara y la placa de la OLT siempre oscura.
await elegir('Nodo Central');
await page.locator('#ficha').getByRole('button', { name: 'Carta de empalme' }).click();
await page.waitForSelector('#carta .equipo.olt .puerto');
const bandeja = await page.evaluate(() => getComputedStyle(document.querySelector('#carta .carta-bandeja')).backgroundColor);
comprobar(bandeja === 'rgb(221, 227, 223)', `en claro, la bandeja de la carta es clara (${bandeja})`);
await page.keyboard.press('Escape');
await page.waitForSelector('#ficha .ficha-titulo');
await soltar();
await page.click('#cuenta-toggle');
await page.locator('#tema-opciones .segment').filter({ hasText: 'Oscuro' }).click();
comprobar(await page.evaluate(() => document.documentElement.dataset.tema === 'oscuro') && (await fondo()) === 'rgb(17, 26, 40)', 'y con «Oscuro» vuelve');
await page.keyboard.press('Escape');

// --- Usuarios, desde el menú de la sesión (quien administra)
await page.click('#cuenta-toggle');
await page.click('#usuarios');
await page.waitForFunction(() => /cuadrilla/.test(document.querySelector('#ficha')?.textContent ?? ''));
comprobar((await caja('#cuenta-panel')).oculto, '«Usuarios» abre su panel y cierra el menú');
await soltar();

// --- Ver toda la red
await page.evaluate(() => window.ftth.map.jumpTo({ zoom: 19 }));
await page.click(movil ? '#red-chip' : '#ver-toda').catch(() => {});
if (movil) {
  // (en el teléfono ese botón no está: se llama a lo mismo)
  await soltar();
  await page.evaluate(() => window.ftth.herramientas.verTodaLaRed());
}
await page.waitForTimeout(1200);
const adentro = await page.evaluate(() => {
  const { map, herramientas } = window.ftth;
  const b = map.getBounds();
  const todos = [...herramientas.red.state.elementos.values()];
  return { n: todos.length, ok: todos.filter((e) => b.contains(e.geometry.coordinates)).length, zoom: map.getZoom() };
});
comprobar(adentro.ok === adentro.n && adentro.zoom < 19, `«Ver toda la red» encuadra los ${adentro.n} elementos (zoom ${adentro.zoom.toFixed(1)})`);
const tapados = await page.evaluate(() => {
  // ninguno queda debajo de las barras de arriba
  const { map, herramientas } = window.ftth;
  const tope = document.querySelector('#herramientas').getBoundingClientRect().bottom;
  return [...herramientas.red.state.elementos.values()].filter((e) => map.project(e.geometry.coordinates).y < tope).length;
});
comprobar(tapados === 0, 'y ninguno queda debajo de las barras');

// --- El buscador
if (movil) {
  const plegado = await caja('#search-input');
  comprobar(plegado.w < 4, 'en el teléfono el buscador es un botón de la barra');
  await page.click('#search-go');
  await page.waitForFunction(() => document.querySelector('#search').classList.contains('abierto'));
  const abierto = await caja('#search');
  comprobar(abierto.w > ancho - 40 && await page.evaluate(() => document.activeElement?.id === 'search-input'), 'al tocarlo se despliega sobre la barra, listo para escribir');
  await page.keyboard.type('HP1C');
  await page.keyboard.press('Enter');
  await page.waitForSelector('#search-results:not([hidden]) li button');
  const res = await caja('#search-results');
  comprobar(res.x >= 0 && res.der <= ancho && (await page.locator('#search-results li').count()) >= 8, 'los resultados salen debajo, a todo el ancho');
  await page.locator('#search-results li button').first().click();
  await page.waitForSelector('#ficha .ficha-titulo');
  await page.waitForFunction(() => !document.querySelector('#search').classList.contains('abierto'));
  comprobar(/HP1C/.test(await texto('#ficha .ficha-titulo')), 'al elegir uno se abre su ficha y el buscador se pliega');
} else {
  await page.fill('#search-input', 'Nodo Central');
  await page.keyboard.press('Enter');
  await page.waitForSelector('#ficha .ficha-titulo');
  comprobar(/Nodo Central/.test(await texto('#ficha .ficha-titulo')), 'el buscador lleva directo a lo único que se llama así');
  await soltar();
  await page.fill('#search-input', 'HP1C');
  await page.keyboard.press('Enter');
  await page.waitForSelector('#search-results:not([hidden]) li button');
  const res = await caja('#search-results');
  comprobar(res.y >= barra.abajo - 4 && res.w >= 300, 'y con varios, la lista sale debajo del buscador');
  await page.keyboard.press('Escape');
  // La lupa sin nada escrito lleva al campo.
  await page.fill('#search-input', '');
  await page.click('#search-go');
  comprobar(await page.evaluate(() => document.activeElement?.id === 'search-input'), 'la lupa sin nada escrito lleva al campo');
}
await soltar();

// --- Un teléfono angosto: todo sigue entrando
if (movil) {
  await page.setViewportSize({ width: 360, height: 740 });
  await page.waitForTimeout(400);
  const b = await caja('#barra');
  const h = await caja('#herramientas');
  const fuera = await page.evaluate(() => [...document.querySelectorAll('#barra .bt, #barra #search-go, #herramientas .tool')]
    .filter((x) => x.offsetParent !== null && (x.getBoundingClientRect().right > window.innerWidth || x.getBoundingClientRect().left < 0)).length);
  comprobar(b.der <= 360 && h.der <= 360 && fuera === 0, 'en un teléfono de 360 px de ancho las dos barras siguen entrando');
  comprobar((await caja('#red-chip')).w >= 60, 'y el nombre de la red se sigue leyendo');
  await page.setViewportSize({ width: 390, height: 844 });
}

// --- El tablero de la OLT y la carta van por encima de las barras
await page.click('.olt-boton');
await page.waitForSelector('#olt .olt-pestanas');
comprobar(await page.evaluate(() => document.getElementById('barra').inert && document.getElementById('herramientas').inert), 'con el tablero de la OLT abierto, las barras no reciben toques');
comprobar(await alFrente('#olt .olt-actualizar'), 'y el tablero queda por encima');
const actualizar = await caja('#olt .olt-actualizar');
comprobar(actualizar.h <= (movil ? 40 : 30), `sus botones también son bajos (${Math.round(actualizar.h)} px)`);
await page.keyboard.press('Escape');
await browser.close();

// --- La página de entrada lleva el mismo aspecto
for (const tema of ['oscuro', 'claro']) {
  const b = await chromium.launch();
  const c = await b.newContext({ viewport: movil ? { width: 390, height: 844 } : { width: 1280, height: 800 }, isMobile: movil, hasTouch: movil, locale: 'es-AR' });
  await c.addInitScript((t) => { try { if (t === 'claro') localStorage.setItem('ftth.tema', 'claro'); } catch { /* */ } }, tema);
  const p = await c.newPage();
  const err = [];
  p.on('pageerror', (e) => err.push(`pageerror (entrada): ${e.message}`));
  todos.push(err);
  await p.goto(`${BASE}/login.html`);
  await p.waitForSelector('#entrar');
  const datos = await p.evaluate(() => {
    const f = document.querySelector('form').getBoundingClientRect();
    const i = document.querySelector('#usuario').getBoundingClientRect();
    return { tema: document.documentElement.dataset.tema, fondo: getComputedStyle(document.querySelector('form')).backgroundColor, ancho: f.width, campo: i.height,
      adentro: f.left >= 0 && f.right <= window.innerWidth };
  });
  comprobar(datos.tema === tema && datos.fondo === (tema === 'claro' ? 'rgb(255, 255, 255)' : 'rgb(17, 26, 40)') && datos.adentro && datos.ancho <= 320,
    `la entrada, en ${tema}: una tarjeta de ${Math.round(datos.ancho)} px con campos de ${Math.round(datos.campo)} px`);
  await p.screenshot({ path: `${process.env.FTTH_CAPTURAS ?? '/tmp/traza-capturas'}/entrada-${movil ? '390' : '1280'}-${tema}.png` }).catch(() => {});
  await b.close();
}
void ctx;
terminar(todos.flat());
