// Qué clientes se ven en el mapa: los caídos (todos o por su causa: LOS, sin energía, cortados, sin causa) y lo que se escribe
// en el casillero: una potencia (-27: los que reciben eso o menos), un puerto PON
// (0/13/2) o un texto libre que busca en la NAP y en el cliente (nombre, calle,
// contrato), sin importar acentos, mayúsculas ni el orden de las palabras.
// Sin DOM, para poder probarlo; el mapa usa el conjunto que devuelve elegir().

import { motivoDe } from './causas.js';

const sinAcentos = (t) => String(t ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
const SEPARA = /[\s,.;:\-_·/#()]+/;
const pegado = (t) => t.split(SEPARA).join('');

const POTENCIA = /^[<≤]?\s*[-−–]?\s*(\d{1,2}(?:[.,]\d+)?)\s*(?:dbm)?$/i;

export function interpretar(texto) {
  const t = String(texto ?? '').trim().replace(/\s+/g, ' ');
  if (!t) return null;
  const p = t.match(POTENCIA);
  if (p) {
    const v = Number(p[1].replace(',', '.'));
    if (v > 0 && v <= 50) return { potencia: -v };
  }
  const pon = normalizarPon(t);
  if (pon) return { pon };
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
  const n = { caidos: 0, fibra: 0, energia: 0, corte: 0, otra: 0 };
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

const MODO = { caidos: ['caído', 'caídos'], fibra: ['con LOS'], energia: ['sin energía'], corte: ['cortado', 'cortados'], otra: ['sin causa'] };

export function resumen(n, { modo = '', texto = '' } = {}) {
  let t = n === 0 ? 'Ningún cliente' : n === 1 ? '1 cliente' : `${n} clientes`;
  if (modo && MODO[modo]) t += ` ${MODO[modo][n === 1 || n === 0 ? 0 : MODO[modo].length - 1]}`;
  const f = interpretar(texto);
  if (f?.potencia !== undefined) t += ` con ${String(f.potencia).replace('-', '−').replace('.', ',')} dBm o menos`;
  else if (f) t += ` · ${String(texto).trim()}`;
  return t;
}

// ---- A qué puerto PON pega cada NAP (0.20.0) ----

const FORMA_PON = /^(?:g?pon\s*)?(\d{1,2})\s*\/\s*(\d{1,2})\s*\/\s*(\d{1,3})$/i;

// "GPON 0/15/0", " 0 / 15 / 0 " → "0/15/0"; lo que no tiene forma de puerto → null.
export function normalizarPon(texto) {
  const m = String(texto ?? '').trim().match(FORMA_PON);
  return m ? `${Number(m[1])}/${Number(m[2])}/${Number(m[3])}` : null;
}

// La misma NAP escrita de formas distintas ("NAP-089", "nap 089") da la misma clave.
export const claveNap = (nombre) => pegado(sinAcentos(nombre));

const porPuerto = (a, b) => a.localeCompare(b, 'es', { numeric: true });

// lecturas: [{ interfaz }] (las ONTs de una NAP). Map(pon -> ONTs), el de más ONTs primero.
export function contarPones(lecturas) {
  const m = new Map();
  for (const l of lecturas ?? []) {
    const pon = normalizarPon(l?.interfaz);
    if (pon) m.set(pon, (m.get(pon) ?? 0) + 1);
  }
  return new Map([...m].sort(([a, x], [b, y]) => y - x || porPuerto(a, b)));
}

// estados: Map id -> { nap, interfaz }. Devuelve Map(clave de la NAP -> Map(pon -> ONTs)),
// cada uno con el puerto de más ONTs primero.
export function ponesPorNap(estados) {
  const cuenta = new Map();
  for (const e of estados?.values() ?? []) {
    const pon = normalizarPon(e?.interfaz);
    const k = e?.nap ? claveNap(e.nap) : '';
    if (!pon || !k) continue;
    if (!cuenta.has(k)) cuenta.set(k, new Map());
    const m = cuenta.get(k);
    m.set(pon, (m.get(pon) ?? 0) + 1);
  }
  const out = new Map();
  for (const [k, m] of cuenta) out.set(k, new Map([...m].sort(([a, x], [b, y]) => y - x || porPuerto(a, b))));
  return out;
}

// El puerto de una NAP: el de la mayoría de sus ONTs (lo que se lee de la OLT); si no tiene,
// lo anotado en la NAP; si no, lo que dice Wispro. aviso: cuando las fuentes no coinciden.
export function ponDeNap({ anotado = null, medidos = null, wispro = null } = {}) {
  const a = normalizarPon(anotado);
  const w = normalizarPon(wispro);
  const lista = [...(medidos ?? new Map())].filter(([p, n]) => normalizarPon(p) && n > 0)
    .sort(([p, x], [q, y]) => y - x || porPuerto(p, q));
  const avisos = [];
  let r;
  if (lista.length) {
    const [[pon, onts], ...otros] = lista;
    r = { pon, fuente: 'onts', onts, otros };
    if (otros.length) avisos.push(`Sus ONTs están en ${lista.length} puertos PON: ${lista.map(([p, n]) => `${p} (${n})`).join(', ')}.`);
    if (a && a !== pon) avisos.push(`Anotado a mano en ${a}, pero sus ONTs están en ${pon}.`);
    if (w && w !== pon) avisos.push(`En Wispro figura en ${w}, pero sus ONTs están en ${pon}.`);
  } else if (a) {
    r = { pon: a, fuente: 'anotado', onts: 0, otros: [] };
    if (w && w !== a) avisos.push(`En Wispro figura en ${w}, pero está anotada en ${a}.`);
  } else if (w) {
    r = { pon: w, fuente: 'wispro', onts: 0, otros: [] };
  } else {
    r = { pon: null, fuente: null, onts: 0, otros: [] };
  }
  return { ...r, anotado: a, wispro: w, aviso: avisos.length ? avisos.join(' ') : null };
}

export function textoPon(r) {
  if (!r?.pon) return null;
  if (r.fuente === 'onts') return `${r.pon} · según ${r.onts} ${r.onts === 1 ? 'ONT' : 'ONTs'}`;
  return `${r.pon} · ${r.fuente === 'anotado' ? 'anotado' : 'según Wispro'}`;
}

// naps: [{ nombre, pon }]. Los nombres de las que pegan en ese puerto, ordenados.
export function napsEnPon(naps, pon) {
  const p = normalizarPon(pon);
  if (!p) return [];
  return (naps ?? []).filter((n) => n?.pon === p).map((n) => n.nombre)
    .sort((a, b) => String(a).localeCompare(String(b), 'es', { numeric: true }));
}
