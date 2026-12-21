// Pruebas del filtro de clientes del mapa: caídos por motivo, potencia, NAP y PON (web/js/clientes-filtro.js).
//   node pruebas/clientes-filtro.test.mjs      (Node 20.19 o más nuevo)
import assert from 'node:assert/strict';
import * as C from '../web/js/clientes-filtro.js';

// El casillero: potencia, puerto PON o NAP.
assert.equal(C.interpretar(''), null);
assert.equal(C.interpretar('   '), null);
assert.deepEqual(C.interpretar('-27'), { potencia: -27 });
assert.deepEqual(C.interpretar('−27,5'), { potencia: -27.5 });
assert.deepEqual(C.interpretar('27'), { potencia: -27 }); // sin signo: se entiende negativa
assert.deepEqual(C.interpretar('< -26.5'), { potencia: -26.5 });
assert.deepEqual(C.interpretar('-27 dBm'), { potencia: -27 });
assert.deepEqual(C.interpretar('0/13/2'), { pon: '0/13/2' });
// Lo demás es texto libre: una NAP o un cliente (nombre, calle, contrato).
assert.deepEqual(C.interpretar('NAP 12'), { texto: 'NAP 12' });
assert.deepEqual(C.interpretar(' Lezcano  '), { texto: 'Lezcano' });
assert.deepEqual(C.interpretar('394'), { texto: '394' }); // un número grande no es una potencia: un contrato

// Coincidir: sin importar acentos, mayúsculas ni el orden de las palabras; pegado o separado.
assert.equal(C.coincide(['LEZCANO PABLO ANDRÉS'], 'pablo lezcano'), true);
assert.equal(C.coincide(['Lezcano, Pablo'], 'lezcano pab'), true);
assert.equal(C.coincide(['Lezcano Pablo'], 'pablo gomez'), false);
assert.equal(C.coincide(['NAP 12'], 'nap12'), true);
assert.equal(C.coincide(['Nap-Belgrano'], 'nap belgrano'), true);
assert.equal(C.coincide(['HP1C3'], 'hp1c3'), true);
assert.equal(C.coincide(['Pablo Lezcano', 'Belgrano 450'], 'lezcano belgrano'), true); // palabras en campos distintos
assert.equal(C.coincide([null, undefined, ''], 'x'), false);
assert.equal(C.coincide(['algo'], '  '), true);

const clientes = [1, 2, 3, 4, 5, 6, 7];
const estados = new Map([
  [1, { estado: 'offline', motivo: 'fibra', rx: null, nap: 'NAP 12', interfaz: '0/13/2' }],
  [2, { estado: 'offline', motivo: 'energia', rx: -21, nap: 'NAP 12', interfaz: '0/13/2' }],
  [3, { estado: 'offline', motivo: 'otra', rx: null, nap: 'NAP 7', interfaz: '0/13/3' }],
  [4, { estado: 'online', rx: -28.4, nap: 'NAP 12', interfaz: '0/13/2' }],
  [5, { estado: 'online', rx: -19.0, nap: 'NAP 120', interfaz: '0/13/2' }],
  [6, { estado: 'online', rx: -27.0, nap: 'Nap Belgrano', interfaz: '0/14/1' }],
  // 7: sin dato de la OLT (no cruza con ninguna ONT)
]);
const ids = (s) => (s === null ? null : [...s].sort((a, b) => a - b));

// Sin modo ni texto: no filtra.
assert.equal(C.elegir(clientes, estados, {}), null);
// Caídos, y por motivo (un caído sin motivo cuenta como «sin causa»).
assert.deepEqual(ids(C.elegir(clientes, estados, { modo: 'caidos' })), [1, 2, 3]);
assert.deepEqual(ids(C.elegir(clientes, estados, { modo: 'fibra' })), [1]);
assert.deepEqual(ids(C.elegir(clientes, estados, { modo: 'energia' })), [2]);
assert.deepEqual(ids(C.elegir(clientes, new Map([[1, { estado: 'offline' }]]), { modo: 'otra' })), [1]);
// Potencia: los en línea que reciben eso o menos.
assert.deepEqual(ids(C.elegir(clientes, estados, { texto: '-27' })), [4, 6]);
assert.deepEqual(ids(C.elegir(clientes, estados, { texto: '-28' })), [4]);
// NAP: el nombre contiene lo escrito (NAP 12 también encuentra NAP 120: se avisa con la lista de NAP).
assert.deepEqual(ids(C.elegir(clientes, estados, { texto: 'nap 12' })), [1, 2, 4, 5]);
assert.deepEqual(ids(C.elegir(clientes, estados, { texto: 'belgrano' })), [6]);
// Un cliente por su nombre (lo da el mapa) o su calle.
const textos = new Map([[3, ['LEZCANO PABLO', 'Belgrano 450']], [4, ['Gómez Ana', 'San Martín 12']]]);
const deMapa = (id) => textos.get(id) ?? [];
assert.deepEqual(ids(C.elegir(clientes, estados, { texto: 'pablo lezcano' }, deMapa)), [3]);
assert.deepEqual(ids(C.elegir(clientes, estados, { texto: 'gomez' }, deMapa)), [4]);
assert.deepEqual(ids(C.elegir(clientes, estados, { modo: 'caidos', texto: 'gomez' }, deMapa)), []);
// Un cliente sin dato de la OLT se encuentra por nombre igual (solo no entra en caídos ni potencia).
assert.deepEqual(ids(C.elegir(clientes, estados, { texto: 'perez' }, (id) => (id === 7 ? ['Pérez Juan'] : []))), [7]);
// PON.
assert.deepEqual(ids(C.elegir(clientes, estados, { texto: '0/13/2' })), [1, 2, 4, 5]);
// Se combinan: caídos de la NAP 12; sin luz del PON 0/13/3 (ninguno).
assert.deepEqual(ids(C.elegir(clientes, estados, { modo: 'caidos', texto: 'NAP12' })), [1, 2]);
assert.deepEqual(ids(C.elegir(clientes, estados, { modo: 'fibra', texto: '0/13/3' })), []);
// Sin estados todavía: un filtro pedido deja ver ninguno (no todos).
assert.deepEqual(ids(C.elegir(clientes, null, { modo: 'caidos' })), []);

// Las cuentas para los botones.
assert.deepEqual(C.cuentas(estados), { caidos: 3, fibra: 1, energia: 1, otra: 1 });
assert.deepEqual(C.cuentas(null), { caidos: 0, fibra: 0, energia: 0, otra: 0 });

// Las NAP que coinciden con lo escrito (para que se vea si «NAP 12» agarró también la 120).
assert.deepEqual(C.napsQueCoinciden(estados, 'nap 12'), ['NAP 12', 'NAP 120']);

// El texto del resultado.
assert.equal(C.resumen(3, { modo: 'caidos' }), '3 clientes caídos');
assert.equal(C.resumen(1, { modo: 'fibra', texto: 'NAP 12' }), '1 cliente sin luz · NAP 12');
assert.equal(C.resumen(2, { texto: '-27' }), '2 clientes con −27 dBm o menos');
assert.equal(C.resumen(1, { texto: 'lezcano' }), '1 cliente · lezcano');
assert.equal(C.resumen(0, { modo: 'energia' }), 'Ningún cliente sin energía');

console.log('clientes-filtro: bien');
