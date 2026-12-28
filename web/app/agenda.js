// La lógica de la app de los técnicos: órdenes por día, lo de cada uno, teléfonos y señal.
// Sin DOM, para poder probarla con Node (pruebas/app-tecnicos.test.mjs).

const ZONA = 'America/Argentina/Buenos_Aires';
const fechaISO = new Intl.DateTimeFormat('en-CA', { timeZone: ZONA, year: 'numeric', month: '2-digit', day: '2-digit' });

// El día de un instante en Argentina, contado en días (para restar).
const dia = (t) => Date.parse(`${fechaISO.format(t)}T00:00:00Z`) / 864e5;

export function porDia(ordenes, ahora = Date.now()) {
  const grupos = { Atrasadas: [], Hoy: [], 'Mañana': [], 'Más adelante': [], 'Sin fecha': [] };
  const hoy = dia(ahora);
  for (const o of ordenes) {
    const t = Date.parse(o.inicio ?? '');
    if (Number.isNaN(t)) {
      grupos['Sin fecha'].push(o);
      continue;
    }
    const d = dia(t) - hoy;
    grupos[d < 0 ? 'Atrasadas' : d === 0 ? 'Hoy' : d === 1 ? 'Mañana' : 'Más adelante'].push(o);
  }
  return Object.entries(grupos).filter(([, l]) => l.length).map(([titulo, l]) => ({ titulo, ordenes: l }));
}

// quien: el id de un técnico, 'ninguno' (sin asignar) o '' (todos).
export function deTecnico(lista, quien) {
  if (!quien) return lista;
  return lista.filter((x) => (quien === 'ninguno' ? !x.tecnico_id : x.tecnico_id === quien));
}

// Los diez números de un teléfono argentino (característica y número, sin 0, 15, 54 ni 9);
// null si falta la característica: no se adivina.
function nacional(texto) {
  let n = String(texto ?? '').split(/[/,;]/)[0].replace(/\D/g, '').replace(/^00/, '');
  if (n.length >= 12 && n.startsWith('54')) n = n.slice(2);
  if ((n.length === 11 || n.length === 13) && n.startsWith('9')) n = n.slice(1);
  if (n.startsWith('0')) n = n.slice(1);
  if (n.length === 12) {
    const i = n.startsWith('1115') ? 2 : [3, 4].find((k) => n.slice(k, k + 2) === '15');
    if (i) n = n.slice(0, i) + n.slice(i + 2);
  }
  return n.length === 10 ? n : null;
}

export function whatsapp(texto) {
  const n = nacional(texto);
  return n && `549${n}`;
}

export function telefono(texto) {
  const n = nacional(texto);
  // Con +54 9 si vino como celular; si no se sabe, se marca como está escrito.
  if (n && /^\D*(54\D*9|0?\d{2,4}\D*15)/.test(String(texto))) return `+549${n}`;
  if (n) return `0${n}`;
  const solo = String(texto ?? '').split(/[/,;]/)[0].replace(/\D/g, '');
  return solo.length >= 6 ? solo : null;
}

export function comoLlegar(ubicacion) {
  if (!Array.isArray(ubicacion) || ubicacion.length !== 2) return null;
  return `https://www.google.com/maps/dir/?api=1&destination=${ubicacion[1]},${ubicacion[0]}`;
}

const TIPOS = { installation: 'Alta', resignation: 'Baja', technical: 'Servicio técnico', feasibility: 'Factibilidad' };
export const tipoOrden = (t) => (Object.hasOwn(TIPOS, t ?? '') ? TIPOS[t] : 'Orden');

const ESTADOS = { pending: 'Pendiente', assigned: 'Asignado', to_reschedule: 'A reprogramar', enabled: 'Habilitado',
  disabled: 'Cortado', alerted: 'Con aviso', degraded: 'Degradado' };
export const textoEstado = (e) => (Object.hasOwn(ESTADOS, e ?? '') ? ESTADOS[e] : e ?? '');

export const dbm = (rx) => `${rx.toFixed(1).replace('.', ',')} dBm`;

// Cómo está la ONT, en pocas palabras; null si no se sabe cuál es. textoMotivo: el de causas.js.
export function senal(ont, textoMotivo = (m) => m) {
  if (!ont) return null;
  if (ont.nivel === 'caida') return { texto: `Caída · ${textoMotivo(ont.motivo)}`, nivel: 'caida' };
  if (typeof ont.rx !== 'number') return { texto: 'En línea', nivel: 'bien' };
  return { texto: dbm(ont.rx), nivel: ont.nivel };
}

export function fecha(iso, ahora = Date.now()) {
  const t = Date.parse(iso ?? '');
  if (Number.isNaN(t)) return '';
  const hora = new Intl.DateTimeFormat('es-AR', { timeZone: ZONA, hour: '2-digit', minute: '2-digit', hour12: false }).format(t);
  if (dia(t) === dia(ahora)) return hora;
  return `${new Intl.DateTimeFormat('es-AR', { timeZone: ZONA, day: 'numeric', month: 'numeric' }).format(t)} ${hora}`;
}
