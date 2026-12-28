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

// El detalle: cada dato con su nombre, y sin los que no están.
const ficha = { nombre: 'Gómez, Ana', contrato: 391, estado: 'enabled', direccion: 'San Martín 101', referencia: 'Depto 2', telefono: '3476 123456',
  ubicacion: [-61.15, -32.85], nap: 'NAP-012', puerto: 3, sn: 'HWTC90BCF28A', ip: '10.46.0.7', alta: '2026-12-01',
  ont: { nivel: 'bien', rx: -21.3, interfaz: '0/15/0', cuando: '2026-12-28T14:00:00Z', ultima_caida: '2026-12-26T14:00:00Z' } };
assert.deepEqual(A.datosCliente(ficha, undefined, ahora), [['Contrato', '#391'], ['Servicio', 'Habilitado'], ['Cliente desde', '1/12/2026'],
  ['Teléfono', '3476 123456'], ['Dirección', 'San Martín 101'], ['Referencia', 'Depto 2'], ['Caja NAP', 'NAP-012, puerto 3'], ['Puerto PON', '0/15/0'],
  ['ONT', 'HWTC90BCF28A'], ['Señal', '-21,3 dBm', 'bien'], ['Última lectura', '11:00'], ['Última caída', '26/12 11:00'], ['IP', '10.46.0.7']]);
assert.deepEqual(A.datosCliente({ prospecto: true, nombre: 'Carla' }), [['Contrato', 'Cliente nuevo, todavía sin contrato'],
  ['Teléfono', 'Sin cargar en Wispro'], ['Dirección', 'Sin cargar en Wispro']]);
assert.deepEqual(A.datosOrden(o(1, '2026-12-28T09:00:00-03:00', { fin: '2026-12-28T10:00:00-03:00', tecnico: 'Franco', creado: '2026-12-20T10:00:00-03:00' }), ahora),
  [['Tipo', 'Servicio técnico'], ['Estado', 'Pendiente'], ['Técnico', 'Franco'], ['Inicio', '09:00'], ['Fin', '10:00'], ['Cargada', '20/12 10:00']]);
assert.deepEqual(A.datosReclamo({ estado: 'assigned', categoria: 'Soporte', prioridad: 'high', creado: null, vence: null }, ahora),
  [['Estado', 'Asignado'], ['Categoría', 'Soporte'], ['Prioridad', 'Alta'], ['Técnico', 'Sin asignar']]);

// La dirección de cada pantalla: la sección y, si se abrió algo, qué.
assert.deepEqual(A.leerRuta('#ordenes/o1'), { seccion: 'ordenes', id: 'o1' });
assert.deepEqual(A.leerRuta('#ordenes/o1/2'), { seccion: 'ordenes', id: 'o1', red: 2 }); // el enlace que va en la nota de Wispro
assert.deepEqual(A.medidas(4000, 3000, 1600), [1600, 1200]);
assert.deepEqual(A.medidas(3000, 4000, 1600), [1200, 1600]);
assert.deepEqual(A.medidas(800, 600, 1600), [800, 600]); // no se agranda
assert.deepEqual(A.leerRuta(''), { seccion: 'ordenes', id: null });
assert.deepEqual(A.leerRuta('#otra/1'), { seccion: 'ordenes', id: null });
assert.deepEqual(A.leerRuta('#caidas/%E0%A4%A'), { seccion: 'caidas', id: null });
assert.deepEqual(A.leerRuta(A.ruta('caidas', '0/1/2:3')), { seccion: 'caidas', id: '0/1/2:3' });
console.log('app-tecnicos: todo bien');

// El alta: qué está hecho, qué se está haciendo y qué falta.
const alta = { paso: 'ont', faltan: [], haciendo: null, falla: null, ont: null, mac: null, ip: '10.46.0.9' };
const pasos = (x) => A.pasosAlta({ ...alta, ...x }).map((p) => p.estado).join();
assert.equal(pasos({ paso: 'datos', faltan: ['el plan'] }), 'sigue,falta,falta,falta');
assert.match(A.pasosAlta({ ...alta, paso: 'datos', faltan: ['la OLT', 'el plan'] })[0].detalle, /la OLT, el plan/);
assert.equal(pasos({}), 'hecho,sigue,falta,falta');
assert.equal(pasos({ haciendo: 'ont' }), 'hecho,haciendo,falta,falta');
assert.equal(pasos({ paso: 'mac', haciendo: 'mac' }), 'hecho,hecho,haciendo,falta');
assert.equal(pasos({ paso: 'servidor', falla: 'x' }), 'hecho,hecho,hecho,sigue');
assert.equal(pasos({ paso: 'listo' }), 'hecho,hecho,hecho,hecho');
assert.deepEqual(A.leerRuta('#altas/957'), { seccion: 'altas', id: '957' });
