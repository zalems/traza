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

const ESTADOS = { pending: 'Pendiente', assigned: 'Asignado', to_reschedule: 'A reprogramar', finalized: 'Finalizado, falta cerrarlo', enabled: 'Habilitado',
  disabled: 'Cortado', alerted: 'Con aviso', degraded: 'Degradado' };
export const textoEstado = (e) => (Object.hasOwn(ESTADOS, e ?? '') ? ESTADOS[e] : e ?? '');

export const dbm = (rx) => `${rx.toFixed(1).replace('.', ',')} dBm`;

// Cómo está la ONT, en pocas palabras; null si no se sabe cuál es. detalle: detalleCaida, de causas.js.
export function senal(ont, detalle = (o) => o.motivo) {
  if (!ont) return null;
  if (ont.nivel === 'caida') return { texto: `Caída · ${detalle(ont)}`, nivel: 'caida' };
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

const PRIORIDADES = { low: 'Baja', medium: 'Media', normal: 'Normal', high: 'Alta', urgent: 'Urgente', critical: 'Crítica' };
const textoPrioridad = (p) => (Object.hasOwn(PRIORIDADES, p ?? '') ? PRIORIDADES[p] : p);

// Un día sin hora ("2026-12-01"), como está escrito: no se corre por la zona horaria.
function soloDia(texto) {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(texto ?? '');
  return m ? `${Number(m[3])}/${Number(m[2])}/${m[1]}` : '';
}

// El detalle de cada cosa: [nombre, valor, clase], solo de lo que está cargado.
const cargados = (filas) => filas.filter(([, v]) => v !== null && v !== undefined && v !== '');

export function datosOrden(o, ahora = Date.now()) {
  return cargados([['Tipo', tipoOrden(o.tipo)], ['Estado', textoEstado(o.estado)], ['Técnico', o.tecnico ?? 'Sin asignar'],
    ['Inicio', fecha(o.inicio, ahora) || 'Sin fecha'], ['Fin', fecha(o.fin, ahora)], ['Cargada', fecha(o.creado, ahora)]]);
}

export function datosReclamo(r, ahora = Date.now()) {
  return cargados([['Estado', textoEstado(r.estado)], ['Categoría', r.categoria], ['Prioridad', textoPrioridad(r.prioridad)],
    ['Técnico', r.tecnico ?? 'Sin asignar'], ['Cargado', fecha(r.creado, ahora)], ['Vence', fecha(r.vence, ahora)]]);
}

export function datosCliente(c, detalle, ahora = Date.now()) {
  const s = senal(c.ont, detalle);
  return cargados([
    ['Contrato', c.prospecto ? 'Cliente nuevo, todavía sin contrato' : c.contrato ? `#${c.contrato}` : c.contratos > 1 ? `Tiene ${c.contratos}: buscalo en Clientes` : null],
    ['Servicio', textoEstado(c.estado)], ['Cliente desde', soloDia(c.alta)],
    ['Teléfono', c.telefono || 'Sin cargar en Wispro'], ['Dirección', c.direccion || 'Sin cargar en Wispro'], ['Referencia', c.referencia],
    ['Caja NAP', c.nap && (c.puerto ? `${c.nap}, puerto ${c.puerto}` : c.nap)], ['Puerto PON', c.ont?.interfaz], ['ONT', c.sn],
    s ? ['Señal', s.texto, s.nivel] : ['Señal', null],
    ['Última lectura', fecha(c.ont?.cuando, ahora)], ['Última caída', fecha(c.ont?.ultima_caida, ahora)], ['IP', c.ip]]);
}

// La dirección de cada pantalla: #seccion o #seccion/lo-que-se-abrió.
export const SECCIONES = ['ordenes', 'reclamos', 'clientes', 'caidas', 'altas', 'cargar'];
export const ruta = (seccion, id) => `#${seccion}/${encodeURIComponent(id)}`;
export function leerRuta(hash) {
  // Un tercer dato dice de qué red es: va en los enlaces que quedan en Wispro.
  const [seccion, id, red] = String(hash ?? '').replace(/^#/, '').split('/');
  if (!SECCIONES.includes(seccion)) return { seccion: 'ordenes', id: null };
  try {
    return { seccion, id: id ? decodeURIComponent(id) : null, ...(/^\d{1,9}$/.test(red ?? '') && { red: Number(red) }) };
  } catch {
    return { seccion, id: null };
  }
}

// El tamaño de una imagen achicada para que su lado mayor no pase de `lado`.
export function medidas(ancho, alto, lado) {
  const k = Math.min(1, lado / Math.max(ancho, alto));
  return [Math.max(1, Math.round(ancho * k)), Math.max(1, Math.round(alto * k))];
}

// Los pasos de un alta, en orden: cada uno hecho, haciendo, el que sigue o el que falta.
const PASOS_ALTA = [['datos', 'Datos del contrato'], ['ont', 'Autorizar la ONT'], ['mac', 'MAC de la WAN'], ['servidor', 'Actualizar el servidor']];
export const FALTA_ALTA = { datos: 'Faltan datos en Wispro', ont: 'Falta autorizar la ONT', mac: 'Falta la MAC', servidor: 'Falta actualizar el servidor' };
export function pasosAlta(a) {
  const actual = a.haciendo ?? a.paso;
  const va = actual === 'listo' ? PASOS_ALTA.length : PASOS_ALTA.findIndex(([p]) => p === actual);
  const detalles = {
    datos: a.faltan.length ? `Falta en Wispro: ${a.faltan.join(', ')}.` : null,
    ont: a.ont ? [a.ont.serie, a.ont.interfaz && `PON ${a.ont.interfaz}${a.ont.numero ? `:${a.ont.numero}` : ''}`].filter(Boolean).join(' · ')
      : a.haciendo === 'ont' ? 'Puede tardar un minuto.' : null,
    mac: a.mac ?? (a.haciendo === 'mac' ? 'Se lee de la OLT cuando la ONT levanta. Puede tardar un par de minutos.' : null),
    servidor: va > 3 && a.ip ? `IP reservada: ${a.ip}` : a.haciendo === 'servidor' ? 'Aplicando los cambios en el MikroTik.' : null,
  };
  return PASOS_ALTA.map(([p, titulo], i) => ({ titulo, detalle: detalles[p],
    estado: i < va ? 'hecho' : i > va ? 'falta' : a.haciendo ? 'haciendo' : 'sigue' }));
}
