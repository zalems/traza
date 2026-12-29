// La app de los técnicos: órdenes, reclamos, clientes y caídas, para mirar desde el teléfono.
// Lee /api/tecnicos/… y /api/olt/caidas; escribe lo de una orden o un reclamo
// (trabajo.js), el contrato de un interesado (contrato.js), las altas (altas.js) y el WiFi (wifi.js).
import { duracion, filtrar, ordenar } from '../js/caidas.js';
import { detalleCaida } from '../js/causas.js';
import { comoLlegar, datosCliente as filasCliente, datosOrden, datosReclamo, deTecnico, fecha, leerRuta, porDia, ruta, senal, telefono,
  FALTA_ALTA, textoEstado, tipoOrden, whatsapp } from './agenda.js';
import { armarAlta } from './altas.js';
import { armarContrato } from './contrato.js';
import { armarTrabajo } from './trabajo.js';
import { armarWifi } from './wifi.js';

const $ = (id) => document.getElementById(id);
const TITULOS = { ordenes: 'Órdenes', reclamos: 'Reclamos', clientes: 'Clientes', caidas: 'Caídas', altas: 'Altas', cargar: 'Cliente y contrato' };
const REFRESCO_MS = 60000;
const LIMITE_MS = 45000;

const guardado = (k) => { try { return localStorage.getItem(`tecnicos.${k}`) ?? ''; } catch { return ''; } };
const guardar = (k, v) => { try { localStorage.setItem(`tecnicos.${k}`, v); } catch { /* sin almacenamiento */ } };

const olvidar = (k) => { try { localStorage.removeItem(`tecnicos.${k}`); } catch { /* sin almacenamiento */ } };

const estado = { seccion: 'ordenes', id: null, fichas: new Map(), cerradas: new Map(), cierres: new Map(), mensaje: '', red: null, quien: guardado('quien'), agenda: null, caidas: null, altas: null, conOnt: null, clientes: null,
  fallas: {}, cargando: 0, pedido: 0 };

async function leer(ruta, opciones = {}) {
  let res;
  try {
    res = await fetch(ruta, { ...opciones, cache: 'no-store', signal: AbortSignal.timeout(LIMITE_MS) });
  } catch {
    throw new Error('Sin conexión con el servidor. Revisá la señal y probá de nuevo.');
  }
  if (res.status === 401) {
    location.replace(`/login.html?volver=/app/${location.hash}`);
    return new Promise(() => {});
  }
  const data = await res.json().catch(() => null);
  if (!res.ok || !data) throw new Error(data?.error ?? `El servidor respondió ${res.status}.`);
  return data;
}

// Todo texto que viene del servidor entra como texto, nunca como HTML.
function el(tag, props = {}, ...hijos) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) if (v !== null && v !== undefined) n.setAttribute(k, v);
  n.append(...hijos.filter((h) => h !== null && h !== undefined && h !== false && h !== ''));
  return n;
}
const linea = (partes) => partes.filter(Boolean).join(' · ');

function acciones(c) {
  if (!c) return null;
  const tel = telefono(c.telefono);
  const wa = whatsapp(c.telefono);
  const ir = comoLlegar(c.ubicacion);
  const afuera = { target: '_blank', rel: 'noopener' };
  const lista = [
    tel && el('a', { href: `tel:${tel}` }, 'Llamar'),
    wa && el('a', { href: `https://wa.me/${wa}`, ...afuera }, 'WhatsApp'),
    ir && el('a', { href: ir, ...afuera }, 'Cómo llegar'),
  ].filter(Boolean);
  return lista.length ? el('div', { class: 'acciones' }, ...lista) : null;
}

function datosCliente(c) {
  if (!c) return [el('p', { class: 'gris' }, 'Sin cliente vinculado en Wispro.')];
  const s = senal(c.ont, detalleCaida);
  return [
    c.prospecto && el('p', { class: 'gris' }, 'Cliente nuevo, todavía sin contrato'),
    c.direccion && el('p', {}, c.direccion),
    el('p', { class: 'gris' }, linea([c.nap, c.puerto && `puerto ${c.puerto}`, c.ont?.interfaz && `PON ${c.ont.interfaz}`,
      c.contratos > 1 && `tiene ${c.contratos} contratos: buscalo en Clientes`])),
    s && el('p', { class: `senal ${s.nivel}` }, s.texto),
  ].filter((n) => n && n.textContent);
}

// El título de una tarjeta: el enlace ocupa la tarjeta entera (.abrir::after).
const titulo = (texto, seccion, id) => el('h3', {}, id === null || id === undefined ? texto : el('a', { class: 'abrir', href: ruta(seccion, id) }, texto));
const verTodo = () => el('p', { class: 'ver', 'aria-hidden': 'true' }, 'Ver todo');
const idCaida = (c) => c.sn ?? `${c.interfaz}:${c.ont_id}`;
const nombreDe = (c) => (c ? linea([c.nombre || 'Sin nombre', c.contrato && `#${c.contrato}`]) : null);

function tarjetaOrden(o) {
  return el('article', {},
    el('div', { class: 'arriba' }, el('strong', {}, linea([fecha(o.inicio), tipoOrden(o.tipo)])),
      el('span', {}, linea([o.numero && `Orden ${o.numero}`, o.estado === 'to_reschedule' && textoEstado(o.estado)]))),
    titulo(nombreDe(o.cliente) ?? tipoOrden(o.tipo), 'ordenes', o.id),
    ...datosCliente(o.cliente),
    altaHecha(o) && el('p', { class: 'hecha' }, 'Alta hecha: falta cerrar la orden'),
    o.descripcion && el('p', { class: 'texto' }, o.descripcion),
    el('p', { class: 'gris' }, linea([o.tecnico ?? 'Sin asignar', o.reclamo && `del reclamo ${o.reclamo}`])),
    verTodo(),
    acciones(o.cliente));
}

function tarjetaReclamo(r) {
  return el('article', {},
    el('div', { class: 'arriba' }, el('strong', {}, `Reclamo ${r.numero ?? ''}`), el('span', {}, linea([textoEstado(r.estado), fecha(r.creado)]))),
    titulo(r.titulo ?? 'Sin título', 'reclamos', r.id),
    r.cliente && el('p', {}, nombreDe(r.cliente)),
    ...datosCliente(r.cliente),
    r.descripcion && el('p', { class: 'texto' }, r.descripcion),
    el('p', { class: 'gris' }, r.tecnico ?? 'Sin asignar'),
    verTodo(),
    acciones(r.cliente));
}

function tarjetaCliente(c) {
  return el('article', {},
    titulo(nombreDe(c), 'clientes', c.contrato),
    c.estado && el('p', { class: 'gris' }, `Servicio: ${textoEstado(c.estado)}`),
    ...datosCliente(c),
    c.sn && el('p', { class: 'gris' }, `ONT ${c.sn}`),
    c.contrato && verTodo(),
    acciones(c));
}

function tarjetaAlta(a) {
  return el('article', {},
    el('div', { class: 'arriba' }, el('strong', {}, FALTA_ALTA[a.paso] ?? '')),
    titulo(nombreDe(a), 'altas', a.contrato),
    a.direccion && el('p', {}, a.direccion),
    verTodo());
}

// Arriba de las órdenes: dar un alta nueva y las que falta terminar, para quien las puede dar.
const nuevaAlta = () => el('div', { class: 'acciones' }, el('a', { class: 'primario', href: '#cargar/nueva' }, 'Nueva alta'));
function altasPendientes() {
  if (!estado.altas?.habilitado) return null;
  const n = estado.altas.altas.filter((a) => !a.vieja).length;
  return el('article', {}, el('h3', {}, 'Altas'), el('div', { class: 'acciones' }, el('a', { class: 'primario', href: '#cargar/nueva' }, 'Nueva alta'),
    estado.altas.altas.length > 0 && el('a', { href: '#altas' }, `Altas pendientes (${n})`)));
}
// De la orden al alta: si ya está dada se puede volver igual (la caja NAP, el WiFi).
function alAlta({ id, tipo, cliente: c }) {
  if (!estado.altas?.habilitado || !c) return null;
  if (c.prospecto) return tipo === 'installation' ? enlace('cargar', id, 'Cargar cliente y contrato') : null;
  if (!c.contrato) return null;
  if (estado.altas.altas.some((a) => a.contrato === c.contrato)) return enlace('altas', c.contrato, 'Dar el alta');
  return tipo === 'installation' ? enlace('altas', c.contrato, 'Ver el alta y el WiFi') : null;
}
// Un alta con todo listo cuya orden sigue abierta en Wispro: se cierra con un toque.
const altaHecha = ({ tipo, cliente: c }) => Boolean(tipo === 'installation' && c?.contrato && c.sn && estado.altas?.habilitado
  && !estado.altas.altas.some((a) => a.contrato === c.contrato));
function cierreAlta(o, conNotas) {
  const c = o.cliente;
  const cierre = estado.cierres.get(o.id);
  const b = el('button', { type: 'button', class: 'primario' }, cierre?.ocupado ? 'Cerrando en Wispro…' : `Terminar y cerrar la orden ${o.numero ?? ''}`.trim());
  b.disabled = Boolean(cierre?.ocupado);
  b.addEventListener('click', async () => {
    estado.cierres.set(o.id, { ocupado: true });
    dibujar();
    try {
      const { avisos } = await leer('/api/tecnicos/terminar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ red: estado.red, orden: o.id, resultado: 'success',
        texto: `Alta hecha. ${linea([`Contrato #${c.contrato}`, c.sn && `ONT ${c.sn}`, c.ip && `IP ${c.ip}`, c.nap && `caja ${c.nap}`])}`,
        tecnico: estado.quien && estado.quien !== 'ninguno' ? estado.quien : o.tecnico_id ?? null }) });
      estado.cierres.delete(o.id);
      cerrada({ id: o.id, que: 'orden', numero: o.numero }, avisos);
    } catch (err) {
      estado.cierres.set(o.id, { falla: err.message });
      dibujar();
    }
  });
  return el('article', { class: 'cierre-alta' }, el('h3', {}, 'El alta está hecha'),
    el('p', { class: 'gris' }, 'La orden sigue abierta en Wispro hasta que se cierre. Después no se puede volver a abrir desde la app.'),
    !c.nap && el('p', { class: 'gris' }, 'Todavía no tiene la caja NAP cargada.'),
    cierre?.falla && el('p', { class: 'aviso', role: 'alert' }, cierre.falla),
    el('div', { class: 'acciones' }, b, conNotas && enlace('ordenes', o.id, 'Agregar notas o fotos')));
}
// Y del alta terminada a su orden.
function dibujarCierre() {
  const { seccion, id, conOnt, agenda } = estado;
  const o = seccion === 'altas' && conOnt !== null && conOnt === Number(id)
    && agenda?.ordenes.find((x) => x.tipo === 'installation' && x.cliente?.contrato === conOnt);
  $('su-orden').hidden = !o;
  $('su-orden').replaceChildren(...(o ? [cierreAlta(o, true)] : []));
}

function tarjetaCaida(c) {
  return el('article', {},
    el('div', { class: 'arriba' }, el('strong', { class: 'caida' }, detalleCaida(c)),
      el('span', {}, c.inicio ? `hace ${duracion((Date.now() - Date.parse(c.inicio)) / 1000)}` : '')),
    titulo(linea([c.nombre, c.contrato && `#${c.contrato}`]), 'caidas', idCaida(c)),
    c.direccion && el('p', {}, c.direccion),
    el('p', { class: 'gris' }, linea([c.nap, `PON ${c.interfaz ?? '?'}:${c.ont_id ?? '?'}`, c.cortes_24h > 1 && `${c.cortes_24h} cortes en 24 h`])),
    verTodo());
}

// ---- lo que se abrió, con todo

const ficha = (encabezado, filas, ...mas) => el('article', {}, el('h3', {}, encabezado),
  el('dl', {}, ...filas.flatMap(([n, v, clase]) => [el('dt', {}, n), el('dd', { class: clase }, v)])), ...mas);
const enlace = (seccion, id, texto) => el('a', { class: 'enlace', href: ruta(seccion, id) }, texto);
const texto = (t) => t && el('article', {}, el('h3', {}, 'Descripción'), el('p', { class: 'texto' }, t));
const fichaCliente = (c) => (c ? ficha(c.nombre || 'Sin nombre', filasCliente(c, detalleCaida), acciones(c))
  : el('p', { class: 'aviso' }, 'Sin cliente vinculado en Wispro.'));

// La ficha de un contrato que no está en pantalla: se pide una vez y se guarda un minuto.
function fichaDe(contrato) {
  const clave = `${estado.red}/${contrato}`;
  const hay = estado.fichas.get(clave);
  if (!hay || Date.now() - hay.cuando > REFRESCO_MS) {
    const pedida = { cuando: Date.now(), cliente: hay?.cliente, falla: null };
    estado.fichas.set(clave, pedida);
    leer(`/api/tecnicos/clientes?red=${estado.red}&q=${encodeURIComponent(`#${contrato}`)}`)
      .then((d) => { pedida.cliente = d.clientes.find((c) => String(c.contrato) === String(contrato)) ?? null; },
        (err) => { pedida.falla = err.message; })
      .finally(dibujar);
    return pedida;
  }
  return hay;
}

function fichaPorContrato(contrato) {
  const { cliente, falla } = fichaDe(contrato);
  if (cliente) return fichaCliente(cliente);
  if (falla) return el('p', { class: 'aviso', role: 'status' }, falla);
  return vacio(cliente === null ? `No encontré el contrato #${contrato}.` : 'Leyendo la ficha…');
}

function detalle() {
  const { seccion, id } = estado;
  if (estado.red === null) return [];
  if (seccion === 'altas' || seccion === 'cargar') return []; // van aparte, en altas.js y contrato.js
  if (seccion === 'clientes') return [fichaPorContrato(id)];
  const de = seccion === 'caidas' ? 'caidas' : 'agenda';
  if (!estado[de]) return estado.fallas[de] ? [] : [vacio('Leyendo…')];
  if (seccion === 'caidas') {
    const c = (estado.caidas.ahora ?? []).find((x) => idCaida(x) === id);
    if (!c) return [vacio('Este cliente ya no está entre los caídos.')];
    const filas = [['Causa', detalleCaida(c), 'caida'], c.inicio && ['Desde', `${fecha(c.inicio)}, hace ${duracion((Date.now() - Date.parse(c.inicio)) / 1000)}`],
      c.cortes_24h > 1 && ['Cortes en 24 h', String(c.cortes_24h)], ['Puerto PON', `${c.interfaz ?? '?'}:${c.ont_id ?? '?'}`],
      c.nap && ['Caja NAP', c.nap], c.sn && ['ONT', c.sn], !c.contrato && c.direccion && ['Dirección', c.direccion]].filter(Boolean);
    return [ficha('Caída', filas), c.contrato ? fichaPorContrato(c.contrato) : vacio('Esta ONT no tiene un contrato en Wispro.')];
  }
  const { ordenes, reclamos } = estado.agenda;
  if (seccion === 'ordenes') {
    const o = ordenes.find((x) => String(x.id) === id);
    if (!o) return [vacio('Esta orden ya no está entre las pendientes.')];
    const r = o.reclamo && reclamos.find((x) => x.numero === o.reclamo);
    return [fichaCliente(o.cliente), o.cliente?.vinculado === false && el('p', { class: 'gris' },
      `Wispro no tiene vinculado el contrato #${o.cliente.contrato} con esta orden: la app lo vincula al cerrarla como resuelta.`), alAlta(o), altaHecha(o) && cierreAlta(o), texto(o.descripcion),
      ficha('Orden', datosOrden(o), r ? enlace('reclamos', r.id, `Ver el reclamo ${r.numero}`) : o.reclamo && el('p', { class: 'gris' }, `Del reclamo ${o.reclamo}`))];
  }
  const r = reclamos.find((x) => String(x.id) === id);
  if (!r) return [vacio('Este reclamo ya no está entre los abiertos.')];
  return [el('h2', {}, r.titulo ?? 'Sin título'), fichaCliente(r.cliente), texto(r.descripcion),
    ficha('Reclamo', datosReclamo(r), ...ordenes.filter((o) => r.numero && o.reclamo === r.numero).map((o) => enlace('ordenes', o.id, `Ver la orden ${o.numero}`)))];
}

function tituloDetalle() {
  const { seccion, id, agenda } = estado;
  if (seccion === 'altas') return `Alta #${id}`;
  if (seccion === 'cargar') return id === 'nueva' ? 'Nueva alta' : TITULOS.cargar;
  if (seccion === 'clientes') return `Cliente #${id}`;
  if (seccion === 'caidas') return 'Caída';
  const x = agenda?.[seccion].find((y) => String(y.id) === id);
  return linea([`${seccion === 'ordenes' ? 'Orden' : 'Reclamo'} ${x?.numero ?? ''}`.trim()]);
}

const vacio = (texto) => el('p', { class: 'vacio' }, texto);

function cuerpo() {
  const a = estado.agenda;
  if (estado.seccion === 'clientes') {
    if (!estado.clientes) return [vacio('Escribí un nombre, un número de contrato, una calle, una NAP o la serie de la ONT.')];
    const { clientes, mas } = estado.clientes;
    return [...clientes.map(tarjetaCliente), clientes.length ? null : vacio('No encontré ningún cliente con eso.'),
      mas ? vacio('Hay más: escribí algo más preciso.') : null];
  }
  if (estado.seccion === 'caidas') {
    if (!estado.caidas) return estado.fallas.caidas ? [] : [vacio('Leyendo las caídas…')];
    const lista = ordenar(filtrar(estado.caidas.ahora ?? []));
    return lista.length ? lista.map(tarjetaCaida) : [vacio('No hay clientes caídos ahora.')];
  }
  if (estado.seccion === 'altas') {
    if (!estado.altas) return estado.fallas.altas ? [] : [vacio('Leyendo Wispro…')];
    if (!estado.altas.habilitado) return [vacio('Las altas desde la app están en prueba: por ahora las da quien administra.')];
    const nuevas = estado.altas.altas.filter((a) => !a.vieja);
    const viejas = estado.altas.altas.filter((a) => a.vieja);
    return [nuevaAlta(), ...(nuevas.length ? nuevas.map(tarjetaAlta) : [vacio('No hay altas pendientes.')]),
      ...(viejas.length ? [el('h2', {}, `Contratos viejos sin ONT (${viejas.length})`), ...viejas.map(tarjetaAlta)] : [])];
  }
  if (estado.seccion === 'cargar') return [vacio('Se carga desde la orden de instalación o con «Nueva alta».')];
  if (!a) return estado.fallas.agenda ? [] : [vacio('Leyendo Wispro…')];
  if (!a.configurada.wispro) return [vacio('Esta red no está conectada con Wispro.')];
  const mios = deTecnico(a[estado.seccion], estado.quien);
  const altas = estado.seccion === 'ordenes' ? altasPendientes() : null;
  if (!mios.length) return [altas, vacio(estado.seccion === 'ordenes' ? 'No hay órdenes pendientes.' : 'No hay reclamos abiertos.')];
  if (estado.seccion === 'reclamos') return mios.map(tarjetaReclamo);
  return [altas, ...porDia(mios).flatMap((g) => [el('h2', {}, `${g.titulo} (${g.ordenes.length})`), ...g.ordenes.map(tarjetaOrden)])];
}

function avisos() {
  const de = { ordenes: 'agenda', reclamos: 'agenda', clientes: 'clientes', caidas: 'caidas', altas: 'altas' }[estado.seccion];
  if (['altas', 'cargar'].includes(estado.seccion) && estado.id !== null) return [];
  return [estado.fallas[de], ...(estado[de]?.errores ?? [])].filter(Boolean).map((t) => el('p', { class: 'aviso', role: 'status' }, t));
}

// La orden o el reclamo que se ve, para completarlo; si ya no está abierto, solo se muestra lo que tiene cargado.
function loAbierto() {
  const { seccion, id, red, agenda } = estado;
  if (!['ordenes', 'reclamos'].includes(seccion) || id === null || red === null || !agenda) return null;
  const x = agenda[seccion].find((y) => String(y.id) === id);
  return { que: seccion === 'ordenes' ? 'orden' : 'reclamo', id, red, abierta: Boolean(x), numero: x?.numero, tecnico: x?.tecnico_id, reclamo: x?.reclamo };
}
function cerrada(o, avisos) {
  estado.cerradas.set(o.id, Date.now());
  sinCerradas();
  estado.mensaje = o.que === 'reclamo' ? `Reclamo ${o.numero ?? ''} cerrado.`
    : `Orden ${o.numero ?? ''} cerrada.${o.reclamo ? ` El reclamo ${o.reclamo} sigue en Reclamos hasta que se cierre.` : ''}`;
  if (avisos?.length) estado.mensaje = avisos.join(' ');
  setTimeout(() => { estado.mensaje = ''; dibujar(); }, 15000);
  if (o.que === 'orden' && estado.seccion === 'altas') location.hash = 'ordenes';
  else volver();
  cargar(true);
}
const mostrarTrabajo = armarTrabajo({
  pedir: leer, el,
  borrador: { leer: (id) => guardado(`borrador.${id}`), guardar: (id, t) => (t ? guardar(`borrador.${id}`, t) : olvidar(`borrador.${id}`)) },
  firma: (o) => (estado.quien && estado.quien !== 'ninguno' ? estado.quien : o.tecnico ?? null),
  alCerrar: cerrada,
  alAnotar: () => cargar(true),
});
const mostrarAlta = armarAlta({ pedir: leer, el, fichaCliente, alCambiar: () => cargar(),
  alVer: (contrato, paso) => { estado.conOnt = paso === 'listo' ? contrato : null; estado.conWifi = paso === 'datos' ? null : contrato; mostrarWifi(loDelWifi()); dibujarCierre(); } });
const mostrarWifi = armarWifi({ pedir: leer, el });
const mostrarContrato = armarContrato({ pedir: leer, el, alCargar: () => cargar(true) });
const loDelContrato = () => (estado.seccion === 'cargar' && estado.id !== null && estado.red !== null ? { red: estado.red, orden: estado.id === 'nueva' ? null : estado.id } : null);
const loDelAlta = () => (estado.seccion === 'altas' && /^\d{1,9}$/.test(estado.id ?? '') && estado.red !== null ? { red: estado.red, contrato: Number(estado.id) } : null);
// El WiFi se pide durante el alta y se cambia desde la ficha de un cliente, para quien da las altas.
const loDelWifi = () => {
  const { seccion, id, red } = estado;
  if (red === null || !/^\d{1,9}$/.test(id ?? '') || !estado.altas?.habilitado) return null;
  return seccion === 'clientes' || (seccion === 'altas' && estado.conWifi === Number(id)) ? { red, contrato: Number(id), alta: seccion === 'altas' } : null;
};
// Una lectura que venía de antes del cierre todavía puede traerla. Pasados dos minutos, si está es que se reabrió.
const sinCerradas = () => {
  for (const s of estado.agenda ? ['ordenes', 'reclamos'] : []) estado.agenda[s] = estado.agenda[s].filter((x) => !(Date.now() - estado.cerradas.get(x.id) < 120000));
};

function dibujar() {
  const abierto = estado.id !== null;
  $('titulo').textContent = abierto ? tituloDetalle() : TITULOS[estado.seccion];
  $('volver').hidden = !abierto && !['altas', 'cargar'].includes(estado.seccion);
  $('buscar').hidden = abierto || estado.seccion !== 'clientes';
  $('quien').hidden = !['ordenes', 'reclamos'].includes(estado.seccion);
  $('filtros').hidden = abierto || ($('quien').hidden && $('red').hidden);
  $('actualizar').hidden = !abierto && estado.seccion === 'clientes';
  $('actualizar').disabled = estado.cargando > 0;
  $('actualizar').textContent = estado.cargando > 0 ? 'Leyendo…' : 'Actualizar';
  const cuantos = { ordenes: estado.agenda && deTecnico(estado.agenda.ordenes, estado.quien).length,
    reclamos: estado.agenda && deTecnico(estado.agenda.reclamos, estado.quien).length,
    caidas: estado.caidas?.cuentas?.ahora };
  for (const b of document.querySelectorAll('nav button')) {
    if (b.dataset.ir === (['altas', 'cargar'].includes(estado.seccion) ? 'ordenes' : estado.seccion)) b.setAttribute('aria-current', 'page');
    else b.removeAttribute('aria-current');
    const n = b.querySelector('b');
    if (n) n.textContent = cuantos[b.dataset.ir] ?? '';
  }
  mostrarTrabajo(loAbierto());
  mostrarContrato(loDelContrato());
  mostrarAlta(loDelAlta());
  mostrarWifi(loDelWifi());
  dibujarCierre();
  $('lista').replaceChildren(...(estado.mensaje && !abierto ? [el('p', { class: 'aviso bueno', role: 'status' }, estado.mensaje)] : []), ...avisos(), ...(abierto ? detalle() : cuerpo()).filter(Boolean));
}

function llenarQuien() {
  const empleados = estado.agenda?.empleados ?? [];
  // Si la lista no llegó, lo elegido se respeta.
  if (empleados.length && estado.quien && estado.quien !== 'ninguno' && !empleados.some((e) => e.id === estado.quien)) estado.quien = '';
  const opciones = [['', 'Todos los técnicos'], ...empleados.map((e) => [e.id, e.nombre]), ['ninguno', 'Sin asignar']];
  if (estado.quien && !opciones.some(([v]) => v === estado.quien)) opciones.push([estado.quien, 'El elegido antes']);
  $('quien').replaceChildren(...opciones.map(([v, t]) => el('option', { value: v }, t)));
  $('quien').value = estado.quien;
}

async function cargar(refrescar = false) {
  if (estado.red === null || estado.cargando) return;
  const red = estado.red;
  const una = async (clave, ruta) => {
    try {
      const data = await leer(ruta);
      if (red !== estado.red) return; // cambió de red mientras se leía
      estado[clave] = data;
      delete estado.fallas[clave];
    } catch (err) {
      if (red === estado.red) estado.fallas[clave] = err.message;
    }
    if (clave === 'agenda') {
      sinCerradas();
      llenarQuien();
    }
    dibujar();
  };
  estado.cargando += 1;
  dibujar();
  await Promise.all([una('agenda', `/api/tecnicos/agenda?red=${red}${refrescar ? '&refrescar=1' : ''}`),
    una('caidas', `/api/olt/caidas?red=${red}`), una('altas', `/api/tecnicos/altas?red=${red}${refrescar ? '&refrescar=1' : ''}`)]);
  estado.cargando -= 1;
  dibujar();
  if (red !== estado.red) cargar();
}

async function buscar() {
  const texto = $('texto').value.trim();
  const pedido = ++estado.pedido;
  delete estado.fallas.clientes;
  if (texto.replace(/[^\p{L}\p{N}]/gu, '').length < 2) {
    estado.clientes = null;
    dibujar();
    return;
  }
  try {
    const data = await leer(`/api/tecnicos/clientes?red=${estado.red}&q=${encodeURIComponent(texto)}`);
    if (pedido === estado.pedido) estado.clientes = data;
  } catch (err) {
    if (pedido === estado.pedido) estado.fallas.clientes = err.message;
  }
  if (pedido === estado.pedido) dibujar();
}

// Las pantallas por las que se pasó, para que Volver (y el atrás del teléfono) lleven a la
// anterior y la lista quede donde estaba.
const camino = [];
const alturas = new Map();
let altura = 0;
addEventListener('scroll', () => { altura = scrollY; }, { passive: true });
if ('scrollRestoration' in history) history.scrollRestoration = 'manual';

function ir() {
  const aca = location.hash || '#ordenes';
  if (camino.length) alturas.set(camino.at(-1), altura);
  const vuelve = camino.at(-2) === aca;
  if (vuelve) camino.pop();
  else if (camino.at(-1) !== aca) camino.push(aca);
  const { seccion, id, red } = leerRuta(aca);
  Object.assign(estado, { seccion, id });
  if (red && estado.red !== null && red !== estado.red) elegirRed(red);
  dibujar();
  scrollTo(0, vuelve ? alturas.get(aca) ?? 0 : 0);
}

for (const b of document.querySelectorAll('nav button')) b.addEventListener('click', () => { location.hash = b.dataset.ir; });
addEventListener('hashchange', ir);
function volver() {
  if (camino.length > 1) history.back();
  else location.replace(`#${estado.seccion === 'cargar' || (estado.seccion === 'altas' && estado.id === null) ? 'ordenes' : estado.seccion}`);
}
$('volver').addEventListener('click', volver);
$('actualizar').addEventListener('click', () => {
  for (const f of estado.fichas.values()) f.cuando = 0;
  mostrarContrato(loDelContrato(), true);
  mostrarAlta(loDelAlta(), true);
  mostrarWifi(loDelWifi(), true);
  cargar(true);
});
$('quien').addEventListener('change', () => { estado.quien = $('quien').value; guardar('quien', estado.quien); dibujar(); });
function elegirRed(red) {
  if (![...$('red').options].some((o) => o.value === String(red))) return; // no la puede ver
  $('red').value = red;
  estado.red = red;
  guardar('red', estado.red);
  Object.assign(estado, { agenda: null, caidas: null, altas: null, clientes: null, fallas: {} });
  estado.fichas.clear();
  $('texto').value = '';
  dibujar();
  cargar();
}
$('red').addEventListener('change', () => elegirRed(Number($('red').value)));
let espera;
$('texto').addEventListener('input', () => { clearTimeout(espera); espera = setTimeout(buscar, 350); });
$('buscar').addEventListener('submit', (e) => { e.preventDefault(); clearTimeout(espera); buscar(); $('texto').blur(); });
setInterval(() => { if (document.visibilityState === 'visible') cargar(); }, REFRESCO_MS);
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') cargar(); });

async function empezar() {
  llenarQuien();
  ir();
  try {
    const { redes } = await leer('/api/redes');
    if (!redes.length) {
      $('lista').replaceChildren(vacio('Tu usuario todavía no tiene ninguna red asignada. Pedísela a quien administra traza.'));
      return;
    }
    $('red').replaceChildren(...redes.map((r) => el('option', { value: r.id }, r.nombre)));
    $('red').hidden = redes.length < 2;
    const pedida = leerRuta(location.hash).red;
    estado.red = (redes.find((r) => r.id === pedida) ?? redes.find((r) => String(r.id) === guardado('red')) ?? redes[0]).id;
    $('red').value = estado.red;
    await cargar();
  } catch (err) {
    $('lista').replaceChildren(el('p', { class: 'aviso', role: 'alert' }, err.message),
      Object.assign(el('button', { type: 'button' }, 'Probar de nuevo'), { onclick: empezar }));
  }
}

// La app queda abierta días enteros en el teléfono: si se instaló otra versión, ofrece cargarla.
const ARCHIVOS = ['app.js', 'agenda.js', 'altas.js', 'contrato.js', 'trabajo.js', 'wifi.js', 'app.css', 'index.html'];
const marcas = () => Promise.all(ARCHIVOS.map((a) => fetch(a, { method: 'HEAD', cache: 'no-store' }).then((r) => (r.ok && !r.redirected ? r.headers.get('ETag') : null))))
  .then((m) => (m.every(Boolean) ? m.join() : null)).catch(() => null);
let version = null;
let miradaVersion = 0;
async function mirarVersion() {
  if (Date.now() - miradaVersion < 5 * REFRESCO_MS) return;
  miradaVersion = Date.now();
  const ahora = await marcas();
  version ??= ahora;
  $('version').hidden = !ahora || ahora === version;
}
$('version').addEventListener('click', () => location.reload());
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') mirarVersion(); });
setInterval(mirarVersion, 5 * REFRESCO_MS);
mirarVersion();
empezar();
