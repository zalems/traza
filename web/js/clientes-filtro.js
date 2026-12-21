// Qué clientes se ven en el mapa: los caídos (todos o por su causa) y lo que se escribe
// en el casillero: una potencia (-27: los que reciben eso o menos), un puerto PON
// (0/13/2) o un texto libre que busca en la NAP y en el cliente (nombre, calle,
// contrato), sin importar acentos, mayúsculas ni el orden de las palabras.
// Sin DOM, para poder probarlo; el mapa usa el conjunto que devuelve elegir().

import { motivoDe } from './causas.js';

const sinAcentos = (t) => String(t ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
const SEPARA = /[\s,.;:\-_·/#()]+/;
const pegado = (t) => t.split(SEPARA).join('');

const POTENCIA = /^[<≤]?\s*[-−–]?\s*(\d{1,2}(?:[.,]\d+)?)\s*(?:dbm)?$/i;
const PON = /^\d{1,2}\/\d{1,2}\/\d{1,3}$/;

export function interpretar(texto) {
  const t = String(texto ?? '').trim().replace(/\s+/g, ' ');
  if (!t) return null;
  const p = t.match(POTENCIA);
  if (p) {
    const v = Number(p[1].replace(',', '.'));
    if (v > 0 && v <= 50) return { potencia: -v };
  }
  if (PON.test(t)) return { pon: t };
  return { texto: t };
}

// ¿Lo escrito está en estos campos? Pegado ("nap12" en "NAP 12") o palabra por palabra en
// cualquier orden y en cualquiera de los campos ("pablo lezcano" en "LEZCANO PABLO").
export function coincide(campos, texto) {
  const q = sinAcentos(texto);
  if (!q) return true;
  const vals = campos.filter((v) => v !== null && v !== undefined && v !== '').map(sinAcentos);
  if (!vals.length) return false;
  const qp = pegado(q);
  if (qp && vals.some((v) => pegado(v).includes(qp))) return true;
  const todo = vals.join(' ');
  const palabras = q.split(SEPARA).filter(Boolean);
  return palabras.length > 0 && palabras.every((w) => todo.includes(w));
}

const caido = (e) => e?.estado === 'offline';

function pasaModo(e, modo) {
  if (!modo) return true;
  if (!caido(e)) return false;
  return modo === 'caidos' || motivoDe(e) === modo;
}

// clientes: ids de los clientes del mapa; estados: Map id -> { estado, motivo, rx, nap, interfaz };
// textoDe(id): lo que el mapa sabe del cliente (nombre, calle…). null: no se filtra.
export function elegir(clientes, estados, { modo = '', texto = '' } = {}, textoDe = () => []) {
  const f = interpretar(texto);
  if (!modo && !f) return null;
  const out = new Set();
  for (const id of clientes) {
    const e = estados?.get(id);
    if (!pasaModo(e, modo)) continue;
    if (f?.potencia !== undefined && !(e?.estado === 'online' && typeof e.rx === 'number' && e.rx <= f.potencia)) continue;
    if (f?.pon !== undefined && e?.interfaz !== f.pon) continue;
    if (f?.texto !== undefined && !coincide([e?.nap, ...(textoDe(id) ?? [])], f.texto)) continue;
    out.add(id);
  }
  return out;
}

export function cuentas(estados) {
  const n = { caidos: 0, fibra: 0, energia: 0, otra: 0 };
  for (const e of estados?.values() ?? []) {
    if (!caido(e)) continue;
    n.caidos += 1;
    n[motivoDe(e)] += 1;
  }
  return n;
}

export function napsQueCoinciden(estados, texto) {
  const nombres = new Set();
  for (const e of estados?.values() ?? []) if (e?.nap && coincide([e.nap], texto)) nombres.add(e.nap);
  return [...nombres].sort((a, b) => a.localeCompare(b, 'es', { numeric: true }));
}

const MODO = { caidos: ['caído', 'caídos'], fibra: ['sin luz'], energia: ['sin energía'], otra: ['sin causa'] };

export function resumen(n, { modo = '', texto = '' } = {}) {
  let t = n === 0 ? 'Ningún cliente' : n === 1 ? '1 cliente' : `${n} clientes`;
  if (modo && MODO[modo]) t += ` ${MODO[modo][n === 1 || n === 0 ? 0 : MODO[modo].length - 1]}`;
  const f = interpretar(texto);
  if (f?.potencia !== undefined) t += ` con ${String(f.potencia).replace('-', '−').replace('.', ',')} dBm o menos`;
  else if (f) t += ` · ${String(texto).trim()}`;
  return t;
}
