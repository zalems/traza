// Pruebas de lo que se cuenta en una zona del mapa (web/js/zona.js). Sin navegador:
//   node pruebas/zona.test.mjs      (Node 20.19 o más nuevo)
import assert from 'node:assert/strict';
import * as Z from '../web/js/zona.js';

const el = (id, tipo, nombre, lon, lat, datos = {}) => ({
  type: 'Feature', id, geometry: { type: 'Point', coordinates: [lon, lat] }, properties: { id, tipo, nombre, datos, carta: {}, version: 1 },
});
const cab = (id, nombre, tipo, fibras, puntos) => ({
  type: 'Feature', id,
  geometry: { type: 'LineString', coordinates: puntos.map((p) => p.geometry?.coordinates ?? p) },
  properties: { id, nombre, tipo, fibras, nodos: puntos.map((p) => p.id ?? null), version: 1 },
});

const cerca = (a, b, tol, que) => assert.ok(Math.abs(a - b) <= tol, `${que}: ${a} y no ${b}`);

// Recorte de una línea por la caja.
const caja = [-58.17, -26.19, -58.16, -26.18];
assert.deepEqual(Z.cajaDe([-58.16, -26.18], [-58.17, -26.19]), caja);
assert.ok(Z.dentro([-58.165, -26.185], caja));
assert.ok(!Z.dentro([-58.175, -26.185], caja));
const linea = [[-58.18, -26.185], [-58.15, -26.185]]; // la cruza de punta a punta
cerca(Z.largoEnCaja(linea, caja), Z.metros([-58.17, -26.185], [-58.16, -26.185]), 0.5, 'cruza');
assert.equal(Z.largoEnCaja([[-58.18, -26.17], [-58.15, -26.17]], caja), 0); // pasa por afuera
cerca(Z.largoEnCaja([[-58.165, -26.185], [-58.155, -26.185]], caja), Z.metros([-58.165, -26.185], [-58.16, -26.185]), 0.5, 'sale por un lado');
cerca(Z.superficie(caja), 1000 * 1110, 0.03 * 1000 * 1110, 'superficie'); // ~1 km por 1,1 km en esa latitud

// Una red chica: dos NAP adentro (una llena, una sin dato de bocas), una afuera; una botella, un poste,
// una reserva y dos clientes; un troncal que entra y sale, una bajada entera adentro.
const nap1 = el(1, 'nap', 'NAP-002', -58.165, -26.185);
const nap2 = el(2, 'nap', 'NAP-001', -58.166, -26.186);
const nap3 = el(3, 'nap', 'NAP-AFUERA', -58.18, -26.185);
const bot = el(4, 'botella', 'BOT', -58.164, -26.184);
const poste = el(5, 'poste', 'P', -58.163, -26.184);
const res = el(6, 'reserva', 'RES', -58.163, -26.183, { metros: 30 });
const cli1 = el(7, 'cliente', 'C1', -58.165, -26.1845);
const cli2 = el(8, 'cliente', 'C2', -58.1655, -26.1845);
const cajaDist = el(9, 'caja', 'CJ-1', -58.161, -26.181);
const T = cab(10, 'T', 'troncal', 48, [[-58.18, -26.185], [-58.15, -26.185]]);
const D = cab(11, 'D', 'bajada', 1, [nap1, cli1]);
const state = {
  rev: 1,
  elementos: new Map([nap1, nap2, nap3, bot, poste, res, cli1, cli2, cajaDist].map((e) => [e.id, e])),
  cables: new Map([T, D].map((c) => [c.id, c])),
  equipos: new Map([
    [20, { id: 20, elemento: 1, tipo: 'splitter', entradas: 1, salidas: 8, datos: {} }],
    [21, { id: 21, elemento: 4, tipo: 'splitter', entradas: 1, salidas: 2, datos: { modo: 'fbt', relacion: '10/90' } }],
    [22, { id: 22, elemento: 3, tipo: 'splitter', entradas: 1, salidas: 8, datos: {} }], // afuera
  ]),
  fusiones: new Map([
    [30, { id: 30, elemento: 1, a: 'c10:a:1', b: 'q20:e:1', tipo: 'fusion' }],
    [31, { id: 31, elemento: 1, a: 'q20:s:1', b: 'c11:b:1', tipo: 'conector' }],
    [32, { id: 32, elemento: 3, a: 'x', b: 'y', tipo: 'fusion' }], // afuera
  ]),
};
const resumenes = {
  1: { capacidad: 8, ocupados: 8, libres: 0, clientes: 8, enLinea: 7, sinSenal: 1, conLectura: 8 },
  2: { capacidad: null, ocupados: 3, libres: null, clientes: 3, enLinea: 0, sinSenal: 0, conLectura: 0 },
};
const wispro = {
  1: { nap: { nombre: 'HP2', ubicacion: [-58.165, -26.185] } }, // en el mismo lugar
  2: { nap: { nombre: 'HP1', ubicacion: null } }, // Wispro no la tiene ubicada
  9: { nap: { nombre: 'HP9', ubicacion: [-58.1615, -26.181] } }, // a unos 50 m
};
const r = Z.resumenZona(state, caja, { cajas: (id) => resumenes[id] ?? null, wispro: (id) => wispro[id] ?? null });
assert.deepEqual(r.elementos, { nodo: 0, poste: 1, caja: 1, nap: 2, botella: 1, cliente: 2, reserva: 1 });
assert.equal(r.reservaMetros, 30);
assert.equal(r.cables.troncal.cables, 1);
cerca(r.cables.troncal.metros, Z.metros([-58.17, -26.185], [-58.16, -26.185]), 0.5, 'troncal adentro');
cerca(r.cables.bajada.metros, Z.metros(nap1.geometry.coordinates, cli1.geometry.coordinates), 0.5, 'bajada');
cerca(r.metros, r.cables.troncal.metros + r.cables.bajada.metros, 0.01, 'total');
cerca(r.fibraMetros, r.cables.troncal.metros * 48 + r.cables.bajada.metros, 0.5, 'fibra');
assert.deepEqual(r.bocas, { capacidad: 8, ocupadas: 8, libres: 0, llenas: 1, deMas: 0, sinDato: 1, cajas: 2 });
// Una NAP con más clientes que bocas: las de más van aparte (ocupadas + libres = las que hay).
resumenes[2] = { capacidad: 4, ocupados: 6, libres: 0, sobrecargada: true, clientes: 6, enLinea: 6, sinSenal: 0, conLectura: 6 };
assert.deepEqual(Z.resumenZona(state, caja, { cajas: (id) => resumenes[id] ?? null }).bocas,
  { capacidad: 12, ocupadas: 12, libres: 0, llenas: 2, deMas: 2, sinDato: 0, cajas: 2 });
resumenes[2] = { capacidad: null, ocupados: 3, libres: null, clientes: 3, enLinea: 0, sinSenal: 0, conLectura: 0 };
assert.deepEqual(r.clientesNap, { clientes: 11, enLinea: 7, sinSenal: 1, conLectura: 8 });
assert.deepEqual(r.splitters, { '1x8': 1, 'FBT 10/90': 1 });
assert.deepEqual(r.uniones, { fusiones: 1, conectores: 1 });
assert.deepEqual(r.cajasLista.map((x) => x.nombre), ['CJ-1', 'NAP-001', 'NAP-002']);
assert.equal(r.conWispro, 3);
assert.deepEqual(r.sinUbicacionWispro.map((x) => x.nombre), ['NAP-001']);
assert.deepEqual(r.lejosDeWispro.map((x) => x.nombre), ['CJ-1']);
cerca(r.lejosDeWispro[0].lejos, 50, 3, 'lejos de Wispro');

// La tabla para Wispro: latitud y longitud con seis decimales.
assert.equal(Z.tablaCoordenadas(r.cajasLista.slice(1, 2)), 'Caja\tNAP en Wispro\tLatitud\tLongitud\nNAP-001\tHP1\t-26.186000\t-58.166000');

// Sin nada adentro.
const vacia = Z.resumenZona(state, [-50, -20, -49, -19]);
assert.equal(vacia.metros, 0);
assert.equal(vacia.cajasLista.length, 0);
assert.deepEqual(vacia.bocas, { capacidad: 0, ocupadas: 0, libres: 0, llenas: 0, deMas: 0, sinDato: 0, cajas: 0 });

console.log('zona: TODO OK');
