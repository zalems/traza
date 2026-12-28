// La app de los técnicos: órdenes, reclamos, clientes y caídas, para mirar desde el teléfono.
// No escribe nada: lee /api/tecnicos/… y /api/olt/caidas.
import { duracion, filtrar, ordenar } from '../js/caidas.js';
import { detalleCaida } from '../js/causas.js';
import { comoLlegar, deTecnico, fecha, porDia, senal, telefono, textoEstado, tipoOrden, whatsapp } from './agenda.js';

const $ = (id) => document.getElementById(id);
const TITULOS = { ordenes: 'Órdenes', reclamos: 'Reclamos', clientes: 'Clientes', caidas: 'Caídas' };
const REFRESCO_MS = 60000;
const LIMITE_MS = 45000;

const guardado = (k) => { try { return localStorage.getItem(`tecnicos.${k}`) ?? ''; } catch { return ''; } };
const guardar = (k, v) => { try { localStorage.setItem(`tecnicos.${k}`, v); } catch { /* sin almacenamiento */ } };

const estado = { seccion: 'ordenes', red: null, quien: guardado('quien'), agenda: null, caidas: null, clientes: null,
  fallas: {}, cargando: 0, pedido: 0 };

async function leer(ruta) {
  let res;
  try {
    res = await fetch(ruta, { cache: 'no-store', signal: AbortSignal.timeout(LIMITE_MS) });
  } catch {
    throw new Error('Sin conexión con el servidor. Revisá la señal y probá de nuevo.');
  }
  if (res.status === 401) {
    location.replace('/login.html?volver=/app/');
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
  n.append(...hijos.filter((h) => h !== null && h !== undefined && h !== ''));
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

const nombreDe = (c) => (c ? linea([c.nombre || 'Sin nombre', c.contrato && `#${c.contrato}`]) : null);

function tarjetaOrden(o) {
  return el('article', {},
    el('div', { class: 'arriba' }, el('strong', {}, linea([fecha(o.inicio), tipoOrden(o.tipo)])),
      el('span', {}, linea([o.numero && `Orden ${o.numero}`, o.estado === 'to_reschedule' && textoEstado(o.estado)]))),
    el('h3', {}, nombreDe(o.cliente) ?? tipoOrden(o.tipo)),
    ...datosCliente(o.cliente),
    o.descripcion && el('p', { class: 'texto' }, o.descripcion),
    el('p', { class: 'gris' }, linea([o.tecnico ?? 'Sin asignar', o.reclamo && `del reclamo ${o.reclamo}`])),
    acciones(o.cliente));
}

function tarjetaReclamo(r) {
  return el('article', {},
    el('div', { class: 'arriba' }, el('strong', {}, `Reclamo ${r.numero ?? ''}`), el('span', {}, linea([textoEstado(r.estado), fecha(r.creado)]))),
    el('h3', {}, r.titulo ?? 'Sin título'),
    r.cliente && el('p', {}, nombreDe(r.cliente)),
    ...datosCliente(r.cliente),
    r.descripcion && el('p', { class: 'texto' }, r.descripcion),
    el('p', { class: 'gris' }, r.tecnico ?? 'Sin asignar'),
    acciones(r.cliente));
}

function tarjetaCliente(c) {
  return el('article', {},
    el('h3', {}, nombreDe(c)),
    c.estado && el('p', { class: 'gris' }, `Servicio: ${textoEstado(c.estado)}`),
    ...datosCliente(c),
    c.sn && el('p', { class: 'gris' }, `ONT ${c.sn}`),
    acciones(c));
}

function tarjetaCaida(c) {
  return el('article', {},
    el('div', { class: 'arriba' }, el('strong', { class: 'caida' }, detalleCaida(c)),
      el('span', {}, c.inicio ? `hace ${duracion((Date.now() - Date.parse(c.inicio)) / 1000)}` : '')),
    el('h3', {}, linea([c.nombre, c.contrato && `#${c.contrato}`])),
    c.direccion && el('p', {}, c.direccion),
    el('p', { class: 'gris' }, linea([c.nap, `PON ${c.interfaz ?? '?'}:${c.ont_id ?? '?'}`, c.cortes_24h > 1 && `${c.cortes_24h} cortes en 24 h`])));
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
  if (!a) return estado.fallas.agenda ? [] : [vacio('Leyendo Wispro…')];
  if (!a.configurada.wispro) return [vacio('Esta red no está conectada con Wispro.')];
  const mios = deTecnico(a[estado.seccion], estado.quien);
  if (!mios.length) return [vacio(estado.seccion === 'ordenes' ? 'No hay órdenes pendientes.' : 'No hay reclamos abiertos.')];
  if (estado.seccion === 'reclamos') return mios.map(tarjetaReclamo);
  return porDia(mios).flatMap((g) => [el('h2', {}, `${g.titulo} (${g.ordenes.length})`), ...g.ordenes.map(tarjetaOrden)]);
}

function avisos() {
  const de = { ordenes: 'agenda', reclamos: 'agenda', clientes: 'clientes', caidas: 'caidas' }[estado.seccion];
  return [estado.fallas[de], ...(estado[de]?.errores ?? [])].filter(Boolean).map((t) => el('p', { class: 'aviso', role: 'status' }, t));
}

function dibujar() {
  $('titulo').textContent = TITULOS[estado.seccion];
  $('buscar').hidden = estado.seccion !== 'clientes';
  $('quien').hidden = !['ordenes', 'reclamos'].includes(estado.seccion);
  $('filtros').hidden = $('quien').hidden && $('red').hidden;
  $('actualizar').hidden = estado.seccion === 'clientes';
  $('actualizar').disabled = estado.cargando > 0;
  $('actualizar').textContent = estado.cargando > 0 ? 'Leyendo…' : 'Actualizar';
  const cuantos = { ordenes: estado.agenda && deTecnico(estado.agenda.ordenes, estado.quien).length,
    reclamos: estado.agenda && deTecnico(estado.agenda.reclamos, estado.quien).length,
    caidas: estado.caidas?.cuentas?.ahora };
  for (const b of document.querySelectorAll('nav button')) {
    if (b.dataset.ir === estado.seccion) b.setAttribute('aria-current', 'page');
    else b.removeAttribute('aria-current');
    const n = b.querySelector('b');
    if (n) n.textContent = cuantos[b.dataset.ir] ?? '';
  }
  $('lista').replaceChildren(...avisos(), ...cuerpo().filter(Boolean));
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
    if (clave === 'agenda') llenarQuien();
    dibujar();
  };
  estado.cargando += 1;
  dibujar();
  await Promise.all([una('agenda', `/api/tecnicos/agenda?red=${red}${refrescar ? '&refrescar=1' : ''}`),
    una('caidas', `/api/olt/caidas?red=${red}`)]);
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

function ir(seccion) {
  estado.seccion = seccion in TITULOS ? seccion : 'ordenes';
  dibujar();
  scrollTo(0, 0);
}

for (const b of document.querySelectorAll('nav button')) b.addEventListener('click', () => { location.hash = b.dataset.ir; });
addEventListener('hashchange', () => ir(location.hash.slice(1)));
$('actualizar').addEventListener('click', () => cargar(true));
$('quien').addEventListener('change', () => { estado.quien = $('quien').value; guardar('quien', estado.quien); dibujar(); });
$('red').addEventListener('change', () => {
  estado.red = Number($('red').value);
  guardar('red', estado.red);
  Object.assign(estado, { agenda: null, caidas: null, clientes: null, fallas: {} });
  $('texto').value = '';
  dibujar();
  cargar();
});
let espera;
$('texto').addEventListener('input', () => { clearTimeout(espera); espera = setTimeout(buscar, 350); });
$('buscar').addEventListener('submit', (e) => { e.preventDefault(); clearTimeout(espera); buscar(); $('texto').blur(); });
setInterval(() => { if (document.visibilityState === 'visible') cargar(); }, REFRESCO_MS);
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') cargar(); });

async function empezar() {
  llenarQuien();
  ir(location.hash.slice(1));
  try {
    const { redes } = await leer('/api/redes');
    if (!redes.length) {
      $('lista').replaceChildren(vacio('Tu usuario todavía no tiene ninguna red asignada. Pedísela a quien administra traza.'));
      return;
    }
    $('red').replaceChildren(...redes.map((r) => el('option', { value: r.id }, r.nombre)));
    $('red').hidden = redes.length < 2;
    estado.red = (redes.find((r) => String(r.id) === guardado('red')) ?? redes[0]).id;
    $('red').value = estado.red;
    await cargar();
  } catch (err) {
    $('lista').replaceChildren(el('p', { class: 'aviso', role: 'alert' }, err.message),
      Object.assign(el('button', { type: 'button' }, 'Probar de nuevo'), { onclick: empezar }));
  }
}
empezar();
