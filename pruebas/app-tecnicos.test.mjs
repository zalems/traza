// Pruebas de la lógica de la app de los técnicos (web/app/agenda.js). Sin navegador:
//   node pruebas/app-tecnicos.test.mjs      (Node 20.19 o más nuevo)
import assert from 'node:assert/strict';
import * as A from '../web/app/agenda.js';
import { detalleCaida } from '../web/js/causas.js';

const ahora = Date.parse('2026-12-28T15:00:00Z'); // 12:00 en Argentina
const o = (numero, inicio, extra = {}) => ({ numero, inicio, tecnico_id: 'f', tipo: 'technical', estado: 'pending', ...extra });

// Los días se cortan a la medianoche de Argentina, no a la de UTC.
const g = A.porDia([o(1, '2026-12-28T09:00:00-03:00'), o(2, '2026-12-28T23:30:00-03:00'), o(3, '2026-12-29T08:00:00-03:00'),
  o(4, '2026-12-26T08:00:00-03:00'), o(5, null), o(6, '2027-01-04T08:00:00-03:00')], ahora);
assert.deepEqual(g.map((x) => [x.titulo, x.ordenes.map((y) => y.numero)]), [
  ['Atrasadas', [4]], ['Hoy', [1, 2]], ['Mañana', [3]], ['Más adelante', [6]], ['Sin fecha', [5]]]);
assert.deepEqual(A.porDia([], ahora), []);

// Lo de cada técnico; sin elegir, todo.
const lista = [o(1, null), o(2, null, { tecnico_id: 'n' }), o(3, null, { tecnico_id: null })];
assert.deepEqual(A.deTecnico(lista, 'f').map((x) => x.numero), [1]);
assert.deepEqual(A.deTecnico(lista, '').map((x) => x.numero), [1, 2, 3]);
assert.deepEqual(A.deTecnico(lista, 'ninguno').map((x) => x.numero), [3]);

// Teléfonos argentinos para WhatsApp: 549 + característica + número, sin el 15.
assert.equal(A.whatsapp('+54 9 3476 15-123456'), '5493476123456');
assert.equal(A.whatsapp('3476 123456'), '5493476123456');
assert.equal(A.whatsapp('03476-15-123456'), '5493476123456');
assert.equal(A.whatsapp('+54 3476 123456'), '5493476123456');
assert.equal(A.whatsapp('341 15 5123456'), '5493415123456');
assert.equal(A.whatsapp('11 15 41234567'), '5491141234567');
assert.equal(A.whatsapp('123456'), null); // sin característica no se adivina
assert.equal(A.whatsapp(null), null);
assert.equal(A.telefono('+54 9 3476 15-123456 / casa'), '+5493476123456');
assert.equal(A.telefono('123456'), '123456');
assert.equal(A.telefono('—'), null);

assert.equal(A.comoLlegar([-61.15, -32.85]), 'https://www.google.com/maps/dir/?api=1&destination=-32.85,-61.15');
assert.equal(A.comoLlegar(null), null);
assert.equal(A.tipoOrden('installation'), 'Alta');
assert.equal(A.tipoOrden('resignation'), 'Baja');
assert.equal(A.tipoOrden('otra'), 'Orden');
assert.deepEqual(A.senal({ nivel: 'bien', rx: -21.3 }), { texto: '-21,3 dBm', nivel: 'bien' });
assert.equal(A.senal({ nivel: 'caida', motivo: 'energia' }).nivel, 'caida');
assert.equal(A.senal({ nivel: 'caida', motivo: 'corte', causa: 'deactive ONT success' }, detalleCaida).texto, 'Caída · cortada: desactivada en la OLT');
assert.equal(A.senal({ nivel: 'caida', motivo: 'fibra', causa: 'LOS' }, detalleCaida).texto, 'Caída · LOS');
assert.equal(A.senal(null), null);
console.log('app-tecnicos: todo bien');
