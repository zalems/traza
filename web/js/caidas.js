// La lógica de la pestaña «Caídas» del tablero de la OLT: duraciones, filtros,
// orden, lo nuevo desde el refresco anterior y la línea para copiar al grupo de
// técnicos. Sin DOM, para poder probarla con Node (pruebas/caidas.test.mjs).

import { detalleCaida } from './causas.js';

const sinTildes = (t) => String(t ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

export function duracion(s) {
  if (s === null || s === undefined || !Number.isFinite(s)) return '';
  s = Math.max(0, Math.floor(s));
  if (s < 60) return `${s} s`;
  const min = Math.floor(s / 60);
  if (min < 60) return `${min} min`;
  const h = Math.floor(min / 60);
  if (h < 24) return min % 60 ? `${h} h ${String(min % 60).padStart(2, '0')} min` : `${h} h`;
  const d = Math.floor(h / 24);
  return h % 24 ? `${d} d ${h % 24} h` : `${d} d`;
}

function textoDe(c) {
  return sinTildes([c.nombre, c.titular, c.descripcion, c.direccion, c.sn, c.interfaz, `${c.interfaz}:${c.ont_id}`,
    c.contrato === null || c.contrato === undefined ? null : `#${c.contrato}`, c.nap].filter((x) => x !== null && x !== undefined).join(' '));
}

export function filtrar(lista, { motivo = '', largas = false, texto = '', pon = '' } = {}) {
  const palabras = sinTildes(texto).split(/\s+/).filter(Boolean);
  return lista.filter((c) => (largas || !c.larga)
    && (!motivo || c.motivo === motivo)
    && (!pon || c.interfaz === pon)
    && (!palabras.length || palabras.every((p) => textoDe(c).includes(p))));
}

export function cuentas(lista) {
  const n = { todas: 0, energia: 0, fibra: 0, corte: 0, otra: 0, largas: 0 };
  for (const c of lista) {
    if (c.larga) n.largas += 1;
    else {
      n.todas += 1;
      n[c.motivo in n ? c.motivo : 'otra'] += 1;
    }
  }
  return n;
}

const partes = (interfaz) => String(interfaz ?? '').split('/').map((x) => (/^\d+$/.test(x) ? Number(x) : 1e9));

function porPuerto(a, b) {
  const x = partes(a.interfaz);
  const y = partes(b.interfaz);
  for (let i = 0; i < Math.max(x.length, y.length); i += 1) if ((x[i] ?? -1) !== (y[i] ?? -1)) return (x[i] ?? -1) - (y[i] ?? -1);
  return (a.ont_id ?? 1e9) - (b.ont_id ?? 1e9);
}

export function ordenar(lista, orden = 'reciente') {
  const t = (c) => Date.parse(c.inicio) || 0;
  const cmp = {
    reciente: (a, b) => t(b) - t(a),
    puerto: porPuerto,
    duracion: (a, b) => t(a) - t(b),
  }[orden] ?? ((a, b) => t(b) - t(a));
  return [...lista].sort(cmp);
}

// Las caídas que no estaban en el refresco anterior (null: es la primera vez, no se resalta nada).
export function nuevas(lista, antes) {
  if (!antes) return new Set();
  return new Set(lista.filter((c) => !antes.has(c.sn)).map((c) => c.sn));
}

export function lineaCopia(c, ahora = Date.now()) {
  const motivo = detalleCaida(c);
  const quien = [c.nombre, c.contrato !== null && c.contrato !== undefined ? `#${c.contrato}` : null].filter(Boolean).join(' ');
  const hace = c.inicio ? `hace ${duracion((ahora - Date.parse(c.inicio)) / 1000)}` : null;
  return [motivo[0].toUpperCase() + motivo.slice(1), quien, c.direccion, `${c.interfaz ?? '?'}:${c.ont_id ?? '?'}`, c.nap, hace]
    .filter(Boolean).join(' · ');
}
