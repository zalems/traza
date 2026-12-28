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
assert.deepEqual(C.cuentas(estados), { caidos: 3, fibra: 1, energia: 1, corte: 0, otra: 1 });
assert.deepEqual(C.cuentas(null), { caidos: 0, fibra: 0, energia: 0, corte: 0, otra: 0 });
assert.deepEqual(ids(C.elegir([1, 2], new Map([[1, { estado: 'offline', motivo: 'corte' }], [2, { estado: 'offline', motivo: 'otra' }]]), { modo: 'corte' })), [1]);

// Las NAP que coinciden con lo escrito (para que se vea si «NAP 12» agarró también la 120).
assert.deepEqual(C.napsQueCoinciden(estados, 'nap 12'), ['NAP 12', 'NAP 120']);

// El texto del resultado.
assert.equal(C.resumen(3, { modo: 'caidos' }), '3 clientes caídos');
assert.equal(C.resumen(1, { modo: 'fibra', texto: 'NAP 12' }), '1 cliente con LOS · NAP 12');
assert.equal(C.resumen(4, { modo: 'corte' }), '4 clientes cortados');
assert.equal(C.resumen(2, { texto: '-27' }), '2 clientes con −27 dBm o menos');
assert.equal(C.resumen(1, { texto: 'lezcano' }), '1 cliente · lezcano');
assert.equal(C.resumen(0, { modo: 'energia' }), 'Ningún cliente sin energía');

console.log('clientes-filtro: bien');

// ---- 0.20.0: a qué puerto PON pega cada NAP ----
// normalizarPon: lo que se anota a mano en la NAP.
assert.equal(C.normalizarPon('0/15/0'), '0/15/0');
assert.equal(C.normalizarPon(' 0 / 15 / 0 '), '0/15/0');
assert.equal(C.normalizarPon('GPON 0/15/0'), '0/15/0');
assert.equal(C.normalizarPon('pon 0/13/2'), '0/13/2');
assert.equal(C.normalizarPon('0/15'), null);
assert.equal(C.normalizarPon('NAP-089'), null);
assert.equal(C.normalizarPon(''), null);
assert.equal(C.normalizarPon(null), null);

// ponesPorNap: los PON de las ONTs de los clientes, por NAP (clave sin acentos, mayúsculas ni separadores).
const est = new Map([
  [1, { nap: 'NAP-089', interfaz: '0/15/0', estado: 'online' }],
  [2, { nap: 'nap 089', interfaz: '0/15/0', estado: 'offline' }],
  [3, { nap: 'NAP-089', interfaz: '0/13/1', estado: 'online' }],
  [4, { nap: 'NAP-012', interfaz: '0/13/2', estado: 'online' }],
  [5, { nap: 'NAP-012', interfaz: null, estado: 'online' }],
  [6, { nap: null, interfaz: '0/13/3', estado: 'online' }],
]);
const pn = C.ponesPorNap(est);
assert.equal(C.claveNap('NAP-089'), C.claveNap('nap 089'));
assert.deepEqual([...pn.get(C.claveNap('NAP-089'))], [['0/15/0', 2], ['0/13/1', 1]]);
assert.deepEqual([...pn.get(C.claveNap('NAP-012'))], [['0/13/2', 1]]);
assert.equal(pn.size, 2);
assert.equal(C.ponesPorNap(null).size, 0);

// ponDeNap: lo leído de las ONTs manda; si no hay, lo anotado; si no, lo de Wispro.
const m089 = pn.get(C.claveNap('NAP-089'));
let r = C.ponDeNap({ medidos: new Map([['0/15/0', 7]]) });
assert.equal(r.pon, '0/15/0'); assert.equal(r.fuente, 'onts'); assert.equal(r.onts, 7); assert.equal(r.aviso, null);
r = C.ponDeNap({ medidos: m089 });
assert.equal(r.pon, '0/15/0'); assert.deepEqual(r.otros, [['0/13/1', 1]]);
assert.match(r.aviso, /0\/15\/0 \(2\).*0\/13\/1 \(1\)/);
r = C.ponDeNap({ anotado: 'GPON 0/15/0' });
assert.equal(r.pon, '0/15/0'); assert.equal(r.fuente, 'anotado'); assert.equal(r.aviso, null);
r = C.ponDeNap({ wispro: '0/15/0' });
assert.equal(r.pon, '0/15/0'); assert.equal(r.fuente, 'wispro');
r = C.ponDeNap({ anotado: '0/15/1', medidos: new Map([['0/15/0', 3]]) });
assert.equal(r.pon, '0/15/0'); assert.equal(r.fuente, 'onts');
assert.match(r.aviso, /anotado.*0\/15\/1.*0\/15\/0/i);
r = C.ponDeNap({ anotado: '0/15/0', medidos: new Map([['0/15/0', 3]]) });
assert.equal(r.aviso, null); assert.equal(r.anotado, '0/15/0');
r = C.ponDeNap({ wispro: '0/14/0', medidos: new Map([['0/15/0', 3]]) });
assert.match(r.aviso, /Wispro.*0\/14\/0/);
assert.equal(C.ponDeNap({}).pon, null);
assert.equal(C.ponDeNap({ anotado: 'cualquier cosa' }).pon, null);
// Empate: el de nombre menor, para que no salte de uno a otro.
assert.equal(C.ponDeNap({ medidos: new Map([['0/15/1', 2], ['0/15/0', 2]]) }).pon, '0/15/0');

// textoPon: lo que dice la ficha.
assert.equal(C.textoPon(C.ponDeNap({ medidos: new Map([['0/15/0', 7]]) })), '0/15/0 · según 7 ONTs');
assert.equal(C.textoPon(C.ponDeNap({ medidos: new Map([['0/15/0', 1]]) })), '0/15/0 · según 1 ONT');
assert.equal(C.textoPon(C.ponDeNap({ anotado: '0/15/0' })), '0/15/0 · anotado');
assert.equal(C.textoPon(C.ponDeNap({ wispro: '0/15/0' })), '0/15/0 · según Wispro');
assert.equal(C.textoPon(C.ponDeNap({})), null);

// napsEnPon: qué NAP pegan en un puerto (lista de { nombre, pon }), ordenadas.
const naps = [
  { nombre: 'NAP-100', pon: '0/15/0' }, { nombre: 'NAP-089', pon: '0/15/0' },
  { nombre: 'NAP-012', pon: '0/13/2' }, { nombre: 'NAP-200', pon: null },
];
assert.deepEqual(C.napsEnPon(naps, '0/15/0'), ['NAP-089', 'NAP-100']);
assert.deepEqual(C.napsEnPon(naps, 'GPON 0/13/2'), ['NAP-012']);
assert.deepEqual(C.napsEnPon(naps, '0/1/1'), []);
assert.deepEqual(C.napsEnPon(naps, 'x'), []);

// contarPones: los PON de una lista de lecturas ([{ interfaz }]), el de más ONTs primero.
assert.deepEqual([...C.contarPones([{ interfaz: '0/15/0' }, { interfaz: '0/13/1' }, { interfaz: '0/15/0' }, { interfaz: null }, {}])],
  [['0/15/0', 2], ['0/13/1', 1]]);
assert.equal(C.contarPones(null).size, 0);

// El casillero normaliza el puerto (antes "00/15/0" filtraba por el texto tal cual y no daba nada).
assert.deepEqual(C.interpretar('00/15/0'), { pon: '0/15/0' });
assert.deepEqual(C.interpretar('GPON 0/15/0'), { pon: '0/15/0' });

console.log('clientes-filtro (PON de NAP): ok');
