// Pruebas de cómo se separan las ONT caídas por su causa (web/js/causas.js). Sin navegador:
//   node pruebas/causas.test.mjs      (Node 20.19 o más nuevo)
import assert from 'node:assert/strict';
import * as C from '../web/js/causas.js';

const ont = (nivel, motivo) => ({ nivel, motivo });

// Las tres causas, en el orden y con los nombres que usan los técnicos.
assert.deepEqual(C.MOTIVOS_CAIDA.map(([k]) => k), ['fibra', 'energia', 'corte', 'otra']);
assert.deepEqual(C.MOTIVOS_CAIDA.map(([, t]) => t), ['LOS', 'Sin energía', 'Cortadas', 'Sin causa']);

// La causa de una ONT: lo que no es fibra ni energía es «sin causa».
assert.equal(C.motivoDe(ont('caida', 'fibra')), 'fibra');
assert.equal(C.motivoDe(ont('caida', 'energia')), 'energia');
assert.equal(C.motivoDe(ont('caida', 'otra')), 'otra');
assert.equal(C.motivoDe(ont('caida', 'corte')), 'corte');
assert.equal(C.motivoDe(ont('caida', undefined)), 'otra');
assert.equal(C.motivoDe(ont('caida', null)), 'otra');
assert.equal(C.motivoDe(ont('caida', 'cualquiera')), 'otra');

// Filtrar: sin motivo pasa todo; con motivo, solo las caídas por esa causa.
assert.equal(C.pasaMotivo(ont('bien', 'fibra'), ''), true);
assert.equal(C.pasaMotivo(ont('caida', 'energia'), ''), true);
assert.equal(C.pasaMotivo(ont('caida', 'energia'), 'energia'), true);
assert.equal(C.pasaMotivo(ont('caida', 'energia'), 'fibra'), false);
assert.equal(C.pasaMotivo(ont('caida', undefined), 'otra'), true);
// Una ONT en línea guarda la causa de su última caída: no cuenta como caída por esa causa.
assert.equal(C.pasaMotivo(ont('bien', 'fibra'), 'fibra'), false);
assert.equal(C.pasaMotivo(ont('critica', 'energia'), 'energia'), false);

// Contar: solo las caídas, y las tres causas suman el total de caídas.
const onts = [
  ont('caida', 'fibra'), ont('caida', 'fibra'), ont('caida', 'fibra'),
  ont('caida', 'energia'), ont('caida', 'energia'),
  ont('caida', 'otra'), ont('caida', null), ont('caida', 'corte'),
  ont('bien', 'fibra'), ont('atencion', 'energia'), ont('sin-dato', null),
];
const n = C.contarMotivos(onts);
assert.deepEqual(n, { fibra: 3, energia: 2, corte: 1, otra: 2 });
assert.equal(n.fibra + n.energia + n.corte + n.otra, onts.filter((o) => o.nivel === 'caida').length);
assert.deepEqual(C.contarMotivos([]), { fibra: 0, energia: 0, corte: 0, otra: 0 });

// Texto para el renglón de una ONT caída: siempre dice la causa.
assert.equal(C.textoMotivo('fibra'), 'LOS');
assert.equal(C.textoMotivo('corte'), 'cortada');
assert.equal(C.textoMotivo('energia'), 'sin energía');
assert.equal(C.textoMotivo('otra'), 'sin causa');
assert.equal(C.textoMotivo(undefined), 'sin causa');

// Lo que dijo la OLT, en castellano: es el dato de las «sin causa» (y de las cortadas, si cambió).
assert.equal(C.textoCausa('reset ONT'), 'la reiniciaron desde la OLT');
assert.equal(C.textoCausa('re-register ONT'), 'se volvió a registrar');
assert.equal(C.textoCausa('deactived ONT due to the ring'), 'la OLT la apagó por un lazo (anillo) en la red del cliente');
assert.equal(C.textoCausa('reset ONT by ONT reset button'), 'la reiniciaron con el botón de la ONT');
assert.equal(C.textoCausa('desactivada en la OLT'), 'desactivada en la OLT');
assert.equal(C.textoCausa('desactivada en la OLT (antes: LOSi/LOBi)'), 'desactivada en la OLT (antes: LOSi/LOBi)');
assert.equal(C.textoCausa('deactive ONT success'), 'desactivada en la OLT');
assert.equal(C.textoCausa(null), 'la OLT no informa la causa');
assert.equal(C.textoCausa(''), 'la OLT no informa la causa');
assert.equal(C.textoCausa('causa 99'), 'la OLT informa la causa 99');
assert.equal(C.textoCausa('algo raro'), 'la OLT dice «algo raro»');
// El renglón: el grupo y, si no es LOS ni energía, lo que dijo la OLT.
assert.equal(C.detalleCaida({ motivo: 'fibra', causa: 'LOS' }), 'LOS');
assert.equal(C.detalleCaida({ motivo: 'energia', causa: 'dying-gasp' }), 'sin energía');
assert.equal(C.detalleCaida({ motivo: 'otra', causa: 'reset ONT' }), 'sin causa: la reiniciaron desde la OLT');
assert.equal(C.detalleCaida({ motivo: 'otra' }), 'sin causa: la OLT no informa la causa');
assert.equal(C.detalleCaida({ motivo: 'corte', causa: 'desactivada en la OLT' }), 'cortada: desactivada en la OLT');

console.log('causas: bien');
