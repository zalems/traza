// Las ONT caídas, separadas por su causa: LOS (fibra: LOS, LOF…: no le llega luz), sin
// energía (dying gasp), cortadas (desactivadas en la OLT: así cortaba el servicio el
// sistema viejo) y sin causa (la OLT no dice o dice otra cosa: de esas se muestra lo que
// dijo, en castellano). La causa la manda la API en `motivo` (el grupo) y `causa` (lo que
// dijo la OLT); acá solo se agrupa y se escribe, sin tocar el DOM, para poder probarlo.

export const MOTIVOS_CAIDA = [['fibra', 'LOS'], ['energia', 'Sin energía'], ['corte', 'Cortadas'], ['otra', 'Sin causa']];

const TEXTO = { fibra: 'LOS', energia: 'sin energía', corte: 'cortada', otra: 'sin causa' };
const MOTIVOS = new Set(['fibra', 'energia', 'corte']);

export function motivoDe(o) {
  return MOTIVOS.has(o?.motivo) ? o.motivo : 'otra';
}

export function pasaMotivo(o, motivo) {
  if (!motivo) return true;
  return o.nivel === 'caida' && motivoDe(o) === motivo;
}

export function contarMotivos(onts) {
  const n = { fibra: 0, energia: 0, corte: 0, otra: 0 };
  for (const o of onts) if (o.nivel === 'caida') n[motivoDe(o)] += 1;
  return n;
}

export function textoMotivo(motivo) {
  return TEXTO[motivo] ?? TEXTO.otra;
}

// Lo que informa una Huawei (hwGponDeviceOntControlLastDownCause), en castellano.
const CAUSAS = {
  'reset ont': 'la reiniciaron desde la OLT',
  're-register ont': 'se volvió a registrar',
  'deactive ont success': 'desactivada en la OLT',
  'deactive ont fails': 'falló un intento de desactivarla',
  'deactived ont due to the ring': 'la OLT la apagó por un lazo (anillo) en la red del cliente',
  'deactived ont due to broadcast attack': 'la OLT la apagó por un ataque de broadcast desde el cliente',
  'shut down ont optical module': 'apagaron su módulo óptico',
  'reset ont by ont command': 'la reinició un comando',
  'reset ont by ont reset button': 'la reiniciaron con el botón de la ONT',
  'reset ont by ont software': 'se reinició sola (software de la ONT)',
  'operator check fail': 'no pasó el control del operador',
  'a rogue ont detected by itself': 'emite fuera de turno (ONT rogue)',
  'pop up fail': 'falló al volver a conectarse (pop up fail)',
  lok: 'falla de la clave de cifrado (LOKi)',
  loki: 'falla de la clave de cifrado (LOKi)',
  sfi: 'falla de la señal (SFi)',
};

export function textoCausa(causa) {
  const t = String(causa ?? '').trim();
  if (!t) return 'la OLT no informa la causa';
  if (/^desactivada/i.test(t)) return t;
  const c = CAUSAS[t.toLowerCase()];
  if (c) return c;
  const n = t.match(/^causa (-?\d+)$/i);
  if (n) return `la OLT informa la causa ${n[1]}`;
  return `la OLT dice «${t}»`;
}

// El renglón de una caída: el grupo y, si no es LOS ni energía, lo que dijo la OLT.
export function detalleCaida(o) {
  const m = motivoDe(o);
  if (m === 'fibra' || m === 'energia') return textoMotivo(m);
  return `${textoMotivo(m)}: ${textoCausa(o?.causa)}`;
}
