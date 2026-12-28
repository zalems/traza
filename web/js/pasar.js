// Al pasar el mouse sobre una NAP (o una caja, una botella, un nodo), un cartelito con lo
// que tiene, como el mapa de SmartOLT: bocas ocupadas y libres, a qué clientes corresponde
// cada una (de Wispro, con el puerto si Wispro lo tiene o si la carta lo dice) y con qué
// potencia recibe cada uno (de la OLT). Solo donde hay mouse: en el teléfono, lo mismo
// está en la ficha que se abre al tocar.

import { ELEMENTOS, evaluarPotencia } from './modelo.js';
import * as F from './fibras.js';
import { dbTexto, textoBocas } from './integracion.js';
import { textoPon } from './clientes-filtro.js';

const ESPERA_MS = 180;
const MAX_CLIENTES = 14;
const CON_RESUMEN = new Set(['nap', 'caja', 'botella', 'nodo']);

function h(spec, attrs = {}, ...children) {
  const [tag, ...classes] = spec.split('.');
  const el = document.createElement(tag || 'div');
  if (classes.length) el.className = classes.join(' ');
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === 'text') el.textContent = v;
    else if (k === 'style') el.setAttribute('style', v);
    else el.setAttribute(k, v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c.nodeType ? c : document.createTextNode(String(c)));
  }
  return el;
}

const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;

// El puerto de la caja por el que sale la bajada de un cliente del mapa, según la carta:
// la salida del splitter (o el número de fibra) a la que está unida. null si no se sabe.
export function puertoEnCarta(state, cliente, cajaId) {
  const con = F.conexionCliente(state, cliente);
  if (!con || con.union.elemento !== cajaId) return null;
  const otro = con.union.a === con.ext ? con.union.b : con.union.a;
  const p = F.parseExtremo(otro);
  if (p?.tipo === 'q' && p.lado === 's') return p.n;
  return null;
}

// Los clientes de una caja, para el cartel: de Wispro (sus contratos, con el cliente del
// mapa que es cada uno) o, sin Wispro, los de la carta. Cada uno: { nombre, numero, puerto,
// rx, estado ('online' | otro | null), baja }.
export function clientesDeCaja(state, caja, entrada, estadoDe = () => null) {
  const porContrato = new Map();
  for (const e of state.elementos.values()) {
    const c = e.properties.datos?.wispro_contrato;
    if (e.properties.tipo === 'cliente' && c) porContrato.set(String(c), e);
  }
  if (entrada?.contratos) {
    return entrada.contratos.map((c) => {
      const enMapa = porContrato.get(String(c.id));
      return {
        nombre: c.cliente || (enMapa?.properties.nombre ?? 'Sin nombre'),
        numero: c.numero,
        puerto: c.puerto ?? (enMapa ? puertoEnCarta(state, enMapa, caja.id) : null),
        rx: c.rx,
        estado: c.ont,
        baja: c.estado === 'disabled',
      };
    });
  }
  const ids = F.clientesPorCaja(state).get(caja.id) ?? [];
  return ids.map((id) => {
    const e = state.elementos.get(id);
    const est = estadoDe(id);
    return {
      nombre: e?.properties.nombre || 'Cliente',
      numero: null,
      puerto: e ? puertoEnCarta(state, e, caja.id) : null,
      rx: est?.rx ?? null,
      estado: est?.estado ?? null,
      baja: e?.properties.estado === 'baja',
    };
  });
}

// Orden: por puerto (los que no lo tienen al final) y después por nombre.
const ordenClientes = (a, b) => (a.puerto ?? 1e9) - (b.puerto ?? 1e9) || String(a.nombre).localeCompare(String(b.nombre), 'es');

export function setupPasar({ map, maplibregl, red, senal, activo }) {
  if (!window.matchMedia?.('(hover: hover) and (pointer: fine)').matches) return { cerrar() {} };
  const opciones = { closeButton: false, closeOnClick: false, className: 'pasar-popup', offset: 16, maxWidth: '320px' };
  let popup = new maplibregl.Popup(opciones);
  let actual = null; // id del elemento que se muestra
  let espera = null;
  let silenciado = null; // el que se tocó: no vuelve a salir hasta que el mouse sale de él

  function contenido(feature) {
    const s = red.state;
    const props = feature.properties;
    const def = ELEMENTOS[props.tipo];
    const partes = [h('header.pasar-cab', {}, h('strong', { text: props.nombre || def?.nombre || 'Elemento' }), h('span.chip', { text: def?.label ?? props.tipo }))];
    if (props.tipo === 'nap') {
      const r = senal.caja(feature.id);
      const entrada = senal.entrada(feature.id);
      const bocas = textoBocas(r);
      if (r?.capacidad !== null && r?.capacidad !== undefined) {
        partes.push(h('p.pasar-bocas', {},
          h('strong', { text: `${Math.min(r.ocupados, r.capacidad)} de ${r.capacidad}` }), ' bocas ocupadas',
          r.sobrecargada ? h('span.nivel.mal', { text: `${r.ocupados - r.capacidad} de más` })
            : h(`span.nivel.${r.libres ? 'bien' : 'atencion'}`, { text: r.libres ? `${r.libres} ${r.libres === 1 ? 'libre' : 'libres'}` : 'llena' })));
      } else if (bocas) {
        partes.push(h('p.pasar-bocas', { text: bocas }));
      }
      // A qué puerto de la OLT pega (0.20.0).
      const pon = senal.pon?.(feature.id);
      if (pon?.pon) partes.push(h('p.pasar-sub.pasar-pon', { text: `PON ${textoPon(pon)}` }));
      if (entrada?.nap) {
        partes.push(h('p.pasar-sub', { text: [`Wispro: ${entrada.nap.nombre}`, entrada.nap.olt, entrada.nap.fbp].filter(Boolean).join(' · ') }));
      }
      if (r?.promedio !== null && r?.promedio !== undefined) {
        partes.push(h('p.pasar-sub', { text: r.enLinea > 1 ? `Reciben ${dbTexto(r.promedio)} dBm en promedio (el peor, ${dbTexto(r.peor)})` : `Recibe ${dbTexto(r.promedio)} dBm` }));
      }
      const clientes = clientesDeCaja(s, feature, entrada, (id) => senal.estado(id)).sort(ordenClientes);
      if (clientes.length) {
        const lista = h('ul.pasar-clientes');
        for (const c of clientes.slice(0, MAX_CLIENTES)) {
          const ev = Number.isFinite(c.rx) ? evaluarPotencia(c.rx) : null;
          const sinSenal = c.estado && c.estado !== 'online';
          lista.append(h(`li${c.baja ? '.baja' : ''}`, {},
            h('span.pasar-puerto', { text: c.puerto === null || c.puerto === undefined ? '·' : String(c.puerto) }),
            h('span.pasar-nombre', { text: `${c.nombre}${Number.isFinite(c.numero) ? ` #${c.numero}` : ''}` }),
            sinSenal ? h('span.nivel.mal', { text: 'sin señal' })
              : ev ? h(`span.nivel.${ev.nivel}`, { text: dbTexto(c.rx) }) : h('span.pasar-sin', { text: c.baja ? 'de baja' : '—' })));
        }
        partes.push(lista);
        if (clientes.length > MAX_CLIENTES) partes.push(h('p.pasar-sub', { text: `y ${plural(clientes.length - MAX_CLIENTES, 'cliente más', 'clientes más')}` }));
        if (clientes.every((c) => c.puerto === null || c.puerto === undefined)) {
          partes.push(h('p.pasar-nota', { text: entrada ? 'Wispro no dice el puerto de cada cliente: se ve si la bajada está unida en la carta.' : 'El puerto sale de la carta de empalme.' }));
        }
      } else if (!r) {
        partes.push(h('p.pasar-sub', { text: 'Sin clientes en Wispro ni en la carta.' }));
      }
    } else {
      // Cajas, botellas y nodos: su carta en números y de dónde le llega la luz.
      const idx = F.indice(s);
      const uniones = idx.fusionesEn.get(feature.id)?.length ?? 0;
      const equipos = idx.equiposEn.get(feature.id) ?? [];
      const cables = new Set((idx.cablesEn.get(feature.id) ?? []).map((c) => c.id)).size;
      partes.push(h('p.pasar-sub', { text: [plural(cables, 'cable', 'cables'), plural(uniones, 'unión', 'uniones'),
        equipos.length ? equipos.map((e) => `${e.nombre || 'equipo'} (${F.describirEquipo(e)})`).join(', ') : null].filter(Boolean).join(' · ') }));
      if (props.tipo !== 'nodo') {
        const luz = F.iluminacion(s).porElemento.get(feature.id) ?? [];
        const raices = new Set(luz.map((r) => r.raiz));
        if (raices.size) {
          const r = [...raices][0];
          const eq = s.equipos.get(r.olt);
          partes.push(h('p.pasar-sub', { text: `Le llega luz de ${eq ? F.etiquetaPuerto(eq, 's', r.puerto, F.nombreOlt(s, eq)) : 'una OLT'}${raices.size > 1 ? ` y ${plural(raices.size - 1, 'puerto más', 'puertos más')}` : ''}` }));
        }
      }
    }
    partes.push(h('p.pasar-nota', { text: 'Clic para ver la ficha y la traza al nodo.' }));
    return h('div.pasar', {}, ...partes);
  }

  function mostrar(feature) {
    actual = feature.id;
    senal.pedirTodo(); // las bocas y los clientes, si todavía no llegaron (una vez por minuto)
    // Arriba de la caja tapan las barras: en la mitad de arriba de la pantalla, el cartel va debajo.
    const anchor = map.project(feature.geometry.coordinates).y < map.getCanvas().clientHeight / 2 ? 'top' : 'bottom';
    if (popup.options.anchor !== anchor) {
      popup.remove();
      popup = new maplibregl.Popup({ ...opciones, anchor });
    }
    popup.setLngLat(feature.geometry.coordinates).setDOMContent(contenido(feature));
    if (!popup.isOpen()) popup.addTo(map);
  }

  function cerrar() {
    clearTimeout(espera);
    actual = null;
    popup.remove();
  }

  map.on('mousemove', (event) => {
    if (!activo() || event.originalEvent.buttons) {
      if (actual !== null) cerrar();
      return;
    }
    const hit = red.featureEn(event.point, 6);
    const f = hit?.clase === 'elemento' && CON_RESUMEN.has(hit.feature.properties.tipo) ? hit.feature : null;
    if (!f) {
      if (actual !== null) cerrar();
      clearTimeout(espera);
      silenciado = null;
      return;
    }
    if (f.id === actual || f.id === silenciado) return;
    silenciado = null;
    clearTimeout(espera);
    espera = setTimeout(() => mostrar(red.state.elementos.get(f.id) ?? f), actual === null ? ESPERA_MS : 0);
  });
  map.on('mouseout', cerrar);
  map.on('click', () => {
    if (actual !== null) silenciado = actual;
    cerrar();
  });
  map.on('movestart', () => {
    if (actual !== null) cerrar();
  });
  // Cuando llegan las lecturas o cambia la red, el cartel abierto se rehace.
  const rehacer = () => {
    if (actual === null) return;
    const f = red.state.elementos.get(actual);
    if (f) popup.setDOMContent(contenido(f));
    else cerrar();
  };
  senal.on(rehacer);
  red.on('datos', rehacer);
  red.on('cargada', cerrar);
  return { cerrar };
}
