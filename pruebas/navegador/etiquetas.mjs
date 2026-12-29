// Lo de 0.34.0: en el mapa cada caja dice su nombre (no «16 libres»), pegado al ícono y con la señal
// prendida o apagada; de cerca se suma la potencia, debajo y sin poder tapar el nombre.
//   node etiquetas.mjs [movil] [claro]
import { abrir, comprobar, terminar, CAPTURAS } from './lib.mjs';

const movil = process.argv.includes('movil');
const claro = process.argv.includes('claro');
const sufijo = `${movil ? '390' : '1280'}${claro ? '-claro' : ''}`;
const { browser, page, errores } = await abrir({ ...(movil ? { ancho: 390, alto: 844, movil: true } : {}), claro, senal: true, escala: 2 });
const quieto = () => page.evaluate(() => new Promise((listo) => {
  const { map } = window.ftth;
  const t = setTimeout(listo, 2500); // con la señal prendida el mapa se mueve siempre: puede no haber 'idle'
  map.once('idle', () => { clearTimeout(t); listo(); });
  map.triggerRepaint();
}));
const irA = async (nombre, zoom) => {
  await page.evaluate(([n, z]) => {
    const nap = [...window.ftth.herramientas.red.state.elementos.values()].find((e) => e.properties.nombre === n);
    window.ftth.map.jumpTo({ center: nap.geometry.coordinates, zoom: z });
  }, [nombre, zoom]);
  await quieto();
};
// Lo que de verdad quedó escrito en el mapa (sin lo que se borró por no entrar).
const escrito = () => page.evaluate(() => {
  const { map } = window.ftth;
  const { red } = window.ftth.herramientas;
  const capas = map.getStyle().layers.filter((l) => l.type === 'symbol' && l.layout?.['text-field'] && /^(red|senal)-/.test(l.id) && l.source !== 'red-cables' && l.source !== 'senal').map((l) => l.id);
  const out = { naps: new Set(), otros: new Set(), potencias: new Set() };
  for (const f of map.queryRenderedFeatures({ layers: capas })) {
    if (f.source === 'senal-cajas') out.potencias.add(f.properties.texto);
    else (red.state.elementos.get(f.id)?.properties.tipo === 'nap' ? out.naps : out.otros).add(f.properties.nombre);
  }
  const b = map.getBounds();
  const enVista = [...red.state.elementos.values()].filter((e) => e.properties.tipo === 'nap' && b.contains(e.geometry.coordinates)).map((e) => e.properties.nombre);
  return { naps: [...out.naps].sort(), potencias: [...out.potencias].sort(), otros: out.otros.size, enVista: enVista.sort() };
});
const iguales = (a, b) => a.join() === b.join();

await page.waitForFunction(() => (window.ftth.map.getSource('senal-cajas')?.serialize().data.features ?? []).length >= 10, null, { timeout: 30000 });
const textos = await page.evaluate(() => window.ftth.map.getSource('senal-cajas').serialize().data.features.map((f) => f.properties.texto));
comprobar(!textos.some((t) => /libre|llena/.test(t)), `ninguna caja dice sus bocas en el mapa (${textos.slice(0, 3).join(' | ')})`);

for (const zoom of [15.2, 16.6, 18.6]) {
  await irA('HP1C3', zoom);
  const e = await escrito();
  comprobar(e.enVista.length > 0 && iguales(e.naps, e.enVista), `a zoom ${zoom} todas las NAP a la vista dicen su nombre (${e.naps.length} de ${e.enVista.length})`);
  comprobar(zoom < 17 ? e.potencias.length === 0 : e.potencias.includes('−26,4 dBm'), `a zoom ${zoom} ${zoom < 17 ? 'todavía no va la potencia' : 'se suma la potencia'} (${e.potencias.join(' | ')})`);
  await page.screenshot({ path: `${CAPTURAS}etiquetas-${sufijo}-z${zoom}.png` });
}

// Con la señal apagada el nombre está igual.
await page.evaluate(() => window.ftth.herramientas.senal.alternar?.(false));
if (await page.locator('.senal-boton[aria-pressed="true"]').first().isVisible().catch(() => false)) await page.locator('.senal-boton[aria-pressed="true"]').first().click();
await irA('HP1C3', 16.6);
const sin = await escrito();
comprobar(sin.potencias.length === 0 && iguales(sin.naps, sin.enVista), `con la señal apagada, también (${sin.naps.length} de ${sin.enVista.length})`);

// Ocultar las NAP con los filtros se lleva también sus nombres.
await page.evaluate(() => window.ftth.herramientas.red.ponerOcultos({ elementos: ['nap'] }));
await quieto();
comprobar((await escrito()).naps.length === 0, 'al ocultar las NAP se van sus nombres');
await page.evaluate(() => window.ftth.herramientas.red.ponerOcultos({}));

await browser.close();
terminar(errores);
