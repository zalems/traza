// Pruebas de la lógica de la pestaña «Caídas» del tablero de la OLT (web/js/caidas.js). Sin navegador:
//   node pruebas/caidas.test.mjs      (Node 20.19 o más nuevo)
import assert from 'node:assert/strict';
import * as K from '../web/js/caidas.js';

// Duraciones, como las lee un técnico.
assert.equal(K.duracion(null), '');
assert.equal(K.duracion(0), '0 s');
assert.equal(K.duracion(45), '45 s');
assert.equal(K.duracion(60), '1 min');
assert.equal(K.duracion(12 * 60 + 29), '12 min');
assert.equal(K.duracion(3600 + 5 * 60), '1 h 05 min');
assert.equal(K.duracion(3 * 3600), '3 h');
assert.equal(K.duracion(2 * 86400 + 3 * 3600 + 59), '2 d 3 h');

const ahora = Date.parse('2026-12-20T15:00:00Z');
const c = (sn, motivo, minutos, extra = {}) => ({
  sn, motivo, inicio: new Date(ahora - minutos * 60000).toISOString(), interfaz: '0/1/0', ont_id: 1,
  nombre: `Cliente ${sn}`, contrato: null, direccion: null, nap: null, larga: false, ...extra,
});
const lista = [
  c('A', 'energia', 5), c('B', 'fibra', 30, { interfaz: '0/1/2', ont_id: 4 }), c('C', 'otra', 2, { interfaz: '0/1/10' }),
  c('D', 'fibra', 6000, { larga: true, interfaz: '0/1/0', ont_id: 9 }),
  c('E', 'energia', 15, { nombre: 'José Pérez', direccion: 'Belgrano 523', interfaz: '0/1/2', ont_id: 1 }),
];

// Filtros: sin las largas por defecto; por motivo; por texto (nombre, dirección, serie, puerto) sin tildes.
const sns = (l) => l.map((x) => x.sn);
assert.deepEqual(sns(K.filtrar(lista, {})), ['A', 'B', 'C', 'E']);
assert.deepEqual(sns(K.filtrar(lista, { largas: true })), ['A', 'B', 'C', 'D', 'E']);
assert.deepEqual(sns(K.filtrar(lista, { motivo: 'energia' })), ['A', 'E']);
assert.deepEqual(sns(K.filtrar(lista, { motivo: 'fibra', largas: true })), ['B', 'D']);
assert.deepEqual(sns(K.filtrar(lista, { texto: 'jose' })), ['E']);
assert.deepEqual(sns(K.filtrar(lista, { texto: 'belgrano 523' })), ['E']);
assert.deepEqual(sns(K.filtrar(lista, { texto: '0/1/2' })), ['B', 'E']);
assert.deepEqual(sns(K.filtrar(lista, { pon: '0/1/10' })), ['C']);

// Cuentas por motivo de lo que se ve (sin las largas), y cuántas largas hay.
assert.deepEqual(K.cuentas(lista), { todas: 4, energia: 2, fibra: 1, corte: 0, otra: 1, largas: 1 });

// Orden: lo último que cayó primero; por puerto (0/1/2 antes que 0/1/10, y por ONT); por duración (lo más largo primero).
assert.deepEqual(sns(K.ordenar(K.filtrar(lista, {}), 'reciente')), ['C', 'A', 'E', 'B']);
assert.deepEqual(sns(K.ordenar(K.filtrar(lista, {}), 'puerto')), ['A', 'E', 'B', 'C']);
assert.deepEqual(sns(K.ordenar(K.filtrar(lista, {}), 'duracion')), ['B', 'E', 'A', 'C']);
// No cambia la lista original.
assert.deepEqual(sns(lista), ['A', 'B', 'C', 'D', 'E']);

// Lo nuevo desde el refresco anterior (para resaltarlo).
assert.deepEqual([...K.nuevas(lista, new Set(['A', 'B']))].sort(), ['C', 'D', 'E']);
assert.deepEqual([...K.nuevas(lista, null)], []); // la primera vez no se resalta nada

// Texto para copiar al grupo de técnicos: una línea por caída.
assert.equal(K.lineaCopia(c('E', 'energia', 15, { nombre: 'José Pérez', direccion: 'Belgrano 523', contrato: 523, nap: 'HP1C3' }), ahora),
  'Sin energía · José Pérez #523 · Belgrano 523 · 0/1/0:1 · HP1C3 · hace 15 min');

// LOS se escribe así; de una sin causa o cortada va lo que dijo la OLT.
assert.equal(K.lineaCopia(c('B', 'fibra', 30, { nombre: 'Ana' }), ahora), 'LOS · Ana · 0/1/0:1 · hace 30 min');
assert.equal(K.lineaCopia(c('C', 'otra', 2, { nombre: 'Luis', causa: 'reset ONT' }), ahora),
  'Sin causa: la reiniciaron desde la OLT · Luis · 0/1/0:1 · hace 2 min');

console.log('caidas: bien');
