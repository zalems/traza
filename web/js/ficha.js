// La ficha: el panel que muestra o edita un elemento, un cable, la lista de
// redes o el recorrido de un pelo. En el teléfono es una hoja que sube desde
// abajo; en pantallas grandes, un panel a la derecha.

import {
  CABLES, CAMPOS, CAMPOS_VIEJOS, ELEMENTOS, ESTADOS, FIBRAS, TENDIDOS, evaluarPotencia, formatFecha, formatLargo, nuevo,
  sugerirNombre,
} from './modelo.js';
import * as F from './fibras.js';
import * as I from './integracion.js';
import { normalizarPon, ponDeNap, textoPon } from './clientes-filtro.js';

// Creador de nodos: h('tag.clase', { attr }, ...hijos). Todo texto va como
// texto (nunca como HTML).
function h(spec, attrs = {}, ...children) {
  const [tag, ...classes] = spec.split('.');
  const el = document.createElement(tag || 'div');
  if (classes.length) el.className = classes.join(' ');
  for (const [key, value] of Object.entries(attrs)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === 'text') el.textContent = value;
    else if (key === 'style') el.setAttribute('style', value);
    else if (key.startsWith('on')) el.addEventListener(key.slice(2), value);
    else if (key === 'value') el.value = value;
    else if (value === true) el.setAttribute(key, '');
    else el.setAttribute(key, value);
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child.nodeType ? child : document.createTextNode(String(child)));
  }
  return el;
}

const botones = (...items) => h('div.ficha-acciones', {}, ...items);
const boton = (text, onclick, extra = {}) => h('button', { type: 'button', text, onclick, ...extra });
const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;

function iconoCerrar() {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', 'M6 6l12 12M18 6 6 18');
  svg.append(path);
  return svg;
}

const firma = (props) => h('p.ficha-firma', {
  text: `Cargado por ${props.creado_por ?? '—'} el ${formatFecha(props.creado)}`
    + (props.modificado !== props.creado ? ` · último cambio de ${props.modificado_por ?? '—'} el ${formatFecha(props.modificado)}` : ''),
});

const marcasClase = (c) => (c?.marcas ? `.punto-marca${c.marcas > 1 ? 's' : ''}` : '');
const estiloColor = (c) => `--c:${c.hex};--m:${c.marca ?? '#1c1c1c'}`;

// Pérdidas y potencias con coma decimal y signo menos tipográfico.
const numero = (x) => Math.abs(x).toFixed(1).replace('.', ',');
const formatDb = (x) => `${numero(x)} dB`;
const formatDbm = (x) => `${x < -0.05 ? '−' : ''}${numero(x)} dBm`;

// Coordenadas como se cargan en Wispro (y en Google Maps): «latitud, longitud».
export const textoCoordenadas = ([lng, lat]) => `${lat.toFixed(6)}, ${lng.toFixed(6)}`;

// Distancia en metros entre dos puntos [lon, lat].
export function metrosEntre(a, b) {
  const rad = Math.PI / 180;
  const dLat = (b[1] - a[1]) * rad;
  const dLon = (b[0] - a[0]) * rad;
  const x = Math.sin(dLat / 2) ** 2 + Math.cos(a[1] * rad) * Math.cos(b[1] * rad) * Math.sin(dLon / 2) ** 2;
  return 2 * 6371008.8 * Math.asin(Math.min(1, Math.sqrt(x)));
}
// Más cerca que esto, la caja está donde dice Wispro (las coordenadas de Wispro suelen ser aproximadas).
export const MISMO_LUGAR_M = 8;

// Estado de un contrato de Wispro, en palabras.
const ESTADO_CONTRATO = { enabled: 'habilitado', alerted: 'alertado', degraded: 'degradado', disabled: 'deshabilitado' };
const FRESCO_INTEGRACION_MS = 2 * 60 * 1000;
// Dos interfaces PON son la misma si coinciden placa y puerto ('0/19/3' y '19/3').
const mismoPon = (a, b) => {
  const x = String(a ?? '').match(/\d+/g) ?? [];
  const y = String(b ?? '').match(/\d+/g) ?? [];
  return x.length >= 2 && y.length >= 2 && x.slice(-2).join('/') === y.slice(-2).join('/');
};

export function setupFicha({ root, red, acciones }) {
  let modo = null; // 'elemento' | 'cable' | 'redes' | 'recorrido' | 'zona' | 'form-elemento' | 'form-cable'
  let actual = null;

  function cerrar() {
    const eraRecorrido = modo === 'recorrido';
    const eraZona = modo === 'zona';
    root.hidden = true;
    root.replaceChildren();
    modo = null;
    actual = null;
    if (eraRecorrido) acciones.limpiarRecorrido();
    if (eraZona) acciones.limpiarZona?.();
  }

  function abrir(nuevoModo, contenido, { titulo, chip, onCerrar, id = null }) {
    // Si es la misma ficha (se actualizó con cambios de otros), queda donde estaba.
    const mismo = !root.hidden && modo === nuevoModo && id !== null && root.dataset.id === String(id);
    const desplazamiento = mismo ? root.querySelector('.ficha-cuerpo')?.scrollTop ?? 0 : 0;
    if (modo === 'recorrido' && nuevoModo !== 'recorrido') acciones.limpiarRecorrido();
    if (modo === 'zona' && nuevoModo !== 'zona') acciones.limpiarZona?.();
    modo = nuevoModo;
    root.dataset.id = id === null ? '' : String(id);
    const cerrarBtn = boton('', () => (onCerrar ?? acciones.cancelar)(), { class: 'ficha-cerrar', 'aria-label': 'Cerrar' });
    cerrarBtn.append(iconoCerrar());
    root.replaceChildren(
      h('header.ficha-cabecera', {},
        h('div.ficha-titulo', {}, h('strong', { text: titulo }), chip ? h('span.chip', { text: chip }) : null),
        cerrarBtn,
      ),
      h('div.ficha-cuerpo', {}, ...contenido),
    );
    root.hidden = false;
    root.querySelector('.ficha-cuerpo').scrollTop = desplazamiento;
  }

  // Copia un texto al portapapeles. Sin portapapeles (permiso, HTTP), el texto queda a la
  // vista y elegido, debajo de `junto`, para copiarlo a mano.
  async function copiar(texto, aviso, junto) {
    try {
      await navigator.clipboard.writeText(texto);
      acciones.toast?.(aviso);
    } catch {
      const area = h('textarea.ficha-copia', { readonly: true, rows: String(Math.min(8, texto.split('\n').length + 1)), 'aria-label': 'Texto para copiar' });
      area.value = texto;
      junto?.parentElement?.querySelector(':scope > textarea.ficha-copia')?.remove();
      junto?.after(area);
      area.focus();
      area.select();
    }
  }

  // ------------------------------------------------------------ campos

  function campo(def, valor) {
    const id = `campo-${def.k}`;
    let input;
    if (def.t === 'select') {
      input = h('select', { id, name: def.k });
      if (!def.sinVacio) input.append(h('option', { value: '', text: '—' }));
      const actualValor = String(valor ?? '');
      let esta = actualValor === '' && !def.sinVacio;
      for (const opcion of def.o) {
        const [value, label] = Array.isArray(opcion) ? opcion : [String(opcion), String(opcion)];
        if (value === actualValor) esta = true;
        input.append(h('option', { value, text: label, selected: actualValor === value }));
      }
      // Un valor guardado que no está entre las opciones (cargado de otra forma) no se pierde.
      if (!esta && actualValor !== '') input.append(h('option', { value: actualValor, text: actualValor, selected: true }));
    } else if (def.t === 'textarea') {
      input = h('textarea', { id, name: def.k, rows: 2, placeholder: def.ph, maxlength: 2000 });
      input.value = valor ?? '';
    } else {
      input = h('input', {
        id,
        name: def.k,
        type: 'text',
        inputmode: def.t === 'number' && def.teclado !== 'text' ? 'decimal' : undefined,
        placeholder: def.ph,
        autocomplete: 'off',
        maxlength: def.k === 'nombre' ? 80 : 500,
        required: def.req,
      });
      input.value = valor ?? '';
    }
    return h('label.campo', { for: id }, h('span', { text: def.l }), input);
  }

  function leerForm(form, defs) {
    const out = {};
    for (const def of defs) {
      const el = form.elements[def.k];
      if (!el) continue;
      let value = el.value.trim();
      if (def.t === 'number') {
        if (value === '') continue;
        const num = Number(value.replace(',', '.').replace(/\s/g, ''));
        if (!Number.isFinite(num)) throw new Error(`${def.l}: tiene que ser un número.`);
        if ((def.min !== undefined && num < def.min) || (def.max !== undefined && num > def.max)) {
          throw new Error(`${def.l}: tiene que estar entre ${def.min} y ${def.max}.`);
        }
        value = num;
      }
      if (value !== '') out[def.k] = value;
    }
    return out;
  }

  const opcionesEstado = Object.entries(ESTADOS);
  const opcionesTendido = Object.entries(TENDIDOS);
  const opcionesTipoCable = Object.entries(CABLES).map(([k, v]) => [k, v.label]);
  const opcionesFibras = FIBRAS.map((n) => [String(n), `${n} fibras`]);
  const opcionesPorTubo = [['0', 'Automático (hasta 12 en un tubo)'], ...F.POR_TUBO.map((n) => [String(n), `${n} por tubo`])];
  const opcionesColores = Object.entries(F.CODIGOS).map(([k, c]) => [k, `${c.label} (${c.detalle})`]);
  const campoNotas = { k: 'notas', l: 'Notas', t: 'textarea', ph: 'Lo que haga falta recordar' };

  function mostrarError(form, mensaje) {
    let box = form.querySelector('.ficha-error');
    if (!box) {
      box = h('p.ficha-error', { role: 'alert' });
      form.prepend(box);
    }
    box.textContent = mensaje;
    box.scrollIntoView({ block: 'nearest' });
  }

  function enviar(form, fn) {
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      try {
        ocupado(form, true);
        await fn();
      } catch (err) {
        if (!form.isConnected) return; // la ficha ya cambió (conflicto, borrado)
        ocupado(form, false);
        mostrarError(form, err.message);
      }
    });
  }

  // ---------------------------------------------------------- elementos

  function formElemento({ tipo, feature, lngLat }) {
    const def = ELEMENTOS[tipo];
    const props = feature?.properties ?? {};
    const datos = props.datos ?? {};
    const nombreSugerido = feature ? props.nombre : sugerirNombre(def.prefijo, red.nombres('elemento', tipo));
    const comunes = [
      { k: 'nombre', l: 'Nombre o código', t: 'text', req: true },
      { k: 'estado', l: 'Estado', t: 'select', o: opcionesEstado },
    ];
    // Los campos de versiones anteriores que este elemento tenga cargados se
    // muestran (y se pueden borrar) como texto.
    const viejos = Object.entries(CAMPOS_VIEJOS)
      .filter(([k]) => datos[k] !== undefined && datos[k] !== '')
      .map(([k, l]) => ({ k, l, t: 'text' }));
    const propios = [...(CAMPOS[tipo] ?? []), ...viejos];
    const estado = { tipo, feature, lngLat }; // lngLat puede cambiar con el formulario abierto

    const form = h('form.ficha-form', { autocomplete: 'off', novalidate: true },
      campo(comunes[0], nombreSugerido),
      campo(comunes[1], props.estado ?? 'instalado'),
      ...propios.map((c) => campo(c, datos[c.k])),
      campo(campoNotas, props.notas),
      botones(
        boton('Guardar', null, { type: 'submit', class: 'primario' }),
        boton('Cancelar', () => acciones.cancelar()),
      ),
    );
    enviar(form, async () => {
      const base = leerForm(form, comunes);
      if (!base.nombre) throw new Error('Poné un nombre o código.');
      const propiosLeidos = leerForm(form, propios);
      if (tipo === 'nap' && propiosLeidos.pon) {
        const pon = normalizarPon(propiosLeidos.pon);
        if (!pon) throw new Error('El puerto PON va como 0/15/0 (marco/placa/puerto).');
        propiosLeidos.pon = pon;
      }
      // Lo que se guardó con campos que este formulario no tiene se conserva.
      const editables = new Set(propios.map((c) => c.k));
      const conservados = Object.fromEntries(Object.entries(datos).filter(([k]) => !editables.has(k)));
      const cuerpo = {
        tipo,
        nombre: base.nombre,
        estado: base.estado || 'instalado',
        datos: { ...conservados, ...propiosLeidos },
        notas: form.elements.notas.value.trim(),
      };
      if (!feature) {
        cuerpo.lon = estado.lngLat.lng;
        cuerpo.lat = estado.lngLat.lat;
      }
      await acciones.guardarElemento(cuerpo, feature);
    });
    abrir('form-elemento', [form], {
      titulo: feature ? `Editar ${props.nombre || def.nombre}` : nuevo(def),
      chip: feature ? def.label : null,
    });
    actual = estado;
    const nombre = form.elements.nombre;
    nombre.focus({ preventScroll: true });
    if (!feature) nombre.select();
  }

  function fila(label, valor, extra = null) {
    if (valor === undefined || valor === null || valor === '') return null;
    return h('div.fila', {}, h('dt', { text: label }), h('dd', {}, String(valor), extra));
  }

  function filaDato(c, valor) {
    if (c.k === 'potencia' && Number.isFinite(valor)) {
      const ev = evaluarPotencia(valor);
      return fila(c.l, `${String(valor).replace('.', ',')} dBm`, ev ? h(`span.nivel.${ev.nivel}`, { text: ev.texto }) : null);
    }
    return fila(c.l, valor);
  }

  function confirmacion(texto, onSi) {
    const box = h('div.ficha-confirmar', { hidden: true },
      h('p', { text: texto }),
      botones(
        boton('Sí, borrar', async () => {
          // Un doble toque no manda dos pedidos.
          for (const b of box.querySelectorAll('button')) b.disabled = true;
          try {
            await onSi();
          } finally {
            if (box.isConnected) for (const b of box.querySelectorAll('button')) b.disabled = false;
          }
        }, { class: 'peligro' }),
        boton('No', () => { box.hidden = true; }),
      ),
    );
    return box;
  }

  // Resumen de la carta de empalme de un elemento.
  function resumenCarta(feature) {
    const s = red.state;
    const idx = F.indice(s);
    const uniones = idx.fusionesEn.get(feature.id) ?? [];
    const equipos = idx.equiposEn.get(feature.id) ?? [];
    const cables = new Set(F.puntas(s, feature.id).puntas.map((p) => p.cable.id)).size;
    const usadas = (e) => {
      let n = 0;
      for (let k = 1; k <= e.salidas; k += 1) if (idx.usado.has(`${feature.id}|${F.extremoEquipo(e.id, 's', k)}`)) n += 1;
      return n;
    };
    // De una placa vinculada con la placa real de la OLT, lo que se lee de ella.
    const leido = (e) => {
      if (!F.vinculada(e)) return '';
      const r = F.resumenPlaca(F.placaReal(s, e)?.placa);
      if (!r) return ' · sin lectura de la OLT ahora';
      return r.onts ? ` · ${r.onts} ONT, ${r.enLinea} en línea` : ' · sin ONT';
    };
    return {
      uniones: uniones.length,
      equipos,
      texto: [plural(cables, 'cable', 'cables'), plural(uniones.length, 'unión', 'uniones')].join(' · '),
      equiposTexto: equipos.map((e) => `${e.nombre || 'Equipo'}: ${F.describirEquipo(e)}, ${usadas(e)} de ${e.salidas} ${e.tipo === 'olt' ? 'puertos' : 'salidas'} en uso${leido(e)}`),
    };
  }

  // --------------------------------------- Wispro y el panel de la OLT

  // Lo leído de cada NAP o cliente queda un rato: la ficha se rehace seguido (con
  // los cambios de otros) y no hace falta volver a pedirlo cada vez. Se vuelve a
  // leer si cambió el elemento (su nombre, sus datos, el vínculo) y, si la
  // última lectura falló, pasados unos segundos.
  // 'nap:12' -> { datos, cuando, version, error, fallo, cargando, pedidos, candidatas, ocupado }
  const integCache = new Map();
  const REINTENTO_INTEGRACION_MS = 30 * 1000;
  const MAX_INTEGRACION = 40; // fichas leídas que se recuerdan

  // Cómo se encontró en el mapa al cliente de un contrato (lo vinculado a mano no se aclara).
  const POR = { ont: 'por la ONT', contrato: 'por el n.º de contrato', abonado: 'por el n.º de abonado', nombre: 'por el nombre, cerca' };
  const DEBIL = new Set(['abonado', 'nombre']); // coincidencias para confirmar con un toque

  // Para lectores de pantalla: lo que se leyó. Va fuera de la ficha, que se rehace.
  const anuncio = h('p.sr-only', { role: 'status' });
  document.body.append(anuncio);
  function anunciar(texto) {
    anuncio.textContent = '';
    setTimeout(() => { anuncio.textContent = texto; }, 60);
  }

  const mostrando = (id) => !root.hidden && modo === 'elemento' && root.dataset.id === `e${id}`;

  function seccionIntegracion(feature) {
    const tipo = feature.properties.tipo;
    if (tipo !== 'nap' && tipo !== 'cliente') return null;
    const estado = acciones.integracion.estado();
    if (!estado || (!estado.wispro && !estado.panel)) return null;
    const sec = h('section.integ', { 'data-integ': `${tipo}-${feature.id}`, 'aria-label': 'Wispro y la OLT' });
    pintarIntegracion(sec, feature);
    return sec;
  }

  function hayQueLeer(entrada, feature) {
    if (!entrada) return true;
    if (entrada.cargando || entrada.ocupado) return false;
    const ahora = Date.now();
    if (entrada.error) return ahora - entrada.fallo > REINTENTO_INTEGRACION_MS;
    return ahora - entrada.cuando > FRESCO_INTEGRACION_MS || entrada.version !== feature.properties.version;
  }

  function pintarIntegracion(sec, feature) {
    const tipo = feature.properties.tipo;
    const clave = `${tipo}:${feature.id}`;
    if (hayQueLeer(integCache.get(clave), feature)) {
      cargarIntegracion(feature, { candidatas: Boolean(integCache.get(clave)?.candidatas), pintar: false });
    }
    const entrada = integCache.get(clave);
    let contenido;
    if (entrada.datos) contenido = tipo === 'nap' ? vistaNap(feature, entrada) : vistaCliente(feature, entrada);
    else if (entrada.error) {
      contenido = [
        cabeceraInteg('En Wispro'),
        h('p.integ-error', { text: entrada.error }),
        botones(boton(entrada.cargando ? 'Leyendo…' : 'Reintentar', () => cargarIntegracion(feature, { refrescar: true, avisar: true }),
          { disabled: Boolean(entrada.cargando) })),
      ];
    } else contenido = [cabeceraInteg('En Wispro'), h('p.ficha-sub', { text: 'Leyendo Wispro y el panel de la OLT…' })];
    sec.replaceChildren(...contenido.filter(Boolean));
    sec.setAttribute('aria-busy', String(Boolean(entrada.cargando || entrada.ocupado)));
    // Mientras se agrega, se mide o se vincula, la sección queda trabada aunque la
    // ficha se rehaga con los cambios de otros (ir a otro elemento sí se puede).
    if (entrada.ocupado) for (const b of sec.querySelectorAll('button:not(.integ-enlace)')) b.disabled = true;
  }

  function cargarIntegracion(feature, { refrescar = false, candidatas = false, avisar = false, pintar = true } = {}) {
    const tipo = feature.properties.tipo;
    const clave = `${tipo}:${feature.id}`;
    let entrada = integCache.get(clave);
    if (!entrada) {
      entrada = { datos: null, cuando: 0, version: null, error: null, fallo: 0, cargando: null, pedidos: 0, candidatas: false, ocupado: null };
      integCache.set(clave, entrada);
      // Se olvidan las más viejas: una NAP puede traer muchos contratos.
      for (const [k, e] of integCache) {
        if (integCache.size <= MAX_INTEGRACION) break;
        if (k !== clave && !e.cargando && !e.ocupado) integCache.delete(k);
      }
    }
    entrada.pedidos += 1;
    const n = entrada.pedidos;
    const version = feature.properties.version;
    const primera = !entrada.datos;
    const pedido = acciones.integracion.leer(tipo, feature.id, { refrescar, candidatas })
      .then((datos) => {
        if (n !== entrada.pedidos) return; // se pidió de nuevo: vale la respuesta más nueva
        Object.assign(entrada, { datos, error: null, cuando: Date.now(), version, candidatas });
        if ((avisar || primera) && mostrando(feature.id)) anunciar(resumenIntegracion(tipo, datos));
      })
      .catch((err) => {
        if (n !== entrada.pedidos) return;
        // Lo leído antes se sigue mostrando (con el error arriba) y no cuenta como fresco.
        Object.assign(entrada, { error: err.message, fallo: Date.now() });
        if ((avisar || primera) && mostrando(feature.id)) anunciar(err.message);
      })
      .finally(() => {
        if (entrada.cargando === pedido) entrada.cargando = null;
        repintarIntegracion(tipo, feature.id);
      });
    entrada.cargando = pedido;
    if (pintar) repintarIntegracion(tipo, feature.id);
    return pedido;
  }

  // Si la ficha sigue mostrando ese elemento, se rehace solo su sección (una
  // respuesta tardía no aparece en la ficha de otro).
  function repintarIntegracion(tipo, id) {
    if (!mostrando(id)) return;
    const sec = root.querySelector(`[data-integ="${tipo}-${id}"]`);
    const feature = red.state.elementos.get(id);
    if (sec && feature) pintarIntegracion(sec, feature);
  }

  function resumenIntegracion(tipo, d) {
    if (tipo === 'nap' && d.nap) return `${d.nap.nombre} en Wispro: ${plural(d.contratos?.length ?? 0, 'contrato', 'contratos')}.`;
    if (tipo === 'nap' && d.wispro) return 'Esta caja no aparece en Wispro con ese nombre: hay que elegir su NAP.';
    if (tipo === 'cliente' && d.contrato) {
      return `En Wispro: contrato${Number.isFinite(d.contrato.numero) ? ` #${d.contrato.numero}` : ''} de ${d.contrato.cliente || 'un cliente sin nombre'}.`;
    }
    if (tipo === 'cliente' && d.wispro) return 'Este cliente no aparece en Wispro.';
    if (d.medida) return 'Se encontró su ONT en el panel de la OLT.';
    return d.errores?.join(' ') || 'Terminó la lectura de Wispro y del panel de la OLT.';
  }

  const cabeceraInteg = (titulo, extra = null) => h('header.integ-cab', {}, h('h3', { text: titulo }), extra);

  // Cuando falla una lectura, lo de antes queda a la vista con el error arriba.
  function errorAlActualizar(entrada) {
    if (!entrada.error || !entrada.datos) return null;
    return h('p.integ-error', { text: `No se pudo actualizar: ${entrada.error} Se muestra lo leído ${I.haceCuanto(new Date(entrada.cuando).toISOString())}.` });
  }

  // Un botón de una acción de la sección: dice "Agregando…" o lo que sea mientras corre.
  const botonAccion = (entrada, clave, texto, haciendo, alTocar, extra = {}) => boton(entrada.ocupado === clave ? haciendo : texto, alTocar, extra);

  function textoComparacion(dif, estimada, { ont = false } = {}) {
    if (!Number.isFinite(dif)) return null;
    const base = `La carta estima ${formatDbm(estimada)}${ont ? ' para esta ONT' : ''}`;
    if (Math.abs(dif) < 1.5) return `${base}: la medida coincide.`;
    const cuanto = `la medida da ${formatDb(Math.abs(dif))} ${dif < 0 ? 'menos' : 'más'}`;
    if (ont && dif <= -I.DESVIO_DB) return `${base}: ${cuanto}. Revisá conectores y empalmes en el camino.`;
    return `${base}: ${cuanto}.`;
  }

  // Una acción de la sección (agregar, medir, vincular): mientras dura, la sección
  // queda trabada; al terminar se vuelve a leer, porque lo de antes ya no sirve.
  async function accionIntegracion(feature, clave, tarea, { releer = true } = {}) {
    const tipo = feature.properties.tipo;
    const entrada = integCache.get(`${tipo}:${feature.id}`);
    if (!entrada || entrada.ocupado) return;
    entrada.ocupado = clave;
    repintarIntegracion(tipo, feature.id);
    try {
      await tarea(entrada);
    } catch (err) {
      acciones.integracion.aviso(err.message);
    } finally {
      try {
        if (releer) {
          // Un vínculo o un cliente nuevo cambian también lo que muestran otras fichas
          // (la caja, el cliente, los dudosos): se vuelven a leer cuando se abran.
          for (const e of integCache.values()) if (e !== entrada) e.cuando = 0;
          const actual = red.state.elementos.get(feature.id);
          if (actual) await cargarIntegracion(actual, { pintar: false });
        }
      } finally {
        entrada.ocupado = null;
        repintarIntegracion(tipo, feature.id);
      }
    }
  }

  function medirIntegracion(feature) {
    const tipo = feature.properties.tipo;
    return accionIntegracion(feature, 'medir', async (entrada) => {
      const res = await acciones.integracion.medir(tipo, feature.id);
      const lista = (tipo === 'nap' ? entrada.datos?.contratos : [entrada.datos?.contrato]) ?? [];
      for (const c of lista) {
        const m = c ? res.medidas?.[c.id] : null;
        if (!m) continue;
        if (m.error) c.vivoError = m.error;
        else Object.assign(c, { vivo: m, vivoError: null });
      }
      const n = Object.values(res.medidas ?? {}).filter((m) => !m.error).length;
      acciones.integracion.toast(n ? `${plural(n, 'ONT medida', 'ONTs medidas')} en vivo` : 'Wispro no devolvió ninguna medida');
    }, { releer: false });
  }

  function importarIntegracion(feature, ids) {
    return accionIntegracion(feature, `importar:${ids.join(',')}`, async () => {
      const res = await acciones.integracion.importar(feature.id, ids);
      if (!res) return;
      const n = res.elementos.length;
      const motivos = [...new Set((res.omitidos ?? []).map((o) => o.motivo))];
      const extra = res.omitidos?.length ? ` · ${plural(res.omitidos.length, 'no se agregó', 'no se agregaron')}: ${motivos.join('; ')}` : '';
      acciones.integracion.toast(`${n ? `${plural(n, 'cliente agregado', 'clientes agregados')} al mapa` : 'No se agregó ningún cliente'}${extra}`);
    });
  }

  function vincularCaja(feature, nap) {
    return accionIntegracion(feature, `caja:${nap.id}`, async () => {
      await acciones.integracion.vincularNap(feature, nap);
      acciones.integracion.toast(`${feature.properties.nombre || 'La caja'} quedó vinculada con ${nap.nombre} de Wispro`);
    });
  }

  // Confirma que un cliente del mapa es el de un contrato (queda vinculado).
  const numeroDe = (contrato) => (Number.isFinite(contrato.numero) ? ` #${contrato.numero}` : '');

  function confirmarCliente(feature, clienteId, contrato) {
    return accionIntegracion(feature, `confirmar:${contrato.id}:${clienteId}`, async () => {
      const res = await acciones.integracion.vincularCliente(clienteId, contrato.id);
      if (!res) return;
      acciones.integracion.toast(`${res.elemento?.properties?.nombre || 'El cliente'} quedó vinculado con el contrato${numeroDe(contrato)} de Wispro`);
    });
  }

  // Un «No es» tocado sin querer: el contrato se vuelve a considerar para este cliente.
  function reconsiderarContrato(feature, contrato) {
    return accionIntegracion(feature, `reconsiderar:${contrato.id}`, async () => {
      const res = await acciones.integracion.desvincularCliente(feature.id, contrato.id, { deshacer: true });
      if (res) acciones.integracion.toast(`Se vuelve a considerar el contrato${numeroDe(contrato)}`);
    });
  }

  // Un cliente del mapa no es el de ese contrato: se deshace el vínculo (si lo había)
  // y no se lo vuelve a proponer.
  function descartarCliente(feature, clienteId, contrato) {
    return accionIntegracion(feature, `descartar:${contrato.id}:${clienteId}`, async () => {
      const res = await acciones.integracion.desvincularCliente(clienteId, contrato.id);
      if (!res) return;
      acciones.integracion.toast(`Listo: ${res.elemento?.properties?.nombre || 'el cliente'} no es el contrato${numeroDe(contrato)} de Wispro`);
    });
  }

  function vistaCandidatas(feature, d, entrada) {
    const cambiando = Boolean(d.nap);
    const texto = d.perdida
      ? 'La NAP de Wispro vinculada a esta caja ya no existe. ¿Cuál es ahora?'
      : cambiando ? '¿Con qué NAP de Wispro se corresponde esta caja?' : 'Esta caja no aparece en Wispro con ese nombre. ¿Es alguna de estas?';
    const lista = d.candidatas?.length
      ? h('ul.integ-candidatas', {}, ...d.candidatas.map((n) => {
        const b = boton('', () => vincularCaja(feature, n), { class: 'enlace', 'aria-pressed': String(d.nap?.id === n.id) });
        const detalle = [n.distancia_m !== null ? `a ${formatLargo(n.distancia_m)}` : 'sin ubicación', plural(n.contratos, 'contrato', 'contratos'), n.olt,
          entrada.ocupado === `caja:${n.id}` ? 'vinculando…' : null];
        b.append(h('strong', { text: n.nombre }), h('small', { text: detalle.filter(Boolean).join(' · ') }));
        return h('li', {}, b);
      }))
      : h('p.ficha-sub', { text: 'No hay NAPs de Wispro a menos de 1,5 km ni con un nombre parecido. Revisá el nombre de la caja o su ubicación en Wispro.' });
    return [
      cabeceraInteg('En Wispro', cambiando ? boton('Cancelar', () => {
        // Lo que esté llegando con las candidatas ya no vale.
        Object.assign(entrada, { candidatas: false, pedidos: entrada.pedidos + 1, cargando: null });
        repintarIntegracion('nap', feature.id);
      }, { class: 'integ-mini' }) : null),
      errorAlActualizar(entrada),
      h('p', { text: texto }),
      lista,
    ];
  }

  function avisosNap(d, virtual, est, pons) {
    const avisos = [];
    const leido = d.panel?.leido;
    if (d.configurada?.panel && leido && I.viejo(leido)) {
      avisos.push(`El panel de la OLT no lee la OLT desde el ${formatFecha(leido)}: las potencias son de ese momento.`
        + (d.configurada?.wispro ? ' «Medir ahora» las lee en vivo por Wispro.' : ''));
    }
    if (est.fuera.length && est.fuera.length === est.conLectura && est.conLectura >= 2) {
      avisos.push('Todas las ONTs de la caja están sin señal: el corte está antes de la caja (la fibra que llega o el splitter).');
    } else if (est.fuera.length) {
      avisos.push(`Sin señal: ${est.fuera.map((c) => c.cliente || `#${c.numero}`).join(', ')}.`);
    }
    for (const g of est.juntas) {
      const causas = [...new Set(g.items.map((x) => x.causa).filter(Boolean))];
      const luz = causas.length && causas.every((x) => /gasp/i.test(x));
      avisos.push(`${plural(new Set(g.items.map((x) => x.id)).size, 'ONT', 'ONTs')} se cayeron juntas el ${formatFecha(new Date(g.desde).toISOString())}`
        + `${causas.length ? ` (${causas.join(', ')})` : ''}: ${luz ? 'parece un corte de luz.' : 'el problema estuvo antes de la caja.'}`);
    }
    if (Number.isFinite(virtual?.diferencia) && virtual.diferencia <= -I.DESVIO_DB) {
      avisos.push(`En las bocas hay ${formatDb(-virtual.diferencia)} menos de lo que estima la carta: algo pierde de más antes de la caja (empalmes, conectores o un splitter distinto del cargado).`);
    } else if (Number.isFinite(virtual?.diferencia) && virtual.diferencia >= I.DESVIO_DB) {
      avisos.push(`En las bocas hay ${formatDb(virtual.diferencia)} más de lo que estima la carta: revisá la potencia de la OLT y los splitters cargados.`);
    }
    // Lo de cada cliente, junto: llega bajo, varía o viene bajando.
    const porCliente = new Map();
    const anotar = (id, nombre, texto) => {
      if (!porCliente.has(id)) porCliente.set(id, { nombre: nombre || 'Un cliente', textos: [] });
      porCliente.get(id).textos.push(texto);
    };
    for (const f of virtual?.bajas ?? []) anotar(f.id, f.cliente, `llega ${formatDb(virtual.boca - f.boca)} por debajo del resto`);
    const enPeriodo = I.semanaCompleta(est.desde) ? 'en la semana' : `desde el ${formatFecha(new Date(est.desde).toISOString())}`;
    for (const x of est.inestables) anotar(x.id, x.cliente, `varió ${formatDb(x.rango)} ${enPeriodo}`);
    for (const x of est.bajando) anotar(x.id, x.cliente, `viene bajando ${formatDb(-x.ritmo)} por semana`);
    for (const { nombre, textos } of porCliente.values()) {
      const lista = textos.length > 1 ? `${textos.slice(0, -1).join(', ')} y ${textos.at(-1)}` : textos[0];
      avisos.push(`${nombre}: ${lista}. Revisá su bajada y sus conectores.`);
    }
    if (pons.size > 1) {
      avisos.push(`Los clientes de esta caja están en ${pons.size} puertos PON: ${[...pons].map(([p, n]) => `${p} (${n})`).join(', ')}.`);
    } else if (pons.size === 1 && d.nap.fbp && !mismoPon(d.nap.fbp, [...pons.keys()][0])) {
      avisos.push(`En Wispro la caja figura en ${d.nap.olt ?? 'su OLT'} ${d.nap.fbp}, pero sus ONTs están en ${[...pons.keys()][0]}.`);
    }
    return avisos;
  }

  // Un cliente del mapa, para ir a su ficha; varios van separados por comas (la
  // coma queda pegada al nombre, no al principio de la línea siguiente).
  const enlaceCliente = (ref) => boton(ref.nombre || 'Cliente sin nombre', () => acciones.seleccionar('elemento', ref.id), { class: 'integ-enlace' });
  const enlacesClientes = (refs) => refs.flatMap((r, i) => (i < refs.length - 1 ? [h('span.junto', {}, enlaceCliente(r), ','), ' '] : [enlaceCliente(r)]));

  // Lo que va en la columna de la potencia: corto, para que entre al lado del nombre.
  function textoPotencia(c, m) {
    if (m && Number.isFinite(m.rx)) return formatDbm(m.rx);
    if (m && m.estado && m.estado !== 'online') return 'sin señal';
    return c.sn ? 'sin lectura' : 'sin ONT en Wispro';
  }

  // Dónde está en el mapa el cliente de un contrato, o por qué no está.
  // Cómo coincide un cliente del mapa con un contrato: "por el n.º de abonado, a 4,4 km".
  const comoCoincide = (x) => [POR[x.por] ?? 'por un dato que coincide', x.lejos_m ? `a ${formatLargo(x.lejos_m)}` : null]
    .filter(Boolean).join(', ');

  // Dudosos que coinciden solo lejos (a más de 2 km): no frenan agregar el contrato al mapa.
  const soloLejos = (t) => Boolean(t?.dudosos?.length && t.dudosos.every((x) => x.lejos_m));

  // "Es este" (queda vinculado) y "No es" (no se lo vuelve a proponer) para un
  // cliente del mapa que podría ser el de un contrato. "No es" no se ofrece si lo
  // que coincide es la ONT o el n.º de contrato cerca: eso se corrige en el dato.
  function botonesDuda(feature, entrada, contrato, ref, { si = 'Es este', haciendo = 'Vinculando…', etiquetaSi, etiquetaNo, por, lejos }) {
    const descartable = DEBIL.has(por) || Boolean(lejos);
    return h('span.integ-botones', {},
      botonAccion(entrada, `confirmar:${contrato.id}:${ref.id}`, si, haciendo, () => confirmarCliente(feature, ref.id, contrato),
        { class: 'integ-mini', 'aria-label': etiquetaSi }),
      descartable
        ? botonAccion(entrada, `descartar:${contrato.id}:${ref.id}`, 'No es', 'Quitando…', () => descartarCliente(feature, ref.id, contrato),
          { class: 'integ-mini', 'aria-label': etiquetaNo })
        : null);
  }

  function enElMapa(feature, entrada, c) {
    const t = c.traza;
    const quien = c.cliente || (Number.isFinite(c.numero) ? `el contrato #${c.numero}` : 'este contrato');
    if (t?.id) {
      const nombre = t.nombre || 'el cliente del mapa';
      const dudas = DEBIL.has(t.por)
        ? botonesDuda(feature, entrada, c, t, { si: 'Confirmar', haciendo: 'Confirmando…', por: t.por,
          etiquetaSi: `Confirmar que ${nombre} es ${quien}`, etiquetaNo: `${nombre} no es ${quien}` })
        : null;
      return h('span.integ-falta', {}, h('span', {}, 'En el mapa: ', enlaceCliente(t), POR[t.por] ? h('small', { text: ` (${POR[t.por]})` }) : null), dudas);
    }
    if (t?.repetidos) {
      return h('span.integ-repetido', {}, `Está ${t.repetidos.length} veces en el mapa${POR[t.por] ? ` (${POR[t.por]})` : ''}: `,
        ...enlacesClientes(t.repetidos), '. Borrá el que sobra.');
    }
    if (t?.dudosos) {
      const agregar = soloLejos(t) && c.ubicacion && !c.lejos_m
        ? botonAccion(entrada, `importar:${c.id}`, 'Agregar al mapa', 'Agregando…', () => importarIntegracion(feature, [c.id]),
          { class: 'integ-mini', 'aria-label': `Agregar al mapa a ${quien}` })
        : null;
      return h('div.integ-dudosos', {},
        h('span', { text: 'En el mapa podría ser:' }),
        h('ul', {}, ...t.dudosos.map((x) => {
          const nombre = x.nombre || 'Ese cliente del mapa';
          return h('li', {},
            h('span', {}, enlaceCliente(x), h('small', { text: ` (${comoCoincide(x)})` })),
            botonesDuda(feature, entrada, c, x, { por: x.por, lejos: x.lejos_m, etiquetaSi: `${nombre} es ${quien}`, etiquetaNo: `${nombre} no es ${quien}` }));
        })),
        agregar ? h('span.integ-falta', {}, h('span', { text: 'Si no es ninguno:' }), agregar) : null);
    }
    if (c.lejos_m) return h('span', { text: `No está en el mapa: su ubicación en Wispro está a ${formatLargo(c.lejos_m)} de la caja` });
    if (c.ubicacion) {
      return h('span.integ-falta', {}, h('span', { text: 'No está en el mapa' }),
        botonAccion(entrada, `importar:${c.id}`, 'Agregar al mapa', 'Agregando…', () => importarIntegracion(feature, [c.id]),
          { class: 'integ-mini', 'aria-label': `Agregar al mapa a ${quien}` }));
    }
    return h('span', { text: 'No está en el mapa y Wispro no tiene su ubicación' });
  }

  function filaContrato(feature, entrada, c) {
    const m = I.medidaVigente(c);
    const nivel = I.nivelDe(m);
    const sinSenal = Boolean(m && !Number.isFinite(m.rx) && m.estado && m.estado !== 'online');
    const detalle = [
      c.sn ? `ONT ${c.sn}` : null,
      m?.interfaz,
      sinSenal ? m.causa : null,
      sinSenal && Number.isFinite(m.rx_ultima) ? `tenía ${formatDbm(m.rx_ultima)}` : null,
      m?.fuente === 'wispro' ? `en vivo ${I.haceCuanto(m.cuando)}` : null,
      c.vivoError ? `en vivo: ${c.vivoError}` : null,
    ].filter(Boolean).join(' · ');
    return h('li.integ-contrato', {},
      h('div.integ-linea', {},
        h('span.integ-nombre', {}, h('strong', { text: c.cliente || 'Sin nombre' }),
          Number.isFinite(c.numero) ? h('small', { text: ` #${c.numero}` }) : null,
          c.estado && c.estado !== 'enabled' ? h('span.chip', { text: ESTADO_CONTRATO[c.estado] ?? c.estado }) : null),
        h('span.integ-pot', {}, h('span.integ-num', { text: textoPotencia(c, m) }),
          nivel && Number.isFinite(m?.rx) ? h(`span.nivel.${nivel.nivel}`, { text: nivel.texto }) : null)),
      h('div.integ-linea.integ-sub', {}, enElMapa(feature, entrada, c), detalle ? h('small', { text: detalle }) : null));
  }

  // Orden: sin señal primero, después de la peor potencia a la mejor, y al final los que no tienen lectura.
  function ordenContratos(contratos) {
    const clave = (c) => {
      const m = I.medidaVigente(c);
      if (m && !Number.isFinite(m.rx) && m.estado && m.estado !== 'online') return [0, 0];
      if (m && Number.isFinite(m.rx)) return [1, m.rx];
      return [2, 0];
    };
    return [...contratos].sort((a, b) => {
      const [x, y] = [clave(a), clave(b)];
      return x[0] - y[0] || x[1] - y[1] || String(a.cliente).localeCompare(String(b.cliente), 'es');
    });
  }

  // Dónde tiene Wispro la caja, comparado con el mapa: si no la tiene, se copian las
  // coordenadas del mapa para cargarlas en Wispro; si está en otro lugar, se puede traer
  // la caja a la ubicación de Wispro (o copiar la del mapa para corregir Wispro).
  function ubicacionWispro(feature, nap) {
    const aca = feature.geometry.coordinates;
    const nombre = nap.nombre || 'la NAP';
    const copiarAca = (texto) => boton(texto, (ev) => copiar(textoCoordenadas(aca),
      `Coordenadas de ${feature.properties.nombre || 'la caja'} copiadas: pegalas en ${nombre} de Wispro`, ev.currentTarget.parentElement),
    { class: 'integ-mini', title: 'Copiar latitud y longitud del mapa, para cargarlas en Wispro' });
    if (!nap.ubicacion) {
      return h('div.integ-ubicacion', {},
        h('p.ficha-sub', { text: `Wispro no tiene la ubicación de ${nombre}.` }),
        h('div.integ-ubicacion-acciones', {}, copiarAca('Copiar coordenadas para Wispro')));
    }
    const lejos = metrosEntre(aca, nap.ubicacion);
    if (lejos < MISMO_LUGAR_M) return h('p.ficha-nota', { text: 'Está en el mismo lugar que en Wispro.' });
    const enCurso = { v: false };
    const traer = boton('Llevar a la ubicación de Wispro', async (ev) => {
      if (enCurso.v) return;
      enCurso.v = true;
      ev.currentTarget.disabled = true;
      ev.currentTarget.textContent = 'Moviendo…';
      try {
        await acciones.llevarA(feature, nap.ubicacion);
      } finally {
        enCurso.v = false;
      }
    }, { class: 'integ-mini', title: `Mover la caja (y los cables pegados a ella) a ${textoCoordenadas(nap.ubicacion)}` });
    return h('div.integ-ubicacion', {},
      h('p.ficha-sub', { text: `En Wispro está a ${formatLargo(lejos)} de acá (${textoCoordenadas(nap.ubicacion)}).` }),
      h('div.integ-ubicacion-acciones', {}, traer, copiarAca('Copiar las del mapa para Wispro')));
  }

  function vistaNap(feature, entrada) {
    const d = entrada.datos;
    const errores = d.errores?.length ? h('ul.integ-errores', {}, ...d.errores.map((e) => h('li', { text: e }))) : null;
    const actualizar = boton(entrada.cargando ? 'Actualizando…' : 'Actualizar', () => cargarIntegracion(feature, { refrescar: true, avisar: true }),
      { disabled: Boolean(entrada.cargando) });
    if (!d.configurada?.wispro) {
      return [cabeceraInteg('En Wispro'),
        h('p.ficha-sub', { text: 'Esta red no está conectada con Wispro, así que no se sabe qué clientes tiene esta caja. Se conecta en el servidor con el comando integraciones.' })];
    }
    if (!d.wispro) return [cabeceraInteg('En Wispro'), errorAlActualizar(entrada), errores, botones(actualizar)];
    if (!d.nap || entrada.candidatas) return [...vistaCandidatas(feature, d, entrada), errores];

    const s = red.state;
    const contratos = d.contratos ?? [];
    const virtual = I.medicionVirtual(s, feature, contratos);
    const est = I.estabilidad(contratos);
    const pons = I.puertosPon(contratos);
    const avisos = avisosNap(d, virtual, est, pons);
    // "Sin caídas" solo si el panel está al día y llegó la semana de cada ONT que tiene.
    const conSemana = contratos.some((c) => c.historia?.tendencia?.muestras > 0);
    const historiaCompleta = contratos.every((c) => c.medida?.panel_id === undefined || c.medida?.panel_id === null || c.historia);
    const periodo = I.semanaCompleta(est.desde) ? 'en los últimos 7 días' : `desde el ${formatFecha(new Date(est.desde).toISOString())}`;
    const bien = !avisos.length && conSemana && historiaCompleta && !I.viejo(d.panel?.leido) && !est.caidas.length
      ? `Sin caídas ${periodo}.` : null;
    const faltan = contratos.filter((c) => (!c.traza || soloLejos(c.traza)) && c.ubicacion && !c.lejos_m);

    const cambiar = boton('Cambiar', () => cargarIntegracion(feature, { candidatas: true }),
      { class: 'integ-mini', title: 'Vincular esta caja con otra NAP de Wispro', disabled: Boolean(entrada.cargando) });
    const sub = [plural(contratos.length, 'contrato', 'contratos'), d.nap.olt, d.nap.fbp,
      d.nap.por === 'nombre' ? 'encontrada por el nombre' : null].filter(Boolean).join(' · ');
    let medida = null;
    if (virtual) {
      const rango = virtual.filas.length > 1 ? `, entre ${formatDbm(virtual.max)} y ${formatDbm(virtual.min)}` : '';
      medida = h('div.integ-medida', {},
        h('p.integ-valor', {}, h('strong', { text: `≈ ${formatDbm(virtual.boca)}` }), h('span', { text: 'en las bocas de la caja' })),
        h('p.ficha-sub', { text: `Medición virtual con ${plural(virtual.filas.length, 'ONT', 'ONTs')}${rango}.` }),
        virtual.diferencia !== null && Math.abs(virtual.diferencia) < I.DESVIO_DB
          ? h('p.integ-comparacion', { text: textoComparacion(virtual.diferencia, virtual.estimada) }) : null);
    } else if (contratos.length) {
      medida = h('p.ficha-sub', { text: d.configurada?.panel || d.configurada?.wispro
        ? 'Todavía no hay potencias de las ONTs de esta caja para la medición virtual.'
        : 'Sin potencias: la red no está conectada con el panel de la OLT.' });
    }
    const medir = contratos.some((c) => c.sn)
      ? botonAccion(entrada, 'medir', 'Medir ahora', 'Midiendo…', () => medirIntegracion(feature),
        { title: 'Lee en vivo, por Wispro, la potencia de cada ONT de la caja' })
      : null;
    let agregar = null;
    if (faltan.length) {
      const ids = faltan.map((c) => c.id);
      agregar = botonAccion(entrada, `importar:${ids.join(',')}`,
        faltan.length === 1 ? 'Agregar al mapa el que falta' : `Agregar al mapa los ${faltan.length} que faltan`, 'Agregando…',
        () => importarIntegracion(feature, ids), { class: 'primario' });
    }
    const leidos = [`Wispro: ${I.haceCuanto(d.wispro.leido)}`];
    if (d.panel?.leido) leidos.push(`panel de la OLT: lecturas del ${formatFecha(d.panel.leido)}`);
    return [
      cabeceraInteg(`En Wispro: ${d.nap.nombre}`, cambiar),
      h('p.ficha-sub', { text: sub }),
      ubicacionWispro(feature, d.nap),
      errorAlActualizar(entrada),
      medida,
      avisos.length || bien ? h('ul.integ-avisos', {}, ...avisos.map((t) => h('li', { text: t })), bien ? h('li.bien', { text: bien }) : null) : null,
      errores,
      contratos.length
        ? h('ul.integ-contratos', { 'aria-label': 'Contratos de la caja en Wispro' }, ...ordenContratos(contratos).map((c) => filaContrato(feature, entrada, c)))
        : h('p.ficha-sub', { text: 'Wispro no tiene contratos en esta caja.' }),
      botones(agregar, medir, actualizar),
      h('p.ficha-nota', { text: `${leidos.join(' · ')}. La medición virtual suma a la potencia de cada ONT lo que pierde su bajada (conectores y fibra).` }),
    ];
  }

  // Contratos de Wispro que podrían ser de este cliente (coincide un dato, pero no
  // alcanza para darlo por hecho): se confirma con un toque.
  function vistaPosibles(feature, entrada, posibles) {
    return h('div.integ-dudosos', {},
      h('p', { text: posibles.length === 1 ? '¿Es este su contrato?' : '¿Es alguno de estos su contrato?' }),
      h('ul', {}, ...posibles.map((p) => {
        const cual = `El contrato${numeroDe(p)} de ${p.cliente || 'Wispro'}`;
        return h('li', {},
          h('span', {}, h('strong', { text: p.cliente || 'Sin nombre' }), Number.isFinite(p.numero) ? h('small', { text: ` #${p.numero}` }) : null,
            h('small', { text: ` · ${[p.nap_nombre, comoCoincide(p)].filter(Boolean).join(' · ')}` })),
          botonesDuda(feature, entrada, p, { id: feature.id },
            { por: p.por, lejos: p.lejos_m, etiquetaSi: `${cual} es el de este cliente`, etiquetaNo: `${cual} no es el de este cliente` }));
      })));
  }

  // Contratos con los que coincide algún dato del cliente pero que en el mapa son de
  // otro: puede ser el mismo cliente dibujado dos veces.
  const DATO = { vinculado: 'Su vínculo', ont: 'Su ONT', contrato: 'Su n.º de contrato', abonado: 'Su n.º de abonado', nombre: 'Su nombre' };
  function vistaOcupados(ocupados) {
    return h('div.integ-dudosos', {},
      h('ul', {}, ...ocupados.map((o) => h('li', {}, h('span', {},
        `${DATO[o.por] ?? 'Un dato'} coincide con el contrato${numeroDe(o)} de ${o.cliente || 'Wispro'}, que en el mapa es `,
        ...enlacesClientes(o.en_mapa), '.')))),
      h('p.ficha-nota', { text: 'Si es el mismo cliente, borrá uno de los dos; si no, corregí el dato en su ficha.' }));
  }

  // Los contratos marcados «No es» en este cliente: se puede deshacer (un toque sin querer).
  function vistaDescartados(feature, entrada, descartados) {
    return h('div.integ-descartados', {},
      h('p.ficha-nota', { text: 'Marcados «No es» (no se proponen para este cliente):' }),
      h('ul', {}, ...descartados.map((x) => h('li', {},
        h('span', { text: x.numero === undefined ? 'Un contrato que ya no está en Wispro' : `Contrato${numeroDe(x)} de ${x.cliente || 'Wispro'}` }),
        botonAccion(entrada, `reconsiderar:${x.id}`, 'Deshacer', 'Deshaciendo…', () => reconsiderarContrato(feature, x),
          { class: 'integ-mini', 'aria-label': `Volver a considerar el contrato${numeroDe(x)} para este cliente` })))));
  }

  function vistaCliente(feature, entrada) {
    const d = entrada.datos;
    const s = red.state;
    const c = d.contrato;
    const m = I.medidaVigente({ medida: d.medida, vivo: c?.vivo });
    const errores = d.errores?.length ? h('ul.integ-errores', {}, ...d.errores.map((e) => h('li', { text: e }))) : null;
    const actualizar = boton(entrada.cargando ? 'Actualizando…' : 'Actualizar', () => cargarIntegracion(feature, { refrescar: true, avisar: true }),
      { disabled: Boolean(entrada.cargando) });
    const posibles = d.posibles?.length ? vistaPosibles(feature, entrada, d.posibles) : null;
    const ocupados = d.ocupados?.length ? vistaOcupados(d.ocupados) : null;
    const descartados = d.descartados?.length ? vistaDescartados(feature, entrada, d.descartados) : null;
    // "No aparece" solo si Wispro se pudo leer (si falló, se ve el error) y no hay otra explicación.
    let noAparece = null;
    if (!c && d.wispro && posibles) noAparece = 'No está vinculado con ningún contrato de Wispro, pero hay datos que coinciden.';
    else if (!c && d.wispro && !ocupados) {
      noAparece = 'Este cliente no aparece en Wispro: no coinciden su ONT ni su n.º de contrato o de abonado, y no hay un contrato con su nombre cerca. Anotá alguno de esos datos en su ficha.';
    }
    if (!c && !m) {
      const texto = noAparece ?? (d.configurada?.panel && !d.configurada?.wispro
        ? 'El panel de la OLT no tiene la ONT de este cliente: anotá su número de serie en el campo ONT.' : null);
      return [cabeceraInteg('En Wispro'), errorAlActualizar(entrada), texto ? h('p.ficha-sub', { text: texto }) : null, posibles, ocupados,
        errores, botones(actualizar), descartados];
    }
    const nivel = I.nivelDe(m);
    const datos = h('dl.ficha-datos.integ-datos', {},
      c ? fila('Contrato', [`#${c.numero ?? '—'}`, ESTADO_CONTRATO[c.estado] ?? c.estado].filter(Boolean).join(' · ')) : null,
      c ? fila('Titular', c.cliente) : null,
      c && POR[c.por] ? fila('Encontrado', POR[c.por]) : null,
      c?.nap_nombre ? fila('NAP en Wispro', c.nap_nombre) : null,
      c?.sn || m?.sn ? fila('ONT', [c?.sn ?? m?.sn, m?.interfaz, m?.olt].filter(Boolean).join(' · ')) : null);
    let medida = null;
    if (m) {
      const cuando = m.fuente === 'wispro'
        ? `Medida en vivo por Wispro ${I.haceCuanto(m.cuando)}.`
        : `Lectura del panel de la OLT del ${formatFecha(m.cuando)} (${I.haceCuanto(m.cuando)}).`;
      // Lo que estima la carta para esta ONT, si el pelo llega a una OLT con su potencia cargada.
      const con = F.conexionCliente(s, feature);
      const pot = con?.origen?.motivo === 'olt' ? F.potencias(s, F.recorrido(s, feature.id, con.ext)) : null;
      const comp = pot?.llega !== null && pot?.llega !== undefined && Number.isFinite(m.rx)
        ? textoComparacion(m.rx - pot.llega, pot.llega, { ont: true }) : null;
      const sinSenal = !Number.isFinite(m.rx);
      medida = h('div.integ-medida', {},
        h('p.integ-valor', {}, h('strong', { text: sinSenal ? 'sin señal' : formatDbm(m.rx) }),
          nivel && !sinSenal ? h(`span.nivel.${nivel.nivel}`, { text: nivel.texto }) : null),
        h('p.ficha-sub', { text: [cuando, sinSenal && m.causa ? `Causa: ${m.causa}.` : null,
          sinSenal && Number.isFinite(m.rx_ultima) ? `Tenía ${formatDbm(m.rx_ultima)}.` : null].filter(Boolean).join(' ') }),
        comp ? h('p.integ-comparacion', { text: comp }) : null);
    } else if (c?.vivoError) {
      medida = h('p.ficha-sub', { text: `En vivo: ${c.vivoError}.` });
    }
    const historia = d.historia;
    const tend = historia?.tendencia;
    const lineas = [];
    const est = I.estabilidad([{ id: c?.id ?? 'x', cliente: '', medida: d.medida, historia }]);
    // Si el panel estuvo sin leer, la serie empieza hace poco: se dice desde cuándo.
    const completa = I.semanaCompleta(est.desde);
    const desdeTexto = completa ? '' : `desde el ${formatFecha(new Date(est.desde).toISOString())}`;
    if (tend && Number.isFinite(tend.rx_min) && Number.isFinite(tend.rx_max) && tend.muestras) {
      const ritmo = I.ritmoSemanal(tend);
      lineas.push(`${completa ? 'En 7 días' : `Desde el ${formatFecha(new Date(est.desde).toISOString())}`}: entre ${formatDbm(tend.rx_max)} y ${formatDbm(tend.rx_min)} (${plural(tend.muestras, 'lectura', 'lecturas')})`
        + (Number.isFinite(ritmo) && Math.abs(ritmo) >= 0.05
          ? `; ${ritmo < 0 ? 'baja' : 'sube'} ${formatDb(Math.abs(ritmo))} por semana.` : '.'));
    }
    if (est.caidas.length) {
      const ultimas = est.caidas.slice(-3).reverse().map((x) => `${formatFecha(new Date(x.t).toISOString())}${x.causa ? ` (${x.causa})` : ''}`);
      lineas.push(`${plural(est.caidas.length, 'caída', 'caídas')} ${completa ? 'en 7 días' : desdeTexto}: ${ultimas.join(', ')}${est.caidas.length > 3 ? '…' : ''}.`);
    } else if (tend?.muestras > 0 && !I.viejo(d.panel?.leido)) lineas.push(`Sin caídas ${completa ? 'en los últimos 7 días' : desdeTexto}.`);
    const avisos = [];
    // La lectura es vieja si el panel dejó de leer la OLT (una ONT apagada tiene su última lectura vieja, y está bien).
    if (m?.fuente === 'panel' && d.panel?.leido && I.viejo(d.panel.leido)) {
      avisos.push([`El panel de la OLT no lee la OLT desde el ${formatFecha(d.panel.leido)}: esta lectura es de ese momento.`]);
    }
    if (c?.repetidos?.length) {
      avisos.push(['Este contrato también está en el mapa como ', ...enlacesClientes(c.repetidos), '. Borrá el que sobra.']);
    }
    const medir = c?.sn && d.configurada?.wispro
      ? botonAccion(entrada, 'medir', 'Medir ahora', 'Midiendo…', () => medirIntegracion(feature), { title: 'Lee en vivo, por Wispro, la potencia de esta ONT' })
      : null;
    // Lo encontrado por el abonado o el nombre se confirma (o se descarta); lo demás
    // también se puede deshacer si no es su contrato.
    let confirmar = null;
    let noEs = null;
    if (c && DEBIL.has(c.por)) {
      confirmar = h('div.integ-confirmar', {},
        h('p', { text: `El contrato se encontró ${POR[c.por]}. ¿Es el de este cliente?` }),
        botonesDuda(feature, entrada, c, { id: feature.id }, { si: 'Sí, es su contrato', haciendo: 'Vinculando…', por: c.por,
          etiquetaSi: `El contrato${numeroDe(c)} es el de este cliente`, etiquetaNo: `El contrato${numeroDe(c)} no es el de este cliente` }));
    } else if (c?.por === 'ont' || c?.por === 'contrato') {
      // Lo encontró un dato que se anotó en la ficha: si está mal, se corrige el dato.
      noEs = h('p.ficha-nota', { text: c.por === 'ont'
        ? 'Se encontró por la ONT anotada en su ficha: si no es su contrato, corregila con «Editar».'
        : 'Se encontró por el n.º de contrato anotado en su ficha: si no es su contrato, corregilo con «Editar».' });
    } else if (c) {
      noEs = h('p.ficha-nota.integ-no-es', {}, 'Si este no es su contrato: ',
        botonAccion(entrada, `descartar:${c.id}:${feature.id}`, 'No es su contrato', 'Quitando…', () => descartarCliente(feature, feature.id, c),
          { class: 'integ-mini' }));
    }
    return [
      cabeceraInteg('En Wispro'),
      errorAlActualizar(entrada),
      datos,
      confirmar,
      medida,
      lineas.length ? h('p.integ-historia', { text: lineas.join(' ') }) : null,
      avisos.length ? h('ul.integ-avisos', {}, ...avisos.map((partes) => h('li', {}, ...partes))) : null,
      noAparece ? h('p.ficha-sub', { text: noAparece }) : null,
      posibles,
      ocupados,
      errores,
      botones(medir, actualizar),
      noEs,
      descartados,
    ];
  }

  // Las bocas de una caja y cómo reciben sus clientes (lo mismo que en la lista de cajas de la OLT).
  function filasCaja(feature) {
    acciones.senal?.pedir(); // las lecturas, aunque la señal del mapa esté apagada
    const caja = acciones.senal?.caja?.(feature.id) ?? null;
    // El puerto de la OLT al que pega: el de sus ONTs, lo anotado o lo de Wispro (0.20.0).
    const pon = acciones.senal?.pon?.(feature.id) ?? ponDeNap({ anotado: feature.properties.datos?.pon });
    const filaPon = pon.pon
      ? fila('Puerto PON', textoPon(pon), pon.aviso ? h('small.ficha-pon-aviso', { text: ` ${pon.aviso}` }) : null)
      : fila('Puerto PON', 'sin dato: anotalo al editar la NAP');
    return [filaPon, fila('Bocas libres', I.textoBocas(caja)), fila('Sus clientes', I.textoClientesCaja(caja))];
  }

  function verElemento(feature) {
    // Al abrir la ficha de otra cosa, una caja que estaba eligiendo su NAP de Wispro
    // ("Cambiar") vuelve a su vista normal.
    if (!mostrando(feature.id)) {
      const e = integCache.get(`nap:${feature.id}`);
      if (e) e.candidatas = false;
    }
    const props = feature.properties;
    const def = ELEMENTOS[props.tipo] ?? { label: props.tipo, nombre: props.tipo };
    const datos = props.datos ?? {};
    const [lng, lat] = feature.geometry.coordinates;
    const pegados = red.cablesPegados(feature.id);
    const conCarta = F.CON_CARTA.has(props.tipo);
    const carta = conCarta ? resumenCarta(feature) : null;
    const s = red.state;

    let conexion = null;
    if (props.tipo === 'cliente') {
      const con = F.conexionCliente(s, feature);
      if (con) {
        const donde = F.nombreElemento(s, con.union.elemento);
        const origen = con.origen?.motivo === 'olt' ? s.equipos.get(con.origen.equipo) : null;
        // Potencia que debería llegar según la carta, y cómo se compara con la medida.
        const pot = origen ? F.potencias(s, F.recorrido(s, feature.id, con.ext)) : null;
        const medida = Number.isFinite(datos.potencia) ? datos.potencia : null;
        let estimada = null;
        if (pot?.llega !== null && pot?.llega !== undefined) {
          let comparacion = '';
          if (medida !== null) {
            // Con más de 3 dB menos de lo esperable, algo pierde de más en el camino.
            const dif = medida - pot.llega;
            if (Math.abs(dif) < 1.5) comparacion = ' · la medida coincide';
            else if (dif <= -3) comparacion = ` · la medida está ${formatDb(-dif)} por debajo: revisá conectores y empalmes`;
            else comparacion = ` · la medida está ${formatDb(Math.abs(dif))} ${dif < 0 ? 'por debajo' : 'por encima'}`;
          }
          estimada = h('p.ficha-sub', { text: `Potencia estimada en la ONT: ≈ ${formatDbm(pot.llega)}${comparacion}` });
        }
        conexion = h('div.ficha-conexion', {},
          h('p', {}, h('strong', { text: `${donde} · ${F.etiquetaExtremo(s, con.union.a)}` })),
          h('p.ficha-sub', { text: origen
            ? `Llega desde ${F.etiquetaPuerto(origen, 's', con.origen.puerto, F.nombreOlt(s, origen))} (${F.nombreElemento(s, con.origen.elemento)}).`
            : 'Según la carta de empalme. Del otro lado el pelo todavía no llega a una OLT.' }),
          estimada,
          botones(boton('Ver recorrido', () => acciones.verRecorrido(feature.id, con.ext))));
      }
    }

    const viejos = Object.entries(CAMPOS_VIEJOS).map(([k, l]) => fila(l, datos[k]));
    const detalle = h('dl.ficha-datos', {},
      fila('Red', acciones.nombreRed?.(props.red)),
      props.tipo === 'cliente' ? null : fila('Señal', senalDeElemento(feature)),
      ...(props.tipo === 'nap' ? filasCaja(feature) : []),
      fila('Estado', ESTADOS[props.estado] ?? props.estado),
      // Lo que anota la sincronización con Wispro (0.18.0).
      props.tipo === 'cliente' ? fila('En Wispro', datos.wispro_estado) : null,
      props.tipo === 'cliente' && datos.ubicacion_aprox === 'caja'
        ? fila('Ubicación', 'aproximada: al lado de su caja (Wispro no tiene la del cliente)') : null,
      ...(CAMPOS[props.tipo] ?? []).filter((c) => !(props.tipo === 'nap' && c.k === 'pon')).map((c) => filaDato(c, datos[c.k])),
      ...viejos,
      carta ? fila('Carta de empalme', carta.texto) : null,
      ...(carta?.equiposTexto ?? []).map((t) => fila('Equipo', t)),
      fila('Notas', props.notas),
      fila('Posición', textoCoordenadas([lng, lat]), boton('Copiar', (ev) => copiar(textoCoordenadas([lng, lat]),
        'Coordenadas copiadas: pegalas en Wispro o en un mensaje', ev.currentTarget.closest('.fila')),
      { class: 'integ-mini ficha-copiar', title: 'Copiar las coordenadas (latitud, longitud)', 'aria-label': 'Copiar las coordenadas' })),
    );
    const cables = pegados.length
      ? h('div.ficha-lista', {},
        h('p.ficha-sub', { text: pegados.length === 1 ? 'Pasa por acá 1 cable' : `Pasan por acá ${pegados.length} cables` }),
        h('ul', {}, ...pegados.map((c) => h('li', {},
          boton(`${c.properties.nombre} · ${c.properties.fibras} F · ${CABLES[c.properties.tipo]?.label ?? c.properties.tipo}`,
            () => acciones.seleccionar('cable', c.id), { class: 'enlace' }),
        ))),
      )
      : null;
    const avisos = [];
    if (carta && (carta.uniones || carta.equipos.length)) {
      avisos.push(`Se pierde su carta de empalme (${plural(carta.uniones, 'unión', 'uniones')}${carta.equipos.length ? `, ${plural(carta.equipos.length, 'equipo', 'equipos')}` : ''}).`);
    }
    if (pegados.length) {
      avisos.push(pegados.length === 1 ? 'El cable que pasa por acá queda suelto en este punto.' : `Los ${pegados.length} cables que pasan por acá quedan sueltos en este punto.`);
    }
    const confirmar = confirmacion(`¿Borrar ${props.nombre}?${avisos.length ? ` ${avisos.join(' ')}` : ''}`, () => acciones.borrarElemento(feature));
    const integ = seccionIntegracion(feature);
    abrir('elemento', [
      conexion,
      props.tipo === 'cliente' ? integ : null,
      detalle,
      props.tipo === 'nap' ? integ : null,
      cables,
      firma(props),
      conCarta || props.tipo === 'cliente' ? botones(
        conCarta ? boton('Carta de empalme', () => acciones.abrirCarta(feature), { class: 'primario' }) : null,
        props.tipo !== 'nodo' ? boton('Traza al nodo', () => acciones.verTraza(feature.id),
          { title: 'El camino de la fibra desde acá hasta el nodo, marcado en el mapa' }) : null,
      ) : null,
      botones(
        boton('Editar', () => formElemento({ tipo: props.tipo, feature }), { class: conCarta ? null : 'primario' }),
        boton('Mover', () => acciones.moverElemento(feature)),
        boton('Borrar', () => { confirmar.hidden = false; confirmar.scrollIntoView({ block: 'nearest' }); }),
      ),
      confirmar,
    ], { titulo: props.nombre || def.nombre, chip: def.label, id: `e${feature.id}` });
    actual = { feature };
  }

  // -------------------------------------------------------------- cables

  function formCable({ feature, coords, nodos, largo }) {
    const props = feature?.properties ?? {};
    const datos = props.datos ?? {};
    const ultimo = recordarCable();
    const comunes = [
      { k: 'nombre', l: 'Nombre o código', t: 'text', req: true },
      { k: 'tipo', l: 'Tipo', t: 'select', o: opcionesTipoCable },
      { k: 'fibras', l: 'Fibras', t: 'select', o: opcionesFibras },
      { k: 'por_tubo', l: 'Fibras por tubo', t: 'select', o: opcionesPorTubo, sinVacio: true },
      { k: 'colores', l: 'Código de colores', t: 'select', o: opcionesColores, sinVacio: true },
      { k: 'estado', l: 'Estado', t: 'select', o: opcionesEstado },
      { k: 'tendido', l: 'Tendido', t: 'select', o: opcionesTendido },
    ];
    const propios = CAMPOS.cable;
    const estado = { feature, coords, nodos }; // los puntos pegados pueden corregirse con el formulario abierto
    const nombreSugerido = feature ? props.nombre : sugerirNombre('CAB', red.nombres('cable'));
    const puntos = coords ?? feature.geometry.coordinates;
    const pegados = (nodos ?? props.nodos ?? []).filter((n) => n !== null).length;

    const vistaTubos = h('p.ficha-sub.ficha-tubos');
    const form = h('form.ficha-form', { autocomplete: 'off', novalidate: true },
      h('p.ficha-sub', { text: `${puntos.length} puntos · ${formatLargo(largo ?? props.largo_m)}`
        + (pegados ? ` · ${pegados} pegado${pegados === 1 ? '' : 's'} a elementos` : '') }),
      campo(comunes[0], nombreSugerido),
      campo(comunes[1], props.tipo ?? ultimo.tipo ?? 'distribucion'),
      campo(comunes[2], String(props.fibras ?? ultimo.fibras ?? 12)),
      campo(comunes[3], String(props.por_tubo ?? ultimo.por_tubo ?? 0)),
      campo(comunes[4], props.colores ?? ultimo.colores ?? 'tia598'),
      vistaTubos,
      campo(comunes[5], props.estado ?? ultimo.estado ?? 'instalado'),
      campo(comunes[6], props.tendido ?? ultimo.tendido ?? 'aereo'),
      ...propios.map((c) => campo(c, datos[c.k])),
      campo(campoNotas, props.notas),
      botones(
        boton('Guardar', null, { type: 'submit', class: 'primario' }),
        boton('Cancelar', () => acciones.cancelar()),
      ),
    );
    // Cómo quedan los tubos con lo elegido: "4 tubos de 12: azul, naranja, verde, marrón".
    const pintarTubos = () => {
      const est = F.estructura({
        fibras: Number(form.elements.fibras.value) || 12,
        por_tubo: Number(form.elements.por_tubo.value) || 0,
        colores: form.elements.colores.value,
      });
      // Con un tubo se muestran los colores de las fibras; con varios, los de los tubos.
      const uno = est.tubos === 1;
      const total = uno ? est.porTubo : est.tubos;
      const colores = [];
      for (let i = 1; i <= Math.min(total, 6); i += 1) colores.push(uno ? est.codigo.fibra(i) : est.codigo.tubo(i));
      const nombres = colores.map((c) => F.nombreColor(c)).join(', ') + (total > 6 ? '…' : '');
      vistaTubos.replaceChildren(
        h('span', { text: uno ? `Un tubo de ${est.porTubo}: ${nombres}` : `${est.tubos} tubos de ${est.porTubo}: ${nombres}` }),
        h('span.tubo-muestras', { 'aria-hidden': 'true' },
          ...colores.map((c) => h('span.tubo-muestra', { style: `--c:${c.hex}` }))),
      );
    };
    for (const k of ['fibras', 'por_tubo', 'colores']) form.elements[k].addEventListener('change', pintarTubos);
    pintarTubos();

    enviar(form, async () => {
      const base = leerForm(form, comunes);
      if (!base.nombre) throw new Error('Poné un nombre o código.');
      const cuerpo = {
        nombre: base.nombre,
        tipo: base.tipo || 'distribucion',
        fibras: Number(base.fibras || 12),
        por_tubo: Number(base.por_tubo || 0),
        colores: base.colores || 'tia598',
        estado: base.estado || 'instalado',
        tendido: base.tendido || 'aereo',
        datos: leerForm(form, propios),
        notas: form.elements.notas.value.trim(),
      };
      if (!feature) {
        cuerpo.coords = estado.coords;
        cuerpo.nodos = estado.nodos;
      }
      recordarCable({
        tipo: cuerpo.tipo, fibras: cuerpo.fibras, por_tubo: cuerpo.por_tubo, colores: cuerpo.colores,
        tendido: cuerpo.tendido, estado: cuerpo.estado,
      });
      await acciones.guardarCable(cuerpo, feature);
    });
    abrir('form-cable', [form], { titulo: feature ? `Editar ${props.nombre || 'cable'}` : 'Cable nuevo', chip: feature ? 'Cable' : null });
    actual = estado;
    const nombre = form.elements.nombre;
    nombre.focus({ preventScroll: true });
    if (!feature) nombre.select();
  }

  // Las fibras del cable por tubo, en colores; las que tienen uniones, marcadas.
  function bloqueFibras(feature) {
    const props = feature.properties;
    const s = red.state;
    const est = F.estructura(props);
    const usos = F.indice(s).porCable.get(feature.id) ?? new Map();
    const luzPorFibra = new Map();
    for (const t of F.iluminacion(s).porCable.get(feature.id) ?? []) {
      if (!luzPorFibra.has(t.fibra)) luzPorFibra.set(t.fibra, []);
      luzPorFibra.get(t.fibra).push(t);
    }
    const estados = acciones.senal?.estados() ?? null;
    const detalle = h('div.fibras-detalle', { hidden: true });
    let elegida = null;
    const filas = [];
    const mostrarFibra = (n, b) => {
      if (elegida) elegida.setAttribute('aria-pressed', 'false');
      if (elegida === b) {
        elegida = null;
        detalle.hidden = true;
        return;
      }
      elegida = b;
      b.setAttribute('aria-pressed', 'true');
      const lista = usos.get(n) ?? [];
      const items = lista.map((u) => {
        const ext = F.extremoCable(feature.id, u.lado, n);
        const otroExt = u.fusion.a === ext ? u.fusion.b : u.fusion.a;
        return h('li', { text: `${F.nombreElemento(s, u.elemento)}: unida con ${F.etiquetaExtremo(s, otroExt)}` });
      });
      const luces = (luzPorFibra.get(n) ?? []).map((t) => h('p.ficha-sub.fibra-luz', {
        text: `Con luz de ${F.origenLuz(s, t)}: de ${F.nombreElemento(s, t.desde)} hacia `
          + `${t.hasta !== null ? F.nombreElemento(s, t.hasta) : 'la punta suelta'} · `
          + `${F.textoPotencia({ ...t, potencia: t.potenciaFin, perdida: t.perdidaFin })} al llegar · `
          + `${F.textoAbajo(F.estadoLuz(s, t, estados))}`,
      }));
      detalle.replaceChildren(...[
        h('p', {}, h('strong', { text: F.etiquetaFibra(props, n) })),
        ...luces,
        items.length ? h('ul', {}, ...items) : h('p.ficha-sub', { text: 'Sin uniones: va de punta a punta del cable sin cortar.' }),
        lista.length ? botones(boton('Ver recorrido', () => acciones.verRecorrido(lista[0].elemento, F.extremoCable(feature.id, lista[0].lado, n)))) : null,
      ].filter(Boolean));
      detalle.hidden = false;
    };
    for (let t = 1; t <= est.tubos; t += 1) {
      const colorTubo = est.codigo.tubo(t);
      const puntos = [];
      for (let n = (t - 1) * est.porTubo + 1; n <= Math.min(t * est.porTubo, est.fibras); n += 1) {
        const info = F.infoFibra(props, n);
        const usada = usos.has(n);
        const tramosLuz = luzPorFibra.get(n);
        let luz = null;
        if (tramosLuz) {
          const abajo = new Set();
          for (const t of tramosLuz) for (const c of t.clientes) abajo.add(c);
          luz = F.estadoSegmento(s, { clientes: abajo, tramos: tramosLuz }, estados).estado;
        }
        const b = h(`button.fibra-chip${usada ? '.usada' : ''}${luz ? `.luz.luz-${luz}` : ''}`, {
          type: 'button',
          title: `${F.etiquetaFibra(props, n)}${usada ? ' · con uniones' : ''}${luz ? ' · con luz' : ''}`,
          'aria-label': `${F.etiquetaFibra(props, n)}${usada ? ', con uniones' : ', sin uniones'}${luz ? ', con luz' : ''}`,
          'aria-pressed': 'false',
        }, h(`span.punto${marcasClase(info.color)}`, { style: estiloColor(info.color) }), h('span', { text: String(n) }));
        b.addEventListener('click', () => mostrarFibra(n, b));
        puntos.push(b);
      }
      filas.push(h('div.fibras-tubo', {},
        est.tubos > 1 ? h('span.fibras-tubo-nombre', {}, h(`span.tubo-color${marcasClase(colorTubo)}`, { style: estiloColor(colorTubo) }),
          `T${t} ${F.nombreColor(colorTubo)}`) : null,
        h('div.fibras-puntos', {}, ...puntos)));
    }
    const usadas = usos.size;
    return h('div.ficha-fibras', {},
      h('p.ficha-sub', { text: `${est.fibras} fibras · ${est.tubos > 1 ? `${est.tubos} tubos de ${est.porTubo}` : 'un tubo'} · colores ${est.codigo.label}`
        + ` · ${usadas ? `${plural(usadas, 'fibra', 'fibras')} con uniones` : 'sin uniones todavía'}` }),
      ...filas,
      detalle);
  }

  // "4 de 12 fibras con luz, de NODO hacia NAP-3 · 8 clientes abajo, 7 en línea"
  function senalDeCable(feature) {
    const s = red.state;
    const tramos = F.iluminacion(s).porCable.get(feature.id) ?? [];
    if (!tramos.length) return null;
    const fibras = new Set(tramos.map((t) => t.fibra));
    const sentidos = new Set(tramos.map((t) => `${t.desde}>${t.hasta}`));
    let hacia = '';
    if (sentidos.size === 1) {
      const t = tramos[0];
      hacia = `, de ${F.nombreElemento(s, t.desde)} hacia ${t.hasta !== null ? F.nombreElemento(s, t.hasta) : 'la punta suelta'}`;
    }
    const abajo = new Set();
    for (const t of tramos) for (const c of t.clientes) abajo.add(c);
    const estado = F.estadoSegmento(s, { clientes: abajo, tramos }, acciones.senal?.estados() ?? null);
    return `${fibras.size} de ${feature.properties.fibras} fibras con luz${hacia} · ${F.textoAbajo(estado)}`;
  }

  // Lo que llega con luz a un elemento: "OLT-1 PON 1 (≈ −10,2 dBm)".
  function senalDeElemento(feature) {
    const s = red.state;
    const regs = F.iluminacion(s).porElemento.get(feature.id) ?? [];
    if (!regs.length) return null;
    if (feature.properties.tipo === 'nodo') {
      const puertos = regs.filter((r) => r.padre === null);
      if (puertos.length) return `Sale luz por ${puertos.length} puerto${puertos.length === 1 ? '' : 's'} PON`;
    }
    const llegan = regs.filter((r) => r.sentido === 'llega' || r.sentido === 'paso');
    const porOrigen = new Map();
    for (const r of llegan) {
      const origen = F.origenLuz(s, r);
      const previo = porOrigen.get(origen);
      if (!previo || r.perdida < previo.perdida) porOrigen.set(origen, r);
    }
    if (!porOrigen.size) return null;
    return `Llega luz de ${[...porOrigen].map(([origen, r]) => `${origen} (${F.textoPotencia(r)})`).join(', ')}`;
  }

  function verCable(feature) {
    const props = feature.properties;
    const def = CABLES[props.tipo] ?? { label: props.tipo };
    const datos = props.datos ?? {};
    const pasaPor = [...new Set((props.nodos ?? []).filter((n) => n !== null))]
      .map((id) => red.state.elementos.get(id))
      .filter(Boolean);
    const reserva = Number(datos.reserva) || 0;
    const largo = reserva
      ? `${formatLargo(props.largo_m)} + ${formatLargo(reserva)} de reservas = ${formatLargo(props.largo_m + reserva)}`
      : formatLargo(props.largo_m);
    const usos = F.indice(red.state).porCable.get(feature.id);
    const uniones = new Set();
    for (const lista of usos?.values() ?? []) for (const u of lista) uniones.add(u.fusion.id);

    const detalle = h('dl.ficha-datos', {},
      fila('Red', acciones.nombreRed?.(props.red)),
      fila('Señal', senalDeCable(feature)),
      fila('Tipo', def.label),
      fila('Largo', largo),
      fila('Estado', ESTADOS[props.estado] ?? props.estado),
      fila('Tendido', TENDIDOS[props.tendido] ?? props.tendido),
      ...CAMPOS.cable.filter((c) => c.k !== 'reserva').map((c) => fila(c.l, datos[c.k])),
      fila('Notas', props.notas),
      fila('Puntos', feature.geometry.coordinates.length),
    );
    const lista = pasaPor.length
      ? h('div.ficha-lista', {},
        h('p.ficha-sub', { text: 'Pasa por' }),
        h('ul', {}, ...pasaPor.map((e) => h('li', {},
          boton(`${e.properties.nombre} · ${ELEMENTOS[e.properties.tipo]?.label ?? e.properties.tipo}`,
            () => acciones.seleccionar('elemento', e.id), { class: 'enlace' }),
        ))),
      )
      : null;
    const confirmar = confirmacion(
      `¿Borrar ${props.nombre}?${uniones.size ? ` Se quitan también sus ${plural(uniones.size, 'unión', 'uniones')} en las cartas de empalme.` : ''}`,
      () => acciones.borrarCable(feature),
    );
    // Volver a unir con otro cable que termina donde termina este (lo contrario de cortar).
    const soloLectura = acciones.soloLectura?.();
    const candidatos = soloLectura ? [] : F.cablesParaUnir(red.state, feature.id);
    const confirmarUnion = h('div.ficha-confirmar', { hidden: true });
    const unir = candidatos.length
      ? h('div.ficha-lista.cable-unir', {},
        h('p.ficha-sub', { text: 'Unir con el cable que sigue' }),
        h('ul', {}, ...candidatos.map((c) => h('li', {}, boton(
          `${c.cable.properties.nombre || 'Cable'} · en ${F.nombreElemento(red.state, c.elemento)}`,
          () => {
            const p = F.previaUnion(red.state, feature.id, c.cable.id, c.elemento);
            const partes = [
              `¿Unir ${props.nombre || 'este cable'} y ${c.cable.properties.nombre || 'el otro'} en uno solo?`,
              p.directas ? `Se quitan ${p.directas === 1 ? 'el empalme' : `los ${p.directas} empalmes`} de fibra con fibra entre los dos en ${F.nombreElemento(red.state, c.elemento)}: esas fibras pasan de largo.` : null,
              p.sueltas ? `${plural(p.sueltas, 'fibra que estaba suelta', 'fibras que estaban sueltas')} de los dos lados van a quedar pasando de largo.` : null,
              p.otras ? `${plural(p.otras, 'unión', 'uniones')} con otros cables o equipos en ${F.nombreElemento(red.state, c.elemento)} quedan como están.` : null,
              'Si ahí estaba la botella que puso el corte y queda vacía, se quita.',
            ];
            confirmarUnion.replaceChildren(
              h('p', { text: partes.filter(Boolean).join(' ') }),
              botones(
                boton('Sí, unirlos', async (ev) => {
                  for (const b of confirmarUnion.querySelectorAll('button')) b.disabled = true;
                  ev.currentTarget.textContent = 'Uniendo…';
                  await acciones.unirCables(feature, c.cable);
                  if (confirmarUnion.isConnected) for (const b of confirmarUnion.querySelectorAll('button')) b.disabled = false;
                }, { class: 'primario' }),
                boton('No', () => { confirmarUnion.hidden = true; }),
              ),
            );
            confirmarUnion.hidden = false;
            confirmarUnion.scrollIntoView({ block: 'nearest' });
          },
          { class: 'enlace', title: 'Hacer un solo cable con los dos' },
        ))))) : null;
    abrir('cable', [
      detalle,
      bloqueFibras(feature),
      lista,
      firma(props),
      botones(
        boton('Editar', () => formCable({ feature }), { class: 'primario' }),
        // El trazado se pega a los elementos de la red: con todas juntas no se edita.
        soloLectura ? null : boton('Trazado', () => acciones.editarTrazado(feature), { title: 'Mover, agregar o quitar puntos del cable' }),
        soloLectura ? null : boton('Cortar', () => acciones.cortarCable(feature),
          { title: 'Partir el cable en dos para cambiar el trazado de un pedazo: las fibras quedan empalmadas en el corte' }),
        boton('Borrar', () => { confirmar.hidden = false; confirmar.scrollIntoView({ block: 'nearest' }); }),
      ),
      confirmar,
      unir,
      confirmarUnion,
    ], { titulo: props.nombre || 'Cable', chip: `${def.label} · ${props.fibras} F`, id: `c${feature.id}` });
    actual = { feature };
  }

  // ---------------------------------------------------------- recorrido

  function textoPaso(s, paso, primero) {
    const nombre = (id) => F.nombreElemento(s, id);
    const etiqueta = (ext) => F.etiquetaExtremo(s, ext);
    switch (paso.tipo) {
      case 'inicio':
        return { clase: 'inicio', texto: `Elegida: ${etiqueta(paso.ext)}`, sub: `en ${nombre(paso.elemento)}` };
      case 'tramo': {
        const cable = s.cables.get(paso.cable);
        const props = cable?.properties;
        return {
          clase: 'tramo',
          texto: props ? `${props.nombre} · ${F.etiquetaFibra(props, paso.fibra)}` : 'Cable borrado',
          sub: [formatLargo(paso.metros), paso.pasaPor.length ? `pasa por ${paso.pasaPor.map(nombre).join(', ')}` : '']
            .filter(Boolean).join(' · '),
          ...F.coloresDeTramo(s, paso),
        };
      }
      case 'union':
        return {
          clase: 'union',
          texto: `${nombre(paso.elemento)}: ${paso.fusion.tipo === 'conector' ? 'conector' : 'fusión'}`,
          sub: `${etiqueta(paso.de)} ↔ ${etiqueta(paso.a)}`,
        };
      case 'equipo': {
        const eq = s.equipos.get(paso.equipo);
        return { clase: 'equipo', texto: `${nombre(paso.elemento)}: pasa por ${eq?.nombre || 'el splitter'} (${eq ? F.describirEquipo(eq) : ''})`, sub: `${etiqueta(paso.de)} → ${etiqueta(paso.a)}` };
      }
      default: {
        const eq = paso.equipo ? s.equipos.get(paso.equipo) : null;
        // El primer paso es de donde viene el pelo; el último, adonde llega.
        const textos = {
          // Si la placa está vinculada con la real, lo que se lee de ese puerto.
          olt: () => ({ texto: `${nombre(paso.elemento)}: ${eq ? F.etiquetaPuerto(eq, 's', paso.puerto, F.nombreOlt(s, eq)) : 'OLT'}`,
            sub: [primero ? 'Sale de la OLT' : 'Llega a la OLT', eq ? F.textoLectura(F.lecturaPuerto(s, eq, paso.puerto)) : '']
              .filter(Boolean).join(' · ') }),
          cliente: () => ({ texto: `${primero ? 'Desde' : 'Llega a'} ${nombre(paso.elemento)}`, sub: 'Cliente' }),
          'sin-union': () => ({ texto: `${primero ? 'Desde' : 'Termina en'} ${nombre(paso.elemento)}`,
            sub: s.elementos.get(paso.elemento)?.properties.tipo === 'nodo'
              ? 'Ahí no está unida a nada: falta conectarla a la OLT' : 'Ahí no está unida a nada' }),
          cortada: () => ({ texto: `${primero ? 'Desde' : 'Cortada en'} ${nombre(paso.elemento)}`,
            sub: 'La fibra está cortada ahí: este tramo quedó libre' }),
          splitter: () => {
            const idx = F.indice(s);
            let usadas = 0;
            for (let k = 1; k <= (eq?.salidas ?? 0); k += 1) if (idx.usado.has(`${paso.elemento}|${F.extremoEquipo(eq.id, 's', k)}`)) usadas += 1;
            return { texto: `${nombre(paso.elemento)}: entra a ${eq?.nombre || 'un splitter'}`, sub: eq ? `Se abre en ${eq.salidas} salidas (${usadas} en uso)` : '' };
          },
          suelto: () => ({ texto: 'Termina en el extremo suelto del cable', sub: 'No está pegado a ningún elemento' }),
          lazo: () => ({ texto: 'Vuelve sobre sí mismo', sub: 'Revisá las uniones: forman un círculo' }),
          largo: () => ({ texto: 'Recorrido demasiado largo', sub: 'Se cortó para no colgar la página' }),
        };
        return { clase: 'fin', ...(textos[paso.motivo] ?? (() => ({ texto: 'Fin', sub: '' })))() };
      }
    }
  }

  function verRecorrido({ resultado, elementoId, ext, volver }) {
    const s = red.state;
    const pot = F.potencias(s, resultado);
    const partes = [formatLargo(resultado.metros) + ' de fibra'];
    if (resultado.fusiones) partes.push(plural(resultado.fusiones, 'fusión', 'fusiones'));
    if (resultado.conectores) partes.push(plural(resultado.conectores, 'conector', 'conectores'));
    for (const eq of resultado.splitters) partes.push(`splitter ${F.describirEquipo(eq)}`);
    const pasos = resultado.pasos.map((paso, i) => {
      const t = textoPaso(s, paso, i === 0);
      const p = pot.porPaso[i];
      // Lo que se pierde en el paso y, si se sabe, con cuánto se sale de él.
      let cuenta = '';
      if (p.perdida >= 0.05) cuenta = `−${formatDb(p.perdida)}`;
      if (p.potencia !== null && (paso.tipo === 'union' || paso.tipo === 'equipo' || (paso.tipo === 'fin' && i > 0))) {
        cuenta = [cuenta, `≈ ${formatDbm(p.potencia)}`].filter(Boolean).join(' → ');
      }
      const color = t.color ? `--c:${t.color.hex};--t:${(t.tubo ?? t.color).hex};--m:${t.color.marca ?? '#1c1c1c'}` : null;
      return h(`li.rec-paso.rec-${t.clase}${t.color?.marcas ? '.rec-marca' : ''}`, { style: color },
        h('strong', {},
          t.color ? h(`span.punto${marcasClase(t.color)}`, { style: estiloColor(t.color), 'aria-hidden': 'true' }) : null,
          t.texto),
        t.sub ? h('small', { text: t.sub }) : null,
        cuenta ? h('small.rec-pot', { text: cuenta }) : null);
    });
    const balance = [];
    if (pot.total >= 0.05) balance.push(`Pérdida estimada: ${formatDb(pot.total)}${pot.incompleta ? ' (sin un splitter de tamaño desconocido)' : ''}`);
    if (pot.llega !== null) {
      balance.push(`llega con ≈ ${formatDbm(pot.llega)} (${pot.leida ? `el puerto emite ${formatDbm(pot.inicial)}, leído de la OLT` : `la OLT sale con ${formatDbm(pot.inicial)}`})`);
    } else if (pot.olt) {
      const hayPlacas = F.oltsLeidas(s).some((o) => o.red === pot.olt.red && o.placas.length);
      balance.push(F.vinculada(pot.olt) ? 'la OLT no informa cuánto emite ese puerto: cargale la potencia a la placa para estimar con cuánto llega'
        : hayPlacas ? 'vinculá la placa con la placa real de la OLT (o cargale la potencia) para estimar con cuánto llega'
          : 'cargá la potencia de la OLT para estimar con cuánto llega');
    }
    abrir('recorrido', [
      h('p.ficha-sub', { text: partes.join(' · ') }),
      balance.length ? h('p.rec-balance', { text: balance.join(' · ') }) : null,
      h('ol.recorrido', {}, ...pasos),
      h('p.ficha-nota', { text: `Estimación con ${String(F.PERDIDAS.fibraKm).replace('.', ',')} dB/km, ${String(F.PERDIDAS.fusion).replace('.', ',')} dB por fusión, ${String(F.PERDIDAS.conector).replace('.', ',')} dB por conector y la pérdida típica de cada splitter.` }),
      botones(
        volver ? boton('Volver a la carta', volver, { class: 'primario' }) : null,
        boton('Cerrar', () => acciones.cancelar()),
      ),
    ], { titulo: 'Recorrido del pelo', chip: F.etiquetaExtremo(s, ext), id: `r${elementoId}:${ext}` });
    actual = { recorrido: { elementoId, ext } };
  }

  // Lo que alimenta un puerto PON (queda marcado en el mapa): de dónde sale, hasta
  // dónde va sin dividirse (el tronco: por ahí pasa todo lo del puerto) y qué cuelga
  // de él. Con la placa vinculada con la real, lo que se lee del puerto y, si cayó
  // entero o en parte, dónde buscar el corte.
  function verPuerto({ equipo, n, arbol, volver }) {
    const s = red.state;
    const nombre = (id) => F.nombreElemento(s, id);
    const lectura = F.lecturaPuerto(s, equipo, n);
    const primero = arbol.tronco[0] ?? null;
    const cable = primero ? s.cables.get(primero.cable)?.properties : null;
    const fin = arbol.hasta !== null ? nombre(arbol.hasta) : 'una punta suelta';
    const ultimo = arbol.tronco[arbol.tronco.length - 1] ?? null;
    const tronco = primero
      ? `Sale de ${nombre(arbol.raiz.elemento)} por ${cable ? `${cable.nombre || 'un cable'} · ${F.etiquetaFibra(cable, primero.fibra)}` : 'un cable'}`
        + ` y va sin dividirse ${formatLargo(arbol.metros)} hasta ${fin}`
        + `${Number.isFinite(ultimo.potenciaFin) ? `, adonde llega con ≈ ${formatDbm(ultimo.potenciaFin)}` : ''}.`
      : `Se divide en ${nombre(arbol.raiz.elemento)} mismo, sin salir por ningún cable antes.`;
    const cuelga = `En el mapa alimenta ${plural(arbol.cables.size, 'cable', 'cables')}, ${plural(arbol.cajas.size, 'caja', 'cajas')} y `
      + `${plural(arbol.clientes.size, 'cliente', 'clientes')}.`;
    let corte = null;
    if (lectura?.onts && !lectura.en_linea) {
      corte = primero
        ? `El puerto se quedó sin ninguna ONT en línea: si es un corte, está en ese primer tramo, entre ${nombre(arbol.raiz.elemento)} y ${fin} (o en el puerto mismo).`
        : 'El puerto se quedó sin ninguna ONT en línea.';
    } else if (lectura?.nivel === 'parcial') {
      corte = `Cayeron juntas ${lectura.onts - lectura.en_linea} de sus ${lectura.onts} ONT y el resto sigue en línea: el problema está después de ${fin}, en una de las ramas.`;
    }
    abrir('recorrido', [
      lectura ? h('p.rec-balance', { text: F.textoLectura(lectura) }) : null,
      h('p.ficha-sub', { text: tronco }),
      h('p.ficha-sub', { text: cuelga }),
      corte ? h('p.ficha-aviso', { text: corte }) : null,
      !lectura && !F.vinculada(equipo) && F.oltsLeidas(s).some((o) => o.red === equipo.red && o.placas.length)
        ? h('p.ficha-nota', { text: 'La placa no está vinculada con una placa real de la OLT: con el vínculo acá se ve cuántas ONT tiene el puerto y si cayó.' }) : null,
      botones(
        volver ? boton('Ver la carta del nodo', volver, { class: 'primario' }) : null,
        boton('Cerrar', () => acciones.cancelar()),
      ),
    ].filter(Boolean), { titulo: 'Lo que alimenta el puerto', chip: F.etiquetaPuerto(equipo, 's', n, F.nombreOlt(s, equipo)), id: `p${equipo.id}:${n}` });
    actual = { puerto: { equipo: equipo.id, n } };
  }

  // La traza de un elemento hasta el nodo (queda marcada en el mapa): por la fibra, si
  // las cartas llevan la luz de una OLT hasta acá; si no, por los cables dibujados.
  function verTraza({ elementoId, traza, volver }) {
    const s = red.state;
    const nombre = (id) => F.nombreElemento(s, id);
    const el = s.elementos.get(elementoId);
    const titulo = el?.properties.nombre || 'Elemento';
    const conNombre = (id) => {
      const tipo = s.elementos.get(id)?.properties.tipo;
      return tipo && tipo !== 'poste' && tipo !== 'reserva';
    };
    // Los pedazos seguidos de un mismo cable (y la misma fibra) van juntos: los postes no se nombran.
    const tramos = [];
    for (const t of traza.tramos) {
      const previo = tramos.at(-1);
      if (previo && previo.cable === t.cable && previo.fibra === t.fibra && !conNombre(t.desde)) {
        previo.metros += t.metros;
        previo.hasta = t.hasta;
        previo.pasaPor.push(...(t.pasaPor ?? []));
      } else {
        tramos.push({ ...t, pasaPor: [...(t.pasaPor ?? [])] });
      }
    }
    const lineas = [];
    const pasos = [];
    if (traza.via) {
      pasos.push(h('li.rec-paso.rec-fin', {}, h('strong', { text: nombre(traza.nodo) }),
        h('small', { text: traza.raiz ? F.etiquetaPuerto(s.equipos.get(traza.raiz.olt), 's', traza.raiz.puerto,
          F.nombreOlt(s, s.equipos.get(traza.raiz.olt))) : 'Nodo' })));
      lineas.push(`${nombre(traza.nodo)}${traza.raiz ? ` (${F.etiquetaPuerto(s.equipos.get(traza.raiz.olt), 's', traza.raiz.puerto, F.nombreOlt(s, s.equipos.get(traza.raiz.olt)))})` : ''}`);
      for (const t of tramos) {
        const cable = s.cables.get(t.cable)?.properties;
        const colores = t.fibra ? F.coloresDeTramo(s, { cable: t.cable, fibra: t.fibra }) : { color: null, tubo: null };
        const que = cable ? `${cable.nombre || 'Cable'}${t.fibra ? ` · ${F.etiquetaFibra(cable, t.fibra)}` : ` · ${cable.fibras} F`}` : 'Cable borrado';
        const pasa = t.pasaPor.filter(conNombre);
        const sub = [formatLargo(t.metros), pasa.length ? `pasa por ${pasa.map(nombre).join(', ')}` : ''].filter(Boolean).join(' · ');
        const color = colores.color ? `--c:${colores.color.hex};--t:${(colores.tubo ?? colores.color).hex};--m:${colores.color.marca ?? '#1c1c1c'}` : null;
        pasos.push(h(`li.rec-paso.rec-tramo${colores.color?.marcas ? '.rec-marca' : ''}`, { style: color },
          h('strong', {}, colores.color ? h(`span.punto${marcasClase(colores.color)}`, { style: estiloColor(colores.color), 'aria-hidden': 'true' }) : null, que),
          h('small', { text: sub })));
        lineas.push(`  ${que} · ${sub}`);
        if (conNombre(t.hasta) || t.hasta === elementoId) {
          const ultimo = t.hasta === elementoId;
          pasos.push(h(`li.rec-paso.${ultimo ? 'rec-fin' : 'rec-union'}`, {}, h('strong', { text: nombre(t.hasta) }),
            h('small', { text: ELEMENTOS[s.elementos.get(t.hasta)?.properties.tipo]?.nombre ?? '' })));
          lineas.push(nombre(t.hasta));
        }
      }
    }
    const intermedios = traza.elementos.slice(1, -1).filter(conNombre);
    let cabecera;
    let aviso = null;
    if (traza.via === 'fibra') {
      const raiz = s.equipos.get(traza.raiz.olt);
      const pot = Number.isFinite(traza.potencia) ? ` · llega con ≈ ${formatDbm(traza.potencia)}` : '';
      cabecera = `Por la fibra: ${formatLargo(traza.metros)} desde ${nombre(traza.nodo)}${raiz ? `, ${F.etiquetaPuerto(raiz, 's', traza.raiz.puerto, F.nombreOlt(s, raiz))}` : ''}${pot}.`;
      if (traza.puertos > 1) aviso = `A ${titulo} le llega luz de ${traza.puertos} puertos PON: se muestra el que llega con menos pérdida.`;
    } else if (traza.via === 'cables') {
      cabecera = `Por los cables: ${formatLargo(traza.metros)} hasta ${nombre(traza.nodo)}.`;
      aviso = 'Las cartas de empalme todavía no llevan la luz de una OLT hasta acá: es el camino más corto por los cables dibujados. Al unir las fibras en las cartas, la traza sigue la fibra de verdad.';
    } else if (el?.properties.tipo === 'nodo') {
      cabecera = `${titulo} es un nodo.`;
    } else {
      cabecera = `${titulo} no llega a ningún nodo por los cables dibujados.`;
      aviso = 'Falta dibujar (o pegar a los elementos) algún cable entre esta caja y el nodo.';
    }
    const texto = [`Traza de ${titulo} al nodo`, cabecera, ...(lineas.length ? ['', ...lineas] : [])].join('\n');
    const copiarBtn = traza.via ? boton('Copiar', (ev) => copiar(texto, 'Traza copiada: pegala en un mensaje', ev.currentTarget.parentElement),
      { title: 'Copiar la traza como texto' }) : null;
    abrir('recorrido', [
      h('p.rec-balance', { text: cabecera }),
      intermedios.length ? h('p.ficha-sub', { text: `Pasa por ${intermedios.map(nombre).join(', ')}.` }) : null,
      aviso ? h('p.ficha-nota', { text: aviso }) : null,
      pasos.length ? h('ol.recorrido.traza', {}, ...pasos) : null,
      botones(
        volver ? boton(`Volver a ${titulo}`, volver, { class: 'primario' }) : null,
        copiarBtn,
        boton('Cerrar', () => acciones.cancelar()),
      ),
    ].filter(Boolean), { titulo: 'Traza al nodo', chip: titulo, id: `t${elementoId}` });
    actual = { traza: { elementoId } };
  }

  // ---------------------------------------------------------------- zona

  // Lo que hay en una zona del mapa (queda marcada mientras se ve): cuántos elementos de
  // cada tipo, metros de cable y de fibra, las bocas de las NAP, splitters y uniones, y
  // las cajas que no están donde dice Wispro (para traerlas o para copiar sus coordenadas).
  function verZona({ resumen: r, vista = false, ocultos = { elementos: [], cables: [] } }) {
    const km2 = r.superficie / 1e6;
    const tam = km2 >= 0.1 ? `${km2.toFixed(2).replace('.', ',')} km²` : `${Math.round(r.superficie / 100) * 100} m²`;
    const contar = (n, uno, varios) => (n ? plural(n, uno, varios) : null);
    const e = r.elementos;
    const oculto = (clase, tipo) => (ocultos[clase] ?? []).includes(tipo) ? h('small.zona-oculto', { text: ' (oculto en el mapa)' }) : null;
    const filaZ = (label, valor, clase, tipo) => (valor ? h('div.fila', {}, h('dt', { text: label }), h('dd', {}, String(valor), oculto(clase, tipo))) : null);
    const lineas = [];
    const elementos = h('dl.ficha-datos', {},
      filaZ('Nodos', e.nodo, 'elementos', 'nodo'),
      filaZ('NAP', e.nap, 'elementos', 'nap'),
      filaZ('Cajas', e.caja, 'elementos', 'caja'),
      filaZ('Botellas', e.botella, 'elementos', 'botella'),
      filaZ('Clientes', e.cliente, 'elementos', 'cliente'),
      filaZ('Postes', e.poste, 'elementos', 'poste'),
      filaZ('Reservas', e.reserva ? `${e.reserva}${r.reservaMetros ? ` · ${formatLargo(r.reservaMetros)} de cable` : ''}` : 0, 'elementos', 'reserva'));
    for (const [t, label] of [['nodo', 'Nodos'], ['nap', 'NAP'], ['caja', 'Cajas'], ['botella', 'Botellas'], ['cliente', 'Clientes'], ['poste', 'Postes'], ['reserva', 'Reservas']]) {
      if (e[t]) lineas.push(`${label}: ${e[t]}`);
    }
    const porTipo = Object.entries(r.cables).filter(([, x]) => x.metros > 0);
    const cables = h('dl.ficha-datos', {},
      r.metros > 0 ? fila('Cable tendido', formatLargo(r.metros)) : null,
      ...porTipo.map(([t, x]) => filaZ(`· ${CABLES[t]?.label ?? t}`, `${formatLargo(x.metros)} (${plural(x.cables, 'cable', 'cables')})`, 'cables', t)),
      r.fibraMetros > 0 ? fila('Fibra', `${formatLargo(r.fibraMetros)} (cada cable por sus fibras)`) : null);
    if (r.metros > 0) {
      lineas.push(`Cable tendido: ${formatLargo(r.metros)} (${porTipo.map(([t, x]) => `${CABLES[t]?.label ?? t} ${formatLargo(x.metros)}`).join(', ')})`);
      lineas.push(`Fibra: ${formatLargo(r.fibraMetros)}`);
    }
    const b = r.bocas;
    const c = r.clientesNap;
    let bocas = null;
    if (b.cajas) {
      const partes = [];
      if (b.capacidad) partes.push(`${b.capacidad} en total`, `${b.ocupadas} ocupadas`, `${b.libres} libres`);
      else if (b.ocupadas) partes.push(`${b.ocupadas} ocupadas`);
      if (b.llenas) partes.push(plural(b.llenas, 'NAP llena', 'NAP llenas'));
      if (b.deMas) partes.push(`${plural(b.deMas, 'cliente', 'clientes')} de más en NAP sobrecargadas`);
      const sinDato = b.sinDato ? `${plural(b.sinDato, 'NAP no dice', 'NAP no dicen')} cuántas bocas tiene${b.sinDato === 1 ? '' : 'n'}.` : null;
      const cli = c.clientes ? [`${c.clientes} en las NAP`, c.conLectura ? `${c.enLinea} en línea` : null, c.sinSenal ? `${c.sinSenal} sin señal` : null]
        .filter(Boolean).join(' · ') : null;
      bocas = h('div', {},
        h('dl.ficha-datos', {}, partes.length ? fila('Bocas', partes.join(' · ')) : null, cli ? fila('Clientes', cli) : null),
        sinDato ? h('p.ficha-nota', { text: sinDato }) : null);
      if (partes.length) lineas.push(`Bocas: ${partes.join(', ')}`);
      if (cli) lineas.push(`Clientes en las NAP: ${cli.replaceAll(' · ', ', ')}`);
    }
    const spl = Object.entries(r.splitters).sort((x, y) => y[1] - x[1]);
    const nSpl = spl.reduce((a, [, n]) => a + n, 0);
    const carta = nSpl || r.uniones.fusiones || r.uniones.conectores || r.olts
      ? h('dl.ficha-datos', {},
        nSpl ? fila('Splitters', `${nSpl} (${spl.map(([k, n]) => `${n} de ${k}`).join(', ')})`) : null,
        r.olts ? fila('Placas de OLT', r.olts) : null,
        r.uniones.fusiones || r.uniones.conectores ? fila('Uniones', [contar(r.uniones.fusiones, 'fusión', 'fusiones'), contar(r.uniones.conectores, 'conector', 'conectores')].filter(Boolean).join(' · ')) : null)
      : null;
    if (nSpl) lineas.push(`Splitters: ${nSpl} (${spl.map(([k, n]) => `${n} de ${k}`).join(', ')})`);

    // Wispro: las cajas que no tiene ubicadas o que están en otro lugar.
    let wispro = null;
    if (r.conWispro) {
      const sin = r.sinUbicacionWispro;
      const lejos = r.lejosDeWispro;
      const acc = h('div.ficha-acciones.zona-wispro-acciones');
      if (sin.length) {
        acc.append(boton(`Copiar coordenadas de ${sin.length === 1 ? 'la que falta' : `las ${sin.length} que faltan`}`,
          (ev) => copiar(acciones.tablaCoordenadas(sin), 'Coordenadas copiadas: pegalas en una planilla o cargalas en Wispro', ev.currentTarget.parentElement),
          { title: 'Nombre, NAP de Wispro, latitud y longitud de cada una (separados por tabulaciones)' }));
      }
      const confirmar = h('div.ficha-confirmar', { hidden: true });
      if (lejos.length) {
        acc.append(boton(`Llevar ${lejos.length === 1 ? 'la que está' : `las ${lejos.length} que están`} en otro lugar a la de Wispro`, () => {
          confirmar.replaceChildren(
            h('p', { text: `¿Mover ${plural(lejos.length, 'caja', 'cajas')} a la ubicación que tiene${lejos.length === 1 ? '' : 'n'} en Wispro? Los cables pegados a cada una se mueven con ella.` }),
            h('ul.zona-lista', {}, ...lejos.slice(0, 12).map((x) => h('li', { text: `${x.nombre}: ${formatLargo(x.lejos)}` }))),
            botones(
              boton('Sí, moverlas', async (ev) => {
                for (const btn of confirmar.querySelectorAll('button')) btn.disabled = true;
                ev.currentTarget.textContent = 'Moviendo…';
                await acciones.llevarVariasAWispro(lejos);
              }, { class: 'primario' }),
              boton('No', () => { confirmar.hidden = true; }),
            ),
          );
          confirmar.hidden = false;
          confirmar.scrollIntoView({ block: 'nearest' });
        }));
      }
      acc.append(boton('Copiar coordenadas de todas', (ev) => copiar(acciones.tablaCoordenadas(r.cajasLista), 'Coordenadas de las cajas copiadas',
        ev.currentTarget.parentElement), { title: 'Nombre, NAP de Wispro, latitud y longitud de cada caja de la zona' }));
      const texto = [
        sin.length ? `${plural(sin.length, 'caja no tiene', 'cajas no tienen')} ubicación en Wispro` : null,
        lejos.length ? `${plural(lejos.length, 'está', 'están')} en otro lugar que en Wispro (a ${formatLargo(Math.min(...lejos.map((x) => x.lejos)))} o más)` : null,
      ].filter(Boolean);
      wispro = h('div.zona-wispro', {},
        h('h3.zona-titulo', { text: 'Ubicación en Wispro' }),
        h('p.ficha-sub', { text: texto.length ? `${texto.join('; ')}.` : `Las ${plural(r.conWispro, 'caja', 'cajas')} de Wispro están donde dice Wispro.` }),
        acc, confirmar);
    } else if (r.cajasLista.length) {
      wispro = botones(boton('Copiar coordenadas de las cajas', (ev) => copiar(acciones.tablaCoordenadas(r.cajasLista), 'Coordenadas de las cajas copiadas',
        ev.currentTarget.parentElement), { title: 'Nombre, latitud y longitud de cada caja de la zona' }));
    }

    const LIMITE = 60;
    const cajas = r.cajasLista.length
      ? h('div.ficha-lista', {},
        h('p.ficha-sub', { text: `${plural(r.cajasLista.length, 'caja', 'cajas')} en la zona${r.cajasLista.length > LIMITE ? ` (las primeras ${LIMITE})` : ''}` }),
        h('ul.zona-cajas', {}, ...r.cajasLista.slice(0, LIMITE).map((x) => {
          const libres = x.resumen?.libres;
          const extra = [
            libres === null || libres === undefined ? null : (libres === 0 ? 'llena' : `${libres} ${libres === 1 ? 'libre' : 'libres'}`),
            x.wispro && !x.wispro.ubicacion ? 'sin ubicación en Wispro' : null,
            x.lejos !== null && x.lejos >= MISMO_LUGAR_M ? `a ${formatLargo(x.lejos)} de Wispro` : null,
          ].filter(Boolean).join(' · ');
          return h('li', {}, boton(x.nombre, () => acciones.irAElemento(x.id), { class: 'enlace' }), extra ? h('small', { text: ` ${extra}` }) : null);
        })))
      : null;
    const nada = !Object.values(e).some(Boolean) && !r.metros;
    const texto = [`Zona de ${tam}`, ...lineas].join('\n');
    abrir('zona', [
      h('p.ficha-sub', { text: `${vista ? 'Lo que se ve en la pantalla' : 'Zona marcada'}: ${tam}.` }),
      nada ? h('p.ficha-sub', { text: 'No hay nada de la red en esta zona.' }) : null,
      elementos.childElementCount ? elementos : null,
      cables.childElementCount ? h('h3.zona-titulo', { text: 'Cables' }) : null,
      cables.childElementCount ? cables : null,
      bocas ? h('h3.zona-titulo', { text: 'NAP' }) : null,
      bocas,
      carta ? h('h3.zona-titulo', { text: 'Cartas de empalme' }) : null,
      carta,
      wispro,
      cajas,
      botones(
        boton('Otra zona', () => acciones.otraZona(), { class: 'primario' }),
        nada ? null : boton('Copiar resumen', (ev) => copiar(texto, 'Resumen copiado: pegalo en un mensaje', ev.currentTarget.parentElement)),
        boton('Cerrar', () => acciones.cancelar()),
      ),
      h('p.ficha-nota', { text: 'Cuenta todo lo que hay en la zona, se vea o no en el mapa. Los metros de cable son los de la parte de cada cable que queda adentro.' }),
    ].filter(Boolean), { titulo: 'Zona', chip: tam, id: `z${r.caja.map((x) => x.toFixed(6)).join(',')}` });
    actual = { zona: r.caja };
  }

  // -------------------------------------------------------------- redes

  function redes({ lista, actualId, administra = true }) {
    // Quien administra puede mirar todas las redes juntas en un solo mapa.
    const todas = administra && lista.length > 1
      ? h('li', {},
        h('label.opcion', { for: 'red-todas' },
          h('input', { type: 'radio', name: 'red', id: 'red-todas', value: 'todas', checked: actualId === 'todas',
            onchange: () => acciones.elegirRed('todas') }),
          h('span', {}, h('strong', { text: 'Todas las redes' }),
            h('small', { text: `Las ${lista.length} redes en un solo mapa, para mirar y corregir; para agregar, elegí una red` })),
        ),
      )
      : null;
    const items = lista.map((r) => {
      const id = `red-${r.id}`;
      return h('li', {},
        h('label.opcion', { for: id },
          h('input', { type: 'radio', name: 'red', id, value: String(r.id), checked: r.id === actualId,
            onchange: () => acciones.elegirRed(r.id) }),
          h('span', {}, h('strong', { text: r.nombre }),
            h('small', { text: `${r.elementos} elemento${r.elementos === 1 ? '' : 's'} · ${r.cables} cable${r.cables === 1 ? '' : 's'}` })),
        ),
      );
    });

    // Crear redes y cambiarles el nombre: solo quien administra.
    const input = h('input', { type: 'text', name: 'nombre', placeholder: 'Cliente, localidad o despliegue', autocomplete: 'off', maxlength: 80 });
    const crear = administra ? h('form.ficha-form.ficha-nueva-red', { autocomplete: 'off', novalidate: true },
      h('label.campo', {}, h('span', { text: lista.length ? 'Nueva red' : 'Nombre de la primera red' }), input),
      botones(boton('Crear', null, { type: 'submit', class: 'primario' })),
    ) : null;
    if (crear) {
      enviar(crear, async () => {
        const nombre = input.value.trim();
        if (!nombre) throw new Error('Poné un nombre para la red.');
        await acciones.crearRed(nombre);
      });
    }

    const actualRed = lista.find((r) => r.id === actualId);
    let renombrar = null;
    if (actualRed && administra) {
      const nuevoNombre = h('input', { type: 'text', name: 'nombre', autocomplete: 'off', maxlength: 80, value: actualRed.nombre });
      renombrar = h('form.ficha-form.ficha-renombrar', { autocomplete: 'off', novalidate: true, hidden: true },
        h('label.campo', {}, h('span', { text: `Nuevo nombre de ${actualRed.nombre}` }), nuevoNombre),
        botones(boton('Guardar', null, { type: 'submit', class: 'primario' })),
      );
      enviar(renombrar, async () => {
        const nombre = nuevoNombre.value.trim();
        if (!nombre) throw new Error('Poné un nombre para la red.');
        await acciones.renombrarRed(actualRed.id, nombre);
      });
    }

    // Si la red está conectada con Wispro, se pueden traer sus cajas y sus clientes.
    const traer = actualRed && acciones.integracion.estado()?.wispro
      ? h('div.importar-acceso', {},
        h('p.ficha-sub', { text: `${actualRed.nombre} está conectada con Wispro: se pueden traer al mapa sus cajas y sus clientes.` }),
        botones(boton('Traer cajas y clientes de Wispro', () => acciones.traerDeWispro())))
      : null;

    let intro;
    if (lista.length) {
      intro = lista.length === 1 && !administra
        ? `Trabajás con la red ${lista[0].nombre}.`
        : 'Cada red (un cliente, una localidad, un despliegue) tiene sus propios elementos y cables. Elegí con cuál trabajar.';
    } else {
      intro = administra
        ? 'Todavía no hay redes. Cada red (un cliente, una localidad, un despliegue) tiene sus propios elementos y cables.'
        : 'Tu usuario todavía no tiene ninguna red asignada: pedile a quien administra traza que te asigne la tuya.';
    }
    abrir('redes', [
      h('p.ficha-sub', { text: intro }),
      lista.length ? h('ul.ficha-opciones', {}, ...items, todas) : null,
      renombrar ? h('div.ficha-acciones.ficha-acciones-chicas', {},
        boton('Cambiar el nombre de esta red', () => {
          renombrar.hidden = !renombrar.hidden;
          if (!renombrar.hidden) renombrar.elements.nombre.focus();
        }, { class: 'enlace' })) : null,
      renombrar,
      traer,
      crear,
      administra && acciones.usuarios ? h('div.ficha-acciones.ficha-acciones-chicas.ficha-usuarios-acceso', {},
        boton('Usuarios: quién entra y qué redes ve', () => acciones.usuarios.abrir(), { class: 'enlace' })) : null,
    ], { titulo: 'Redes', onCerrar: () => (lista.length ? acciones.cancelar() : null) });
    if (!lista.length && crear) input.focus({ preventScroll: true });
  }

  // ------------------------------------------------------------ usuarios

  // Quién entra y qué redes ve. Lo guarda el servicio de sesión (auth/usuarios);
  // solo quien administra llega acá. Cada cambio vuelve a pedir la lista.
  function usuarios({ lista, redes: listaRedes, yo }) {
    const nombreDe = (id) => listaRedes.find((r) => r.id === id)?.nombre ?? `red ${id}`;
    const describir = (u) => {
      if (u.administra) return 'Administra: ve todas las redes y maneja usuarios';
      if (!u.redes.length) return 'Sin redes asignadas todavía';
      return `Ve ${u.redes.map(nombreDe).join(', ')}`;
    };
    const ultimo = (u) => (u.ultimo_acceso ? `Entró por última vez el ${formatFecha(u.ultimo_acceso)}` : 'Todavía no entró');

    async function refrescar() {
      const res = await acciones.usuarios.listar();
      usuarios({ lista: res.usuarios, redes: listaRedes, yo });
    }

    // Las redes de un usuario: administra (todas) o una lista para tildar.
    function camposRedes(prefijo, u = null) {
      const administra = h('input', { type: 'checkbox', name: 'administra', id: `${prefijo}-administra`, checked: u ? u.administra : false });
      const casillas = listaRedes.map((r) => h('li', {},
        h('label.opcion', { for: `${prefijo}-red-${r.id}` },
          h('input', { type: 'checkbox', name: 'red', id: `${prefijo}-red-${r.id}`, value: String(r.id), checked: Boolean(u?.redes?.includes(r.id)) }),
          h('span', {}, h('strong', { text: r.nombre })),
        ),
      ));
      const listaCasillas = h('ul.ficha-opciones.usuarios-redes', { hidden: administra.checked }, ...casillas);
      administra.addEventListener('change', () => { listaCasillas.hidden = administra.checked; });
      const bloque = h('div.usuarios-permisos', {},
        h('label.opcion', { for: `${prefijo}-administra` }, administra,
          h('span', {}, h('strong', { text: 'Administra' }), h('small', { text: 'Ve todas las redes, crea redes y maneja los usuarios' }))),
        listaRedes.length ? listaCasillas : h('p.ficha-sub', { text: 'Todavía no hay redes para asignar.' }),
      );
      const leer = () => (administra.checked ? null : casillas.map((li) => li.querySelector('input')).filter((i) => i.checked).map((i) => Number(i.value)));
      return { bloque, leer };
    }

    const filas = lista.map((u) => {
      const esYo = u.nombre === yo;
      let abierto = null; // el formulario desplegado bajo este usuario
      const zona = h('div.usuarios-zona');
      const mostrar = (form) => {
        abierto = abierto === form ? null : form;
        zona.replaceChildren(...(abierto ? [abierto] : []));
        if (abierto) abierto.querySelector('input:not([type=checkbox]), input')?.focus({ preventScroll: true });
      };

      // Redes
      const permisos = camposRedes(`u-${u.nombre}`, u);
      const formRedes = h('form.ficha-form.usuarios-form', { autocomplete: 'off', novalidate: true },
        permisos.bloque,
        botones(boton('Guardar redes', null, { type: 'submit', class: 'primario' }), boton('Cancelar', () => mostrar(formRedes))),
      );
      enviar(formRedes, async () => {
        await acciones.usuarios.cambiar(u.nombre, { redes: permisos.leer() });
        acciones.integracion.toast(`Redes de ${u.nombre} guardadas`);
        await refrescar();
      });

      // Contraseña
      const clave = h('input', { type: 'password', name: 'clave', autocomplete: 'new-password', minlength: 8, maxlength: 256 });
      const formClave = h('form.ficha-form.usuarios-form', { autocomplete: 'off', novalidate: true },
        h('label.campo', {}, h('span', { text: `Nueva contraseña de ${u.nombre} (8 caracteres o más)` }), clave),
        h('p.ficha-sub', { text: esYo ? 'Seguís conectado en este navegador; en los demás hay que volver a entrar.' : 'Se le cierran las sesiones abiertas: entra de nuevo con la nueva.' }),
        botones(boton('Cambiar contraseña', null, { type: 'submit', class: 'primario' }), boton('Cancelar', () => mostrar(formClave))),
      );
      enviar(formClave, async () => {
        if (clave.value.length < 8) throw new Error('La contraseña tiene que tener al menos 8 caracteres.');
        await acciones.usuarios.cambiar(u.nombre, { clave: clave.value });
        acciones.integracion.toast(`Contraseña de ${u.nombre} cambiada`);
        await refrescar();
      });

      // Quitar
      const confirmar = confirmacion(`¿Quitar el usuario ${u.nombre}? Deja de poder entrar; lo que cargó queda en el mapa.`, async () => {
        await acciones.usuarios.quitar(u.nombre);
        acciones.integracion.toast(`Usuario ${u.nombre} quitado`);
        await refrescar();
      });
      confirmar.querySelector('button.peligro').textContent = 'Sí, quitar';

      return h('li.usuarios-item', {},
        h('div.usuarios-nombre', {}, h('strong', { text: u.nombre }), esYo ? h('span.chip', { text: 'vos' }) : null),
        h('p.ficha-sub', { text: describir(u) }),
        h('p.ficha-sub.usuarios-ultimo', { text: ultimo(u) }),
        h('div.usuarios-acciones', {},
          esYo ? null : boton('Redes', () => mostrar(formRedes)),
          boton('Contraseña', () => mostrar(formClave)),
          esYo ? null : boton('Quitar', () => { mostrar(null); confirmar.hidden = false; confirmar.scrollIntoView({ block: 'nearest' }); }),
        ),
        zona,
        confirmar,
      );
    });

    // Nuevo usuario
    const nombre = h('input', { type: 'text', name: 'nombre', autocomplete: 'off', autocapitalize: 'none', spellcheck: 'false', maxlength: 64,
      placeholder: 'cuadrilla1, juan.perez…' });
    const claveNueva = h('input', { type: 'password', name: 'clave', autocomplete: 'new-password', minlength: 8, maxlength: 256 });
    const permisosNuevo = camposRedes('nuevo');
    const crear = h('form.ficha-form.usuarios-form.usuarios-nuevo', { autocomplete: 'off', novalidate: true },
      h('h3', { text: 'Nuevo usuario' }),
      h('label.campo', {}, h('span', { text: 'Usuario' }), nombre),
      h('label.campo', {}, h('span', { text: 'Contraseña (8 caracteres o más)' }), claveNueva),
      permisosNuevo.bloque,
      botones(boton('Crear usuario', null, { type: 'submit', class: 'primario' })),
    );
    enviar(crear, async () => {
      const n = nombre.value.trim();
      if (!n) throw new Error('Poné el nombre de usuario.');
      if (claveNueva.value.length < 8) throw new Error('La contraseña tiene que tener al menos 8 caracteres.');
      const redes = permisosNuevo.leer();
      if (redes && !redes.length && listaRedes.length) throw new Error('Tildá al menos una red, o que administre.');
      await acciones.usuarios.crear({ nombre: n, clave: claveNueva.value, redes });
      acciones.integracion.toast(`Usuario ${n} creado`);
      await refrescar();
    });

    abrir('usuarios', [
      h('p.ficha-sub', { text: 'Cada usuario entra con su nombre y contraseña y ve solo las redes que se le asignan. Quien administra ve todas y maneja esta lista.' }),
      h('ul.usuarios-lista', {}, ...filas),
      crear,
    ], { titulo: 'Usuarios', chip: String(lista.length), id: 'usuarios' });
  }

  // --------------------------------------------------- traer de Wispro

  let aperturasImportar = 0;

  // Todas las cajas de Wispro y sus clientes al mapa: primero qué se agregaría (sin
  // cambiar nada), después todo de una vez, y se puede deshacer (también más tarde:
  // la última importación se ofrece al volver a esta pantalla).
  function importarWispro({ redId, nombre }) {
    aperturasImportar += 1;
    const id = `importar-${redId}-${aperturasImportar}`; // otra apertura no pisa a esta
    // Las OLTs de Wispro elegidas se recuerdan en este navegador (sin elegir: las que
    // propone el servidor, todas menos las que parecen reemplazadas por otra).
    const claveOlts = `ftth.importar.olts.${redId}`;
    const oltsGuardadas = () => {
      try {
        const v = JSON.parse(localStorage.getItem(claveOlts) ?? 'null');
        return Array.isArray(v) && v.every((x) => typeof x === 'string') ? v : null;
      } catch {
        return null;
      }
    };
    const guardarOlts = (lista) => {
      try {
        if (lista) localStorage.setItem(claveOlts, JSON.stringify(lista));
        else localStorage.removeItem(claveOlts);
      } catch { /* sin almacenamiento: se elige cada vez */ }
    };
    const vista = {
      previa: null, error: null, resultado: null, deshecho: null, quitados: null,
      agregando: false, deshaciendo: false, recalculando: false, confirmar: false, confirmarOlt: null, foco: null,
      cajas: true, clientes: true, igual: new Set(), olts: oltsGuardadas(),
    };
    const esta = () => !root.hidden && modo === 'importar' && root.dataset.id === id;
    const conPanel = () => Boolean(acciones.integracion.estado()?.panel);
    const marca = (clave) => vista.foco === clave; // el elemento que recibe el foco al pintar
    let agregarBtn = null;

    function pintar() {
      abrir('importar', contenido(), { titulo: 'Traer de Wispro', chip: nombre, id });
      const destino = vista.foco ? root.querySelector('[data-foco]') : null;
      if (destino) {
        destino.focus({ preventScroll: true });
        (destino.closest('.ficha-confirmar') ?? destino).scrollIntoView({ block: 'nearest' }); // con sus botones
      }
      vista.foco = null;
    }

    // Mientras se espera al servidor, nada se puede tocar dos veces (sin rehacer la ficha).
    function ocupar(btn, texto) {
      for (const el of root.querySelectorAll('.ficha-cuerpo input, .ficha-cuerpo button')) el.disabled = true;
      if (btn) btn.textContent = texto;
      anunciar(texto);
    }

    // Lo leído: las OLTs que quedaron elegidas y, de las dudosas marcadas, las que siguen.
    function tomar(previa) {
      vista.previa = previa;
      vista.olts = (previa.olts ?? []).filter((g) => g.elegida).map((g) => g.id);
      const dudosas = new Set(previa.cajas.dudosas.map((d) => d.id));
      vista.igual = new Set([...vista.igual].filter((i) => dudosas.has(i)));
    }

    async function pedirPrevia(leerWispro) {
      let previa = await acciones.integracion.previaImportacion(redId, { olts: vista.olts, leer: leerWispro });
      // Lo guardado ya no corresponde a ninguna OLT de Wispro: se vuelve a lo que propone el servidor.
      const conocidas = new Set((previa.olts ?? []).map((g) => g.id));
      if (vista.olts?.length && !vista.olts.some((o) => conocidas.has(o))) {
        vista.olts = null;
        guardarOlts(null);
        previa = await acciones.integracion.previaImportacion(redId, { leer: false });
      }
      return previa;
    }

    function leer() {
      Object.assign(vista, { previa: null, error: null, confirmar: false, confirmarOlt: null });
      pintar();
      pedirPrevia(true)
        .then((previa) => {
          tomar(previa);
          vista.foco = 'resumen';
        })
        .catch((err) => {
          vista.error = err.message;
          vista.foco = 'error';
        })
        .finally(() => { if (esta()) pintar(); });
    }

    // Volver a calcular sin dejar de mostrar lo que hay (al elegir otras OLTs, al quitar).
    function recalcular(foco) {
      vista.recalculando = true;
      ocupar(null, 'Calculando…');
      pedirPrevia(false)
        .then((previa) => {
          tomar(previa);
          vista.foco = foco;
        })
        .catch((err) => {
          acciones.integracion.aviso(err.message);
          vista.foco = foco;
        })
        .finally(() => {
          vista.recalculando = false;
          if (esta()) pintar();
        });
    }

    function elegirOlt(oltId, si) {
      const elegidas = new Set(vista.olts ?? []);
      if (si) elegidas.add(oltId);
      else elegidas.delete(oltId);
      vista.olts = [...elegidas];
      vista.quitados = null;
      guardarOlts(vista.olts);
      recalcular(`olt-${oltId}`);
    }

    const textoAgregados = (res) => {
      const { cajas = 0, clientes = 0 } = res.agregados ?? {};
      return cajas || clientes
        ? `Se agregaron ${plural(cajas, 'caja', 'cajas')} y ${plural(clientes, 'cliente', 'clientes')}.`
        : 'No había nada nuevo para agregar.';
    };
    // porque: por qué queda lo que no se quitó (en singular y en plural).
    const POR_TOCADO = ['ya se tocó o tiene cables o carta', 'ya se tocaron o tienen cables o carta'];
    const POR_OLT = ['se dibujó a mano, se tocó o tiene cables o carta', 'se dibujaron a mano, se tocaron o tienen cables o carta'];
    const textoQuitados = (res, porque = POR_TOCADO) => `Se quitaron ${plural(res.quitados, 'elemento', 'elementos')}`
      + (res.quedan ? `; ${plural(res.quedan, 'queda', 'quedan')} porque ${porque[res.quedan === 1 ? 0 : 1]}.` : '.');

    async function agregar(btn) {
      const p = vista.previa;
      vista.agregando = true;
      vista.quitados = null;
      ocupar(btn, 'Agregando…');
      try {
        const res = await acciones.integracion.importarRed(redId, {
          cajas: vista.cajas && p.cajas.nuevas > 0,
          clientes: vista.clientes && p.clientes.nuevos > 0,
          igual: [...vista.igual],
          olts: vista.olts ?? undefined,
        });
        if (res) {
          vista.resultado = res;
          vista.foco = 'resultado';
          // Si se cerró esta pantalla mientras tanto, igual se avisa (y cómo deshacerlo).
          if (!esta()) {
            acciones.integracion.aviso(`${textoAgregados(res)}${res.elementos.length
              ? ' Para deshacerlo: tocá el nombre de la red y «Traer cajas y clientes de Wispro».' : ''}`);
          }
        }
      } catch (err) {
        acciones.integracion.aviso(err.message);
        vista.foco = 'agregar';
      } finally {
        vista.agregando = false;
        if (esta()) pintar();
      }
    }

    async function deshacer(btn, version, despues) {
      vista.deshaciendo = true;
      ocupar(btn, 'Quitando…');
      try {
        const res = await acciones.integracion.deshacerImportacion(redId, version);
        if (res) despues(res);
      } catch (err) {
        acciones.integracion.aviso(err.message);
      } finally {
        vista.deshaciendo = false;
      }
    }

    // Deshacer lo que se acaba de agregar.
    const deshacerRecien = (btn) => deshacer(btn, vista.resultado.version, (res) => {
      vista.deshecho = res;
      vista.foco = 'deshecho';
    }).then(() => { if (esta()) pintar(); });

    // Deshacer la última importación (de otra vez): después se vuelve a leer qué falta.
    const deshacerUltima = (btn) => deshacer(btn, vista.previa.ultima.version, (res) => {
      vista.quitados = { ...res, porque: POR_TOCADO };
    }).then(() => { if (esta()) leer(); });

    // Quitar del mapa lo que se trajo de una OLT que no se usa.
    async function quitarOlt(btn, g) {
      vista.deshaciendo = true;
      ocupar(btn, 'Quitando…');
      try {
        const res = await acciones.integracion.quitarOlts(redId, [g.id]);
        if (res) vista.quitados = { ...res, porque: POR_OLT };
      } catch (err) {
        acciones.integracion.aviso(err.message);
      } finally {
        vista.deshaciendo = false;
        vista.confirmarOlt = null;
      }
      if (esta()) recalcular('resumen');
    }

    const hayAlgo = () => {
      const p = vista.previa;
      return (vista.cajas && p.cajas.nuevas > 0) || (vista.clientes && p.clientes.nuevos > 0) || vista.igual.size > 0;
    };
    const actualizar = () => { if (agregarBtn) agregarBtn.disabled = !hayAlgo(); };

    // Casillas: cambiarlas no rehace la ficha (el foco y lo desplegado quedan donde están).
    function casilla(texto, detalle, { marcada, deshabilitada, cambiar, foco = false }) {
      const input = h('input', { type: 'checkbox', checked: marcada, disabled: deshabilitada, 'data-foco': foco });
      input.addEventListener('change', () => {
        cambiar(input.checked);
        actualizar();
      });
      return h('label.opcion', {}, input, h('span', {}, h('strong', { text: texto }), h('small', { text: detalle })));
    }

    // Lo que no se agrega, plegado: el motivo y algunos nombres.
    const plegado = (resumen, lineas) => h('details.importar-omitidos', {}, h('summary', { text: resumen }),
      h('ul', {}, ...lineas.map((t) => h('li', { text: t }))));
    const mayuscula = (t) => t.charAt(0).toUpperCase() + t.slice(1);

    // NAPs de Wispro cerca de una caja del mapa sin vincular: pueden ser la misma.
    function bloqueDudosas(dudosas, ocupado) {
      if (!dudosas.length) return null;
      const grupos = new Map();
      for (const d of dudosas) {
        if (!grupos.has(d.caja.id)) grupos.set(d.caja.id, { caja: d.caja, naps: [] });
        grupos.get(d.caja.id).naps.push(d);
      }
      const una = dudosas.length === 1;
      return h('div.importar-dudosas', {},
        h('p.ficha-sub', { text: una
          ? 'Esta caja de Wispro está cerca de una caja del mapa que no está vinculada, y puede ser la misma: si lo es, abrí la del mapa y vinculala desde su ficha; si es otra, marcala para agregarla.'
          : 'Estas cajas de Wispro están cerca de una caja del mapa que no está vinculada, y pueden ser la misma: si lo son, abrí la del mapa y vinculala desde su ficha; si son otras, marcalas para agregarlas.' }),
        ...[...grupos.values()].map(({ caja, naps }) => h('div.importar-dudosa', {},
          h('p', {}, `${caja.nombre}, en el mapa: `,
            boton(`abrir ${caja.nombre}`, () => acciones.seleccionar('elemento', caja.id), { class: 'integ-enlace', disabled: ocupado })),
          ...naps.map((d) => casilla(`Agregar ${d.nombre}`, `De Wispro, a ${d.distancia_m} m de ${caja.nombre}`, {
            marcada: vista.igual.has(d.id),
            deshabilitada: ocupado,
            cambiar: (si) => { if (si) vista.igual.add(d.id); else vista.igual.delete(d.id); },
          })))));
    }

    // Las OLTs de Wispro: se traen las cajas (y los clientes de esas cajas) de las marcadas.
    function bloqueOlts(olts, ocupado) {
      if (olts.length < 2) return null;
      return h('section.importar-bloque', { 'aria-label': 'OLTs de Wispro' },
        h('h3', { text: 'OLTs de Wispro' }),
        h('p.ficha-sub', { text: 'Se traen las cajas de las OLTs marcadas, con sus clientes.' }),
        ...olts.map((g) => {
          const contratos = g.con_contratos ? `${g.con_contratos} con contratos` : 'ninguna con contratos';
          const detalle = `${plural(g.cajas, 'caja', 'cajas')}, ${contratos}.`
            + (g.reemplazada ? ' Parece reemplazada por otra: sus cajas están en el mismo lugar que las de otra OLT.' : '');
          const elegir = casilla(g.nombre, detalle, {
            marcada: g.elegida, deshabilitada: ocupado, foco: marca(`olt-${g.id}`), cambiar: (si) => elegirOlt(g.id, si),
          });
          return [elegir, g.elegida ? null : enMapaDeOlt(g, ocupado)];
        }));
    }

    // Lo que ya está en el mapa de una OLT que no se trae: se puede quitar (con confirmación).
    function enMapaDeOlt(g, ocupado) {
      const partes = [g.en_mapa ? plural(g.en_mapa, 'caja', 'cajas') : null,
        g.clientes_en_mapa ? plural(g.clientes_en_mapa, 'cliente', 'clientes') : null].filter(Boolean);
      if (!partes.length) return null;
      if (vista.confirmarOlt === g.id) {
        return h('div.ficha-confirmar', {},
          h('p', { text: `Se quitan del mapa las cajas y los clientes de ${g.nombre} que trajo una importación y no se tocaron después. ¿Quitarlos?`,
            tabindex: '-1', 'data-foco': marca('confirmar-olt') }),
          botones(
            boton('Sí, quitarlos', (ev) => quitarOlt(ev.currentTarget, g), { class: 'peligro', disabled: ocupado }),
            boton('No', () => {
              vista.confirmarOlt = null;
              vista.foco = `quitar-${g.id}`;
              pintar();
            }, { disabled: ocupado }),
          ));
      }
      return h('p.importar-en-mapa', {}, `En el mapa hay ${partes.join(' y ')} de esta OLT: `,
        boton(g.clientes_en_mapa ? 'quitarlos' : 'quitarlas', () => {
          vista.confirmarOlt = g.id;
          vista.foco = 'confirmar-olt';
          pintar();
        }, { class: 'integ-enlace', disabled: ocupado, 'data-foco': marca(`quitar-${g.id}`) }));
    }

    function bloqueUltima(ultima, ocupado) {
      if (!ultima) return null;
      const texto = `${formatFecha(ultima.fecha)}, por ${ultima.usuario ?? '—'}: ${plural(ultima.elementos, 'elemento sigue', 'elementos siguen')} en el mapa.`;
      return h('section.importar-bloque', { 'aria-label': 'Última importación' },
        h('h3', { text: 'Última importación' }),
        h('p.ficha-sub', { text: texto }),
        vista.confirmar
          ? h('div.ficha-confirmar', {},
            h('p', { text: 'Se quitan las cajas y los clientes de esa importación que no se tocaron después ni tienen cables, equipos o uniones. ¿Quitarlos?', tabindex: '-1', 'data-foco': marca('confirmar') }),
            botones(
              boton('Sí, quitarlos', (ev) => deshacerUltima(ev.currentTarget), { class: 'peligro', disabled: ocupado }),
              boton('No', () => {
                vista.confirmar = false;
                vista.foco = 'ultima';
                pintar();
              }, { disabled: ocupado }),
            ))
          : botones(boton('Deshacer esa importación…', () => {
            vista.confirmar = true;
            vista.foco = 'confirmar';
            pintar();
          }, { disabled: ocupado, 'data-foco': marca('ultima') })));
    }

    function vistaPrevia() {
      const p = vista.previa;
      const { cajas, clientes } = p;
      const ocupado = vista.agregando || vista.deshaciendo || vista.recalculando;
      const avisos = [...(p.errores ?? [])];
      const otras = p.misma_cuenta ?? [];
      if (otras.length) {
        const nombres = otras.length > 3 ? `${otras.slice(0, 3).join(', ')} y ${otras.length - 3} más` : otras.join(', ');
        avisos.push(`Esta cuenta de Wispro también está conectada a ${nombres}: se traen todas sus cajas y contratos, también los de ${otras.length === 1 ? 'esa red' : 'esas redes'}.`);
      }
      const bloqueCajas = h('section.importar-bloque', { 'aria-label': 'Cajas' },
        h('h3', { text: 'Cajas' }),
        casilla(cajas.nuevas ? `Agregar ${plural(cajas.nuevas, 'caja', 'cajas')}` : 'No hay cajas nuevas',
          `Donde las tiene Wispro, con su nombre y ya vinculadas: muestran sus clientes${conPanel() ? ' y potencias' : ''}.`,
          { marcada: vista.cajas && cajas.nuevas > 0, deshabilitada: cajas.nuevas === 0 || ocupado, cambiar: (si) => { vista.cajas = si; } }),
        cajas.ya ? h('p.ficha-sub', { text: `${plural(cajas.ya, 'ya está', 'ya están')} en el mapa.` }) : null,
        bloqueDudosas(cajas.dudosas ?? [], ocupado),
        cajas.omitidas.length
          ? plegado(`${plural(cajas.omitidas.length, 'no se agrega', 'no se agregan')}`, cajas.omitidas.map((x) => `${x.nombre}: ${x.motivo}`))
          : null);
      const bloqueClientes = h('section.importar-bloque', { 'aria-label': 'Clientes' },
        h('h3', { text: 'Clientes' }),
        casilla(clientes.nuevos ? `Agregar ${plural(clientes.nuevos, 'cliente', 'clientes')}` : 'No hay clientes nuevos',
          'Cada uno en su ubicación de Wispro, vinculado a su contrato.',
          { marcada: vista.clientes && clientes.nuevos > 0, deshabilitada: clientes.nuevos === 0 || ocupado, cambiar: (si) => { vista.clientes = si; } }),
        clientes.ya ? h('p.ficha-sub', { text: `${plural(clientes.ya, 'ya está', 'ya están')} en el mapa.` }) : null,
        ...clientes.omitidos.map((o) => plegado(`${mayuscula(o.motivo)} (${o.cantidad})`,
          [...o.ejemplos, ...(o.cantidad > o.ejemplos.length ? [`y ${o.cantidad - o.ejemplos.length} más`] : [])])));
      agregarBtn = boton(vista.agregando ? 'Agregando…' : 'Agregar al mapa', (ev) => agregar(ev.currentTarget),
        { class: 'primario', disabled: ocupado || !hayAlgo(), 'data-foco': marca('agregar') });
      const resumen = `En Wispro: ${plural(cajas.total, 'caja', 'cajas')} y ${plural(clientes.total, 'contrato', 'contratos')}.`;
      return [
        vista.quitados ? h('p.ficha-sub', { text: textoQuitados(vista.quitados, vista.quitados.porque), tabindex: '-1', 'data-foco': marca('resumen') }) : null,
        h('p', { text: resumen, tabindex: '-1', 'data-foco': marca('resumen') && !vista.quitados }),
        avisos.length ? h('ul.integ-errores', {}, ...avisos.map((e) => h('li', { text: e }))) : null,
        bloqueOlts(p.olts ?? [], ocupado),
        bloqueCajas,
        bloqueClientes,
        botones(agregarBtn, boton('Cancelar', () => acciones.cancelar(), { disabled: ocupado })),
        h('p.ficha-nota', { text: `Wispro leído ${I.haceCuanto(p.wispro?.leido)}. Se agrega todo junto y después se puede deshacer. `
          + 'Lo que no se agrega se puede corregir en Wispro y volver a traer, o cargar a mano.' }),
        bloqueUltima(p.ultima, ocupado),
      ];
    }

    function vistaResultado() {
      const r = vista.resultado;
      const d = vista.deshecho;
      const nota = r.elementos.length && !d
        ? `Las cajas ya muestran sus clientes${conPanel() ? ' y potencias' : ''}. Si algo no quedó bien, «Deshacer» quita lo agregado (salvo lo que ya se haya tocado); también se puede más tarde, desde esta misma pantalla.`
        : null;
      return [
        h('p', { text: textoAgregados(r), tabindex: '-1', 'data-foco': marca('resultado') }),
        d ? h('p.ficha-sub', { text: textoQuitados(d), tabindex: '-1', 'data-foco': marca('deshecho') }) : null,
        nota ? h('p.ficha-sub', { text: nota }) : null,
        botones(
          boton('Listo', () => acciones.cancelar(), { class: 'primario', disabled: vista.deshaciendo }),
          r.elementos.length && !d ? boton('Deshacer', (ev) => deshacerRecien(ev.currentTarget), { disabled: vista.deshaciendo }) : null,
        ),
      ];
    }

    function contenido() {
      agregarBtn = null;
      if (vista.resultado) return vistaResultado();
      if (vista.previa) return vistaPrevia();
      if (vista.error) {
        return [h('p.integ-error', { text: vista.error, tabindex: '-1', 'data-foco': marca('error') }),
          botones(boton('Reintentar', leer, { class: 'primario' }), boton('Cancelar', () => acciones.cancelar()))];
      }
      return [h('p.ficha-sub', { text: 'Leyendo Wispro: qué cajas y qué clientes faltan en el mapa…' })];
    }

    leer();
  }

  // ---------------------------------------------------------- utilidades

  function ocupado(form, si) {
    for (const el of form.querySelectorAll('button, input, select, textarea')) el.disabled = si;
  }

  function recordarCable(valores) {
    try {
      if (valores) localStorage.setItem('ftth.cable', JSON.stringify(valores));
      return JSON.parse(localStorage.getItem('ftth.cable')) ?? {};
    } catch {
      return {};
    }
  }

  return {
    cerrar,
    abierta: () => !root.hidden,
    modo: () => modo,
    actual: () => actual,
    formElemento,
    verElemento,
    formCable,
    verCable,
    verRecorrido,
    verPuerto,
    verTraza,
    verZona,
    redes,
    usuarios,
    importarWispro,
  };
}
