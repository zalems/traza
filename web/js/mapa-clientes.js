// «Caídos»: un botón de la barra de arriba que deja en el mapa solo los clientes caídos (todos
// o por su causa: sin luz, sin energía, sin causa) y un casillero para afinar: una potencia
// (-27: los que reciben eso o menos), un puerto PON (0/13/2), una NAP o el nombre, la calle o
// el contrato de un cliente. Va filtrando mientras se escribe. El resto de la red se ve igual.
// Qué clientes pasan lo decide clientes-filtro.js; acá se dibuja el panel y se aplica al mapa.

import { MOTIVOS_CAIDA } from './causas.js';
import { cuentas, elegir, interpretar, napsEnPon, napsQueCoinciden, resumen } from './clientes-filtro.js';

const RELEER_MS = 30000; // mientras el filtro está puesto, las caídas se vuelven a pedir (la señal no se repite antes de un minuto)
const LISTA = 8;

// Una casa (el cliente) con un aviso: distinto del embudo de «Filtros».
const ICONO = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 11 11 4l8 7M5 9.5V20h7"/>'
  + '<path d="M18 13v4M18 20v.01"/></svg>';

function h(spec, attrs = {}, ...children) {
  const [tag, ...classes] = spec.split('.');
  const el = document.createElement(tag || 'div');
  if (classes.length) el.className = classes.join(' ');
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === 'text') el.textContent = v;
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (v === true) el.setAttribute(k, '');
    else el.setAttribute(k, v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c.nodeType ? c : document.createTextNode(String(c)));
  }
  return el;
}

const dbm = (v) => `${String(Math.round(v * 10) / 10).replace('-', '−').replace('.', ',')} dBm`;
const MOTIVO = Object.fromEntries(MOTIVOS_CAIDA);

// Lo que el mapa sabe de un cliente, para encontrarlo escribiendo.
export function textosDeCliente(f) {
  const p = f?.properties ?? {};
  const d = p.datos ?? {};
  return [p.nombre, d.abonado, d.contrato, d.direccion, d.nap_puerto, d.ont];
}

export function setupMapaClientes({ map, red, senal, irA }) {
  let abierto = false;
  let filtro = { modo: 'caidos', texto: '' };
  let elegidos = null; // Set de ids, o null (sin filtro)
  let releer = null;

  const boton = h('button.bt.senal-boton.caidos-boton', {
    type: 'button',
    'aria-pressed': 'false',
    'aria-label': 'Caídos: ver en el mapa solo los clientes caídos, o filtrarlos por potencia, NAP o nombre',
    title: 'Caídos: solo los clientes caídos en el mapa; filtrar por potencia, NAP o nombre',
  });
  boton.innerHTML = ICONO; // dibujo fijo del propio código
  const cifra = h('span.caidos-cifra', { hidden: true });
  boton.append(h('span', { text: 'Caídos' }), cifra);
  boton.addEventListener('click', () => (abierto ? cerrar() : abrir()));
  document.getElementById('barra-vistas')?.append(boton);

  const campo = h('input', {
    type: 'search',
    class: 'caidos-campo',
    placeholder: 'Potencia (-27), NAP, PON o cliente',
    'aria-label': 'Filtrar: potencia (por ejemplo -27), NAP, puerto PON o nombre del cliente',
    autocomplete: 'off',
    spellcheck: 'false',
  });
  let tecleo = null;
  campo.addEventListener('input', () => {
    clearTimeout(tecleo);
    tecleo = setTimeout(() => cambiar({ texto: campo.value }), 120);
  });
  campo.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') cerrar();
    if (e.key === 'Enter') verTodos();
  });
  const chips = h('div.olt-chips.caidos-chips', { role: 'group', 'aria-label': 'Qué clientes ver' });
  const linea = h('p.caidos-resumen', { role: 'status' });
  const naps = h('p.caidos-naps', { hidden: true });
  const lista = h('ul.caidos-lista');
  const acciones = h('div.caidos-acciones', {},
    h('button.bt', { type: 'button', text: 'Ver todos en el mapa', class: 'bt caidos-ver', onclick: () => verTodos() }),
    h('button.bt', { type: 'button', text: 'Quitar filtro', class: 'bt caidos-quitar', onclick: () => cerrar() }));
  const panel = h('section.senal-leyenda.caidos-panel', { hidden: true, 'aria-label': 'Clientes en el mapa' },
    h('div.caidos-titulo', {}, h('strong', { text: 'Clientes en el mapa' }),
      h('button.caidos-cerrar', { type: 'button', 'aria-label': 'Quitar el filtro y cerrar', text: '×', onclick: () => cerrar() })),
    chips, campo, linea, naps, lista, acciones);
  const contenedor = h('div.maplibregl-ctrl.senal-ctrl.caidos-ctrl', {}, panel);
  map.addControl({ onAdd: () => contenedor, onRemove: () => contenedor.remove() }, 'top-left');

  const clientes = () => {
    const out = [];
    for (const f of red.state.elementos.values()) if (f.properties.tipo === 'cliente') out.push(f.id);
    return out;
  };
  const textoDe = (id) => textosDeCliente(red.state.elementos.get(id));

  function pintarCifra() {
    const n = cuentas(senal.estados()).caidos;
    cifra.hidden = !n;
    cifra.textContent = n ? String(n) : '';
  }

  function abrir(opciones = {}) {
    filtro = { modo: opciones.modo ?? 'caidos', texto: opciones.texto ?? '' };
    campo.value = filtro.texto;
    abierto = true;
    panel.hidden = false;
    boton.setAttribute('aria-pressed', 'true');
    senal.pedirEstados();
    clearInterval(releer);
    releer = setInterval(() => senal.pedirEstados({ forzar: true }), RELEER_MS);
    aplicar();
    if (!opciones.sinFoco) campo.focus({ preventScroll: true });
  }

  function cerrar() {
    abierto = false;
    panel.hidden = true;
    boton.setAttribute('aria-pressed', 'false');
    clearInterval(releer);
    releer = null;
    elegidos = null;
    red.ponerSoloClientes(null);
  }

  function cambiar(cambio) {
    filtro = { ...filtro, ...cambio };
    aplicar();
  }

  function aplicar() {
    pintarCifra();
    if (!abierto) return;
    const estados = senal.estados();
    elegidos = elegir(clientes(), estados, filtro, textoDe);
    red.ponerSoloClientes(elegidos);
    pintar(estados);
  }

  function napsDelPon(pon) {
    const pones = senal.pones?.() ?? new Map();
    const lista = [...pones].map(([id, r]) => ({ nombre: red.state.elementos.get(id)?.properties.nombre, pon: r.pon }))
      .filter((n) => n.nombre);
    return napsEnPon(lista, pon);
  }

  function pintar(estados) {
    const n = cuentas(estados);
    chips.replaceChildren(...[['', 'Todos', null], ['caidos', 'Caídos', n.caidos], ...MOTIVOS_CAIDA.map(([k, t]) => [k, t, n[k]])]
      .map(([k, texto, cuantos]) => {
        const b = h('button', { type: 'button', 'aria-pressed': String(filtro.modo === k), 'data-modo': k || 'todos',
          onclick: () => cambiar({ modo: k }) }, texto);
        if (cuantos !== null) b.append(h('span.olt-cuenta', { text: cuantos }));
        return b;
      }));
    const pidioOlt = filtro.modo || interpretar(filtro.texto)?.potencia !== undefined || interpretar(filtro.texto)?.pon !== undefined;
    const conPanel = senal.cajas().conPanel;
    if (pidioOlt && estados === null) linea.textContent = conPanel === 0 ? 'Esta red no tiene la OLT conectada: se puede buscar por nombre.' : 'Leyendo la OLT…';
    else linea.textContent = elegidos === null ? 'Se ven todos los clientes. Elegí qué ver o escribí algo.' : resumen(elegidos.size, filtro);
    const f = interpretar(filtro.texto);
    // Con un puerto PON: las NAP que pegan en él (0.20.0).
    const deNap = f?.texto ? napsQueCoinciden(estados, f.texto) : f?.pon ? napsDelPon(f.pon) : [];
    naps.hidden = !deNap.length;
    const titulo = f?.pon ? `NAP en ${f.pon}` : 'NAP';
    naps.textContent = deNap.length ? `${titulo}: ${deNap.slice(0, 6).join(', ')}${deNap.length > 6 ? ` y ${deNap.length - 6} más` : ''}` : '';
    // Los primeros, para ir directo a uno (lo que se busca por nombre suele ser uno solo).
    const ids = elegidos ? [...elegidos] : [];
    const filas = ids.map((id) => [id, red.state.elementos.get(id)]).filter(([, ft]) => ft)
      .sort(([, a], [, b]) => String(a.properties.nombre).localeCompare(String(b.properties.nombre), 'es', { numeric: true }))
      .slice(0, LISTA)
      .map(([id, ft]) => {
        const e = estados?.get(id);
        const estado = !e ? 'sin dato de la OLT' : e.estado === 'offline' ? `caído · ${(MOTIVO[e.motivo] ?? MOTIVO.otra).toLowerCase()}`
          : typeof e.rx === 'number' ? dbm(e.rx) : 'en línea';
        return h('li', {}, h('button.caidos-cliente', { type: 'button', onclick: () => irA?.(id) },
          h('span', { text: ft.properties.nombre || 'Cliente' }),
          h('small', { text: [e?.nap, e?.interfaz, estado].filter(Boolean).join(' · ') })));
      });
    if (ids.length > LISTA) filas.push(h('li.caidos-mas', { text: `y ${ids.length - LISTA} más en el mapa` }));
    lista.replaceChildren(...filas);
    lista.hidden = !filas.length;
    acciones.querySelector('.caidos-ver').disabled = !ids.length;
  }

  // Encuadra en el mapa a todos los que pasan el filtro.
  function verTodos() {
    if (!elegidos?.size) return;
    let o = Infinity; let s = Infinity; let e = -Infinity; let n = -Infinity;
    for (const id of elegidos) {
      const c = red.state.elementos.get(id)?.geometry?.coordinates;
      if (!c) continue;
      o = Math.min(o, c[0]); e = Math.max(e, c[0]); s = Math.min(s, c[1]); n = Math.max(n, c[1]);
    }
    if (!Number.isFinite(o)) return;
    if (o === e && s === n) map.jumpTo({ center: [o, s], zoom: Math.max(map.getZoom(), 18) });
    else map.fitBounds([[o, s], [e, n]], { padding: 70, maxZoom: 18, duration: 0 });
  }

  senal.on(() => aplicar());
  red.on('datos', () => { if (abierto) aplicar(); });
  red.on('cargada', () => {
    if (abierto) cerrar();
    pintarCifra();
    senal.pedirEstados(); // para la cifra del botón (si la red no tiene la OLT conectada, no se repite)
  });

  return {
    abrir,
    cerrar,
    abierto: () => abierto,
    elegidos: () => (elegidos ? new Set(elegidos) : null),
  };
}
