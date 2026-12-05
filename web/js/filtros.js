// El menú «Filtros» de la barra de arriba: qué tipos de elemento y de cable se ven en el
// mapa (con cuántos hay de cada uno en la red) y el acceso a contar lo que hay en una
// zona (marcándola en el mapa o con lo que se ve en la pantalla). Lo oculto se recuerda
// en este navegador.

import { CABLES, ELEMENTOS, formatLargo } from './modelo.js';

const CLAVE = 'ftth.ocultos';

function h(spec, attrs = {}, ...children) {
  const [tag, ...classes] = spec.split('.');
  const el = document.createElement(tag || 'div');
  if (classes.length) el.className = classes.join(' ');
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === 'text') el.textContent = v;
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'checked') el.checked = Boolean(v);
    else if (v === true) el.setAttribute(k, '');
    else el.setAttribute(k, v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c.nodeType ? c : document.createTextNode(String(c)));
  }
  return el;
}

function leer() {
  try {
    const v = JSON.parse(localStorage.getItem(CLAVE));
    return {
      elementos: (v?.elementos ?? []).filter((t) => ELEMENTOS[t]),
      cables: (v?.cables ?? []).filter((t) => CABLES[t]),
    };
  } catch {
    return { elementos: [], cables: [] };
  }
}

function guardar(o) {
  try {
    localStorage.setItem(CLAVE, JSON.stringify(o));
  } catch { /* sin almacenamiento: dura lo que la página */ }
}

// Los plurales de los tipos, para la lista ("Cajas de distribución · 12").
const PLURAL = {
  nodo: 'Nodos', poste: 'Postes', caja: 'Cajas de distribución', nap: 'NAP', botella: 'Botellas de empalme',
  cliente: 'Clientes', reserva: 'Reservas',
};

export function setupFiltros({ red, panel, boton, alZona, alVista, cerrarMenu }) {
  const etiqueta = boton.querySelector('span');
  let estado = leer();
  red.ponerOcultos(estado);

  function cuentas() {
    const elementos = {};
    const cables = {};
    for (const e of red.state.elementos.values()) elementos[e.properties.tipo] = (elementos[e.properties.tipo] ?? 0) + 1;
    for (const c of red.state.cables.values()) cables[c.properties.tipo] = (cables[c.properties.tipo] ?? 0) + (c.properties.largo_m ?? 0);
    return { elementos, cables };
  }

  function cambiar(clase, tipo, ver) {
    const lista = new Set(estado[clase]);
    if (ver) lista.delete(tipo);
    else lista.add(tipo);
    estado = { ...estado, [clase]: [...lista] };
    aplicar();
  }

  function aplicar() {
    red.ponerOcultos(estado);
    guardar(estado);
    pintarBoton();
  }

  function pintarBoton() {
    const n = estado.elementos.length + estado.cables.length;
    boton.classList.toggle('con-filtro', n > 0);
    boton.title = n ? `Filtros: hay ${n === 1 ? 'un tipo oculto' : `${n} tipos ocultos`} en el mapa. Tocá para ver o contar.`
      : 'Filtros: qué se ve en el mapa y contar lo que hay en una zona';
    if (etiqueta) etiqueta.textContent = n ? `Filtros · ${n}` : 'Filtros';
  }

  function fila(clase, tipo, nombre, cuenta) {
    const id = `filtro-${clase}-${tipo}`;
    const ver = !estado[clase].includes(tipo);
    return h('label.filtro-fila', { for: id },
      h('input', { type: 'checkbox', id, checked: ver, onchange: (ev) => cambiar(clase, tipo, ev.target.checked) }),
      h('span', { text: nombre }),
      h('small', { text: cuenta }));
  }

  function pintar() {
    const { elementos, cables } = cuentas();
    const hayRed = red.state.cargada;
    const n = estado.elementos.length + estado.cables.length;
    panel.replaceChildren(...[
      h('p.menu-titulo', { text: 'Mostrar en el mapa' }),
      h('div.filtro-lista', { role: 'group', 'aria-label': 'Elementos que se ven en el mapa' },
        ...Object.keys(ELEMENTOS).map((t) => fila('elementos', t, PLURAL[t] ?? ELEMENTOS[t].label, hayRed ? String(elementos[t] ?? 0) : ''))),
      h('div.filtro-lista', { role: 'group', 'aria-label': 'Cables que se ven en el mapa' },
        ...Object.entries(CABLES).map(([t, def]) => fila('cables', t, `Cables ${def.label.toLowerCase()}`,
          hayRed ? (cables[t] ? formatLargo(cables[t]) : '0 m') : ''))),
      n ? h('div.menu-fila', {}, h('button.menu-item', {
        type: 'button',
        text: 'Mostrar todo',
        onclick: () => {
          estado = { elementos: [], cables: [] };
          aplicar();
          pintar();
        },
      })) : null,
      h('p.menu-titulo', { text: 'Contar en una zona' }),
      h('p.more-note', { text: 'Cajas, botellas, NAP con sus bocas libres, metros de cable y de fibra, splitters y uniones.' }),
      h('div.filtro-acciones', {},
        h('button.bt.primario', {
          type: 'button',
          text: 'Marcar una zona',
          title: 'Marcá un rectángulo en el mapa: con el mouse, arrastrando; en el teléfono, tocando dos esquinas',
          disabled: !hayRed,
          onclick: () => {
            cerrarMenu();
            alZona();
          },
        }),
        h('button.bt', {
          type: 'button',
          text: 'Lo que se ve',
          title: 'Contar lo que se ve ahora en la pantalla',
          disabled: !hayRed,
          onclick: () => {
            cerrarMenu();
            alVista();
          },
        })),
    ].filter(Boolean));
  }

  // Se arma al abrir el menú (y si cambia la red con el menú abierto).
  boton.addEventListener('click', () => {
    if (!panel.hidden) pintar();
  });
  const repintar = () => {
    if (!panel.hidden) pintar();
  };
  red.on('cargada', repintar);
  red.on('datos', repintar);

  pintarBoton();
  pintar();
  return { pintar, ocultos: () => estado };
}
