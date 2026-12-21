// Las herramientas de carga: su barra (ver, elementos, cable), que se muestra con
// «Editar red»; lo que pasa al tocar el mapa en cada modo, la mira de los teléfonos,
// el dibujo y la edición del trazado de los cables, y las acciones de la ficha.
// Une mapa, red y API.

import { api } from './api.js';
import { ELEMENTOS, conArticulo, formatLargo, sugerirNombre } from './modelo.js';
import { svgIcono } from './iconos.js';
import { setupRed } from './red.js';
import { setupFicha } from './ficha.js';
import { setupCarta } from './carta.js';
import { setupSenal } from './senal.js';
import { setupOlt } from './olt.js';
import { setupMapaClientes } from './mapa-clientes.js';
import { arbolDePuerto, coloresDeTramo, extremoEquipo, lugarDeCorte, recorrido, trazaAlNodo } from './fibras.js';
import { setupFiltros } from './filtros.js';
import { cajaDe, resumenZona, tablaCoordenadas } from './zona.js';
import { setupPasar } from './pasar.js';
import { normalizarPon } from './clientes-filtro.js';

const RED_KEY = 'ftth.red';
// «Editar red» prendido o apagado, en este navegador ('0': las herramientas quedan guardadas).
const EDITAR_KEY = 'ftth.editar';
// Lo que tapan las barras de arriba (la principal y la de herramientas) al encuadrar algo.
const ARRIBA = 110;
// Quien administra puede mirar todas las redes juntas en un solo mapa (ahí no se carga nada nuevo).
const TODAS = 'todas';
const RED_TODAS = { id: TODAS, nombre: 'Todas las redes', todas: true };
const $ = (id) => document.getElementById(id);
// En pantallas táctiles el dedo tapa lo que toca: se trabaja con una mira fija
// en el centro del mapa y botones, además del toque directo.
const tactil = () => window.matchMedia('(pointer: coarse)').matches;

function largoDe(puntos) {
  let total = 0;
  for (let i = 1; i < puntos.length; i += 1) total += puntos[i - 1].lngLat.distanceTo(puntos[i].lngLat);
  return total;
}

const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;

export function setupHerramientas({ map, maplibregl, usuario, administra = true, notify, toast, filtros: menuFiltros = null }) {
  const red = setupRed({ map, maplibregl, usuario });
  const barra = $('herramientas');
  const chip = $('red-chip');
  const editarBoton = $('editar-toggle');
  const modoPanel = $('modo');
  const modoTexto = $('modo-texto');
  const modoBotones = $('modo-botones');
  const mira = $('mira');
  const canvas = map.getCanvas();

  let modo = 'ver'; // ver | punto | cable | mover | trazado | zona | cortar
  let tipoPunto = null;
  let moviendo = null; // elemento que se está moviendo
  let vertices = []; // cable en curso: [{ lngLat, nodo }]
  let trazado = null; // { feature, puntos: [{ lngLat, nodo }], elegido, cambiado }
  let arrastre = null; // { i, desde, movido, medio }
  let redes = [];
  let redActual = null;
  // Marcar una zona para contar lo que hay: la primera esquina (o donde se apretó el mouse).
  let zona = null; // { inicio: LngLat | null, presion: { lngLat, point } | null, arrastrando }
  let zonaVista = null; // la zona que muestra la ficha: [oeste, sur, este, norte]
  // Cortar un cable: cuál y dónde (lo que devuelve lugarDeCorte, con lo que va a pasar ahí).
  let corte = null; // { feature, lugar: null | { indice | tramo, punto, … }, enviando }

  // ------------------------------------------------------------- errores

  // Conflictos: otro usuario cambió o borró lo que se estaba editando.
  function resolverConflicto(err, clase, feature) {
    if (err.status === 409 && err.data?.actual) {
      red.aplicar(clase === 'elemento' ? { elemento: err.data.actual } : { cable: err.data.actual });
      setModo('ver');
      mostrar({ clase, feature: err.data.actual });
      notify(err.message);
      return true;
    }
    if (err.status === 404 && feature) {
      red.quitar(clase, feature.id);
      setModo('ver');
      ficha.cerrar();
      notify(err.message);
      return true;
    }
    return false;
  }

  // ------------------------------------------------------------- acciones

  // Una respuesta que llega cuando el usuario ya cambió de red se descarta.
  const otraRed = (redId) => red.state.red !== redId;

  const acciones = {
    async guardarElemento(cuerpo, feature) {
      const redId = red.state.red;
      let res;
      try {
        res = feature
          ? await api(`api/elementos/${feature.id}`, { method: 'PUT', body: { ...cuerpo, version: feature.properties.version } })
          : await api('api/elementos', { method: 'POST', body: { ...cuerpo, red: redId } });
      } catch (err) {
        if (otraRed(redId)) return;
        if (feature && resolverConflicto(err, 'elemento', feature)) return;
        throw err;
      }
      if (otraRed(redId)) return;
      red.aplicar(res);
      red.dibujar([]);
      const nombre = res.elemento.properties.nombre;
      if (feature) {
        mostrar({ clase: 'elemento', feature: res.elemento });
        toast(`${nombre} guardado`);
      } else {
        ficha.cerrar();
        pista();
        toast(`${nombre} agregado`);
      }
    },
    async guardarCable(cuerpo, feature) {
      const redId = red.state.red;
      let res;
      try {
        res = feature
          ? await api(`api/cables/${feature.id}`, { method: 'PUT', body: { ...cuerpo, version: feature.properties.version } })
          : await api('api/cables', { method: 'POST', body: { ...cuerpo, red: redId } });
      } catch (err) {
        if (otraRed(redId)) return;
        if (feature && resolverConflicto(err, 'cable', feature)) return;
        if (!feature && err.status === 409 && err.data?.faltan) {
          // Un elemento por el que pasaba el cable ya no existe: ese punto queda
          // suelto (en el mismo lugar) y el formulario sigue abierto para guardar.
          soltarFaltantes(err.data.faltan);
          red.recargar().catch(() => {});
          throw new Error(`${err.message} Ese punto quedó suelto en el mismo lugar: guardá de nuevo.`);
        }
        throw err;
      }
      if (otraRed(redId)) return;
      red.aplicar(res);
      const nombre = res.cable.properties.nombre;
      if (feature) {
        mostrar({ clase: 'cable', feature: res.cable });
        toast(`${nombre} guardado`);
      } else {
        vertices = [];
        red.dibujar([]);
        ficha.cerrar();
        pista();
        toast(`${nombre} agregado · ${formatLargo(res.cable.properties.largo_m)}`);
      }
    },
    async borrarElemento(feature) {
      const redId = red.state.red;
      try {
        const res = await api(`api/elementos/${feature.id}?version=${feature.properties.version}`, { method: 'DELETE' });
        if (otraRed(redId)) return;
        red.aplicar(res);
        ficha.cerrar();
        toast(`${feature.properties.nombre} borrado`);
      } catch (err) {
        if (otraRed(redId)) return;
        if (!resolverConflicto(err, 'elemento', feature)) notify(err.message);
      }
    },
    async borrarCable(feature) {
      const redId = red.state.red;
      try {
        const res = await api(`api/cables/${feature.id}?version=${feature.properties.version}`, { method: 'DELETE' });
        if (otraRed(redId)) return;
        red.aplicar(res);
        ficha.cerrar();
        toast(`${feature.properties.nombre} borrado`);
      } catch (err) {
        if (otraRed(redId)) return;
        if (!resolverConflicto(err, 'cable', feature)) notify(err.message);
      }
    },
    moverElemento(feature) {
      ficha.cerrar();
      setModo('mover');
      moviendo = feature;
      red.seleccionar('elemento', feature.id);
      pista();
    },
    // Cortar un cable en dos: se elige el punto en el mapa y se confirma.
    cortarCable(feature) {
      ficha.cerrar();
      setModo('cortar');
      corte = { feature, lugar: null, enviando: false };
      red.seleccionar('cable', feature.id);
      pista();
    },
    // Volver a hacer uno con dos cables que terminan en el mismo elemento.
    async unirCables(a, b) {
      const redId = red.state.red;
      const fa = red.state.cables.get(a.id) ?? a;
      const fb = red.state.cables.get(b.id) ?? b;
      try {
        const res = await api('api/cables/unir', {
          method: 'POST',
          body: { a: fa.id, b: fb.id, version_a: fa.properties.version, version_b: fb.properties.version },
        });
        if (otraRed(redId)) return;
        red.aplicar(res);
        const u = res.union;
        toast(`${fa.properties.nombre || 'Cable'} y ${fb.properties.nombre || 'el otro'} son un solo cable${u.botella_quitada ? ' (se quitó la botella del corte)' : ''}`);
        acciones.seleccionar('cable', fa.id);
      } catch (err) {
        if (otraRed(redId)) return;
        if (err.status === 409 && err.data?.actual) red.aplicar({ cable: err.data.actual });
        notify(err.message);
      }
    },
    editarTrazado(feature) {
      ficha.cerrar();
      setModo('trazado');
      const coords = feature.geometry.coordinates;
      const nodos = feature.properties.nodos ?? [];
      trazado = {
        feature,
        puntos: coords.map(([lng, lat], i) => ({ lngLat: new maplibregl.LngLat(lng, lat), nodo: nodos[i] ?? null })),
        elegido: null,
        cambiado: false,
      };
      // Para editarlo hay que ver todos sus puntos (la ficha pudo haber corrido el mapa).
      const vista = map.getBounds();
      if (coords.some((c) => !vista.contains(c))) {
        const lngs = coords.map((c) => c[0]);
        const lats = coords.map((c) => c[1]);
        map.fitBounds([[Math.min(...lngs), Math.min(...lats)], [Math.max(...lngs), Math.max(...lats)]], {
          padding: { top: ARRIBA, bottom: 150, left: 60, right: 70 }, maxZoom: Math.max(map.getZoom(), 16), duration: 0,
        });
      }
      red.seleccionar('cable', feature.id);
      dibujarTrazado();
      pista();
    },
    seleccionar(clase, id) {
      const feature = (clase === 'elemento' ? red.state.elementos : red.state.cables).get(id);
      if (!feature) return;
      setModo('ver');
      mostrar({ clase, feature });
    },
    cancelar() {
      const m = ficha.modo();
      const actual = ficha.actual();
      ficha.cerrar();
      if (m === 'form-elemento' && modo === 'punto') {
        red.dibujar([]);
        pista();
        return;
      }
      if (m === 'form-cable' && modo === 'cable' && vertices.length) {
        // Se vuelve al dibujo, que sigue en pie.
        red.dibujar(dibujoCable());
        pista();
        return;
      }
      if ((m === 'form-elemento' || m === 'form-cable') && actual?.feature) {
        const sel = red.seleccionado();
        if (sel) mostrar(sel);
        return;
      }
      red.seleccionar(null);
    },
    async elegirRed(id) {
      try {
        await elegirRed(id);
        ficha.cerrar();
      } catch (err) {
        notify(err.message);
      }
    },
    async crearRed(nombre) {
      const res = await api('api/redes', { method: 'POST', body: { nombre } });
      redes = (await api('api/redes')).redes;
      await elegirRed(res.red.id);
      ficha.cerrar();
      toast(`Red ${res.red.nombre} creada`);
    },
    async renombrarRed(id, nombre) {
      const res = await api(`api/redes/${id}`, { method: 'PUT', body: { nombre } });
      redes = (await api('api/redes')).redes;
      if (redActual?.id === id) pintarRed(redes.find((r) => r.id === id) ?? res.red);
      ficha.redes({ lista: redes, actualId: redActual?.id ?? null, administra });
      toast(`La red ahora se llama ${res.red.nombre}`);
    },
    // En «todas las redes» se mira y se corrige lo que hay, pero no se dibuja nada nuevo.
    soloLectura: () => Boolean(redActual?.todas),
    // El nombre de la red de un elemento, cuando hace falta aclararlo (todas las redes juntas).
    nombreRed(id) {
      if (!redActual?.todas) return null;
      return redes.find((r) => r.id === id)?.nombre ?? `red ${id}`;
    },

    // --- usuarios (solo quien administra; el servicio de sesión los guarda)
    usuarios: {
      listar: () => api('auth/usuarios'),
      crear: (datos) => api('auth/usuarios', { method: 'POST', body: datos }),
      cambiar: (nombre, datos) => api(`auth/usuarios/${encodeURIComponent(nombre)}`, { method: 'PUT', body: datos }),
      quitar: (nombre) => api(`auth/usuarios/${encodeURIComponent(nombre)}`, { method: 'DELETE' }),
      cambiarMiClave: (actual, nueva) => api('auth/clave', { method: 'POST', body: { actual, nueva } }),
      abrir: () => abrirUsuarios(),
    },

    // --- carta de empalme y recorridos
    abrirCarta(feature, ext = null, opciones = {}) {
      setModo('ver');
      red.limpiarRecorrido();
      ficha.cerrar();
      red.seleccionar('elemento', feature.id);
      carta.abrir(feature.id, { ext, ...opciones });
    },
    // Al cerrar la carta vuelve la ficha del elemento (o un aviso si ya no existe).
    alCerrarCarta(id, aviso) {
      if (aviso) {
        notify(aviso);
        return;
      }
      const feature = red.state.elementos.get(id);
      if (!feature) return;
      red.seleccionar('elemento', id);
      ficha.verElemento(feature);
    },
    verCableDesdeCarta(cableId) {
      carta.cerrar({ silencioso: true });
      acciones.seleccionar('cable', cableId);
    },
    // De un puerto de una placa vinculada, a sus ONT en el tablero de la OLT (encima de
    // la carta: al cerrarlo se vuelve a ella).
    verOntsDePon(oltLeida, interfaz) {
      olt.abrir('onts', { red: oltLeida.red, pon: `${oltLeida.nombre}|${interfaz}` });
    },
    // Y de la placa, a su lugar en el chasis dibujado.
    verPlacaEnOlt(oltLeida, placa) {
      olt.abrir('equipos', { red: oltLeida.red, placa: { olt: oltLeida.nombre, slot: placa.slot } });
    },
    verRecorrido(elementoId, ext, { desdeCarta = false } = {}) {
      const resultado = recorrido(red.state, elementoId, ext);
      if (carta.abierta()) carta.cerrar({ silencioso: true });
      setModo('ver');
      red.seleccionar(null);
      const elemento = red.state.elementos.get(elementoId);
      ficha.verRecorrido({
        resultado,
        elementoId,
        ext,
        volver: desdeCarta && elemento ? () => acciones.abrirCarta(red.state.elementos.get(elementoId) ?? elemento, ext) : null,
      });
      red.resaltarRecorrido(resultado.segmentos);
      encuadrar(resultado.lineas.flat(), elemento?.geometry.coordinates);
    },
    // Lo que alimenta un puerto PON según las cartas, marcado en el mapa (desde la carta
    // del nodo o desde el tablero de la OLT). false si ese puerto no está unido a nada.
    verPuertoEnMapa(equipoId, n) {
      const eq = red.state.equipos.get(equipoId);
      const arbol = eq ? arbolDePuerto(red.state, equipoId, n) : null;
      if (!arbol) {
        toast('Ese puerto todavía no está unido a ninguna fibra en el mapa');
        return false;
      }
      if (carta.abierta()) carta.cerrar({ silencioso: true });
      olt.cerrar({ devolverFoco: false });
      setModo('ver');
      red.seleccionar(null);
      const nodo = red.state.elementos.get(eq.elemento);
      ficha.verPuerto({
        equipo: eq,
        n,
        arbol,
        volver: nodo ? () => acciones.abrirCarta(red.state.elementos.get(eq.elemento) ?? nodo, extremoEquipo(eq.id, 's', n)) : null,
      });
      red.resaltarRecorrido(arbol.tramos.map((t) => ({ coords: t.coords, ...coloresDeTramo(red.state, t) })));
      encuadrar(arbol.tramos.flatMap((t) => t.coords), nodo?.geometry.coordinates);
      return true;
    },
    // La traza de una caja (o un cliente, o una botella) hasta el nodo, marcada en el mapa
    // como en SmartOLT: por la fibra si las cartas llevan la luz hasta ahí; si no, por los cables.
    verTraza(elementoId) {
      const traza = trazaAlNodo(red.state, elementoId);
      const elemento = red.state.elementos.get(elementoId);
      if (!traza || !elemento) return;
      if (carta.abierta()) carta.cerrar({ silencioso: true });
      setModo('ver');
      red.seleccionar(null);
      ficha.verTraza({
        elementoId,
        traza,
        volver: () => {
          const f = red.state.elementos.get(elementoId);
          if (f) acciones.seleccionar('elemento', elementoId);
          else ficha.cerrar();
        },
      });
      red.resaltarRecorrido(traza.segmentos);
      encuadrar(traza.segmentos.flatMap((x) => x.coords), elemento.geometry.coordinates);
    },
    limpiarRecorrido() {
      red.limpiarRecorrido();
    },
    toast: (texto) => toast(texto),
    // Lleva un elemento a otro lugar (la ubicación de Wispro de una caja): los cables pegados
    // a él lo siguen, como al moverlo a mano.
    async llevarA(feature, [lon, lat]) {
      const redId = red.state.red;
      const actual = red.state.elementos.get(feature.id) ?? feature;
      try {
        const res = await api(`api/elementos/${feature.id}`, { method: 'PUT', body: { lon, lat, version: actual.properties.version } });
        if (otraRed(redId)) return null;
        red.aplicar(res);
        const n = res.cables?.length ?? 0;
        toast(`${actual.properties.nombre} movido a la ubicación de Wispro${n ? ` (y ${plural(n, 'cable', 'cables')})` : ''}`);
        if (red.seleccionado()?.feature?.id === feature.id) asegurarVisible([lon, lat]);
        return res;
      } catch (err) {
        if (otraRed(redId)) return null;
        if (!resolverConflicto(err, 'elemento', actual)) notify(err.message);
        return null;
      }
    },

    // Varias cajas a su ubicación de Wispro (desde la zona), de a una; al final se rehace la zona.
    async llevarVariasAWispro(lista) {
      let movidas = 0;
      for (const x of lista) {
        const f = red.state.elementos.get(x.id);
        const destino = x.wispro?.ubicacion;
        if (!f || !destino) continue;
        try {
          const res = await api(`api/elementos/${f.id}`, { method: 'PUT', body: { lon: destino[0], lat: destino[1], version: f.properties.version } });
          red.aplicar(res);
          movidas += 1;
        } catch (err) {
          notify(`${f.properties.nombre}: ${err.message}`);
          if (err.status === 409 && err.data?.actual) red.aplicar({ elemento: err.data.actual });
        }
      }
      toast(movidas ? `${plural(movidas, 'caja movida', 'cajas movidas')} a la ubicación de Wispro` : 'No se movió ninguna caja');
      if (zonaVista) mostrarZona(zonaVista, { mover: false, vista: ficha.actual()?.vista });
    },
    // --- zona: lo que hay en un rectángulo del mapa
    limpiarZona() {
      zonaVista = null;
      red.dibujarZona(null);
    },
    otraZona: () => setModo('zona'),
    tablaCoordenadas,
    irAElemento(id) {
      const f = red.state.elementos.get(id);
      if (!f) return;
      setModo('ver');
      map.jumpTo({ center: f.geometry.coordinates, zoom: Math.max(map.getZoom(), 17) });
      acciones.seleccionar('elemento', id);
    },

    // --- Wispro y el panel de la OLT (se configuran en el servidor)
    integracion: {
      // Si la red actual está conectada: null mientras se averigua.
      estado: () => estadoIntegracion(),
      leer: (tipo, id, { refrescar = false, candidatas = false } = {}) => api(
        `api/integracion/${tipo}?elemento=${id}${refrescar ? '&refrescar=1' : ''}${candidatas ? '&candidatas=1' : ''}`,
        { espera: 60000 },
      ),
      medir: (tipo, id) => api(`api/integracion/${tipo}/medir`, { method: 'POST', body: { elemento: id }, espera: 120000 }),
      async importar(napId, ids) {
        const redId = red.state.red;
        const res = await api('api/integracion/nap/importar', { method: 'POST', body: { elemento: napId, contratos: ids }, espera: 60000 });
        if (otraRed(redId)) return null;
        red.aplicar(res);
        return res;
      },
      // Guarda en la caja de traza con qué NAP de Wispro se corresponde.
      async vincularNap(feature, nap) {
        const redId = red.state.red;
        const actual = red.state.elementos.get(feature.id) ?? feature;
        const datos = { ...(actual.properties.datos ?? {}), wispro_nap: nap.id, wispro_nap_nombre: nap.nombre };
        try {
          const res = await api(`api/elementos/${feature.id}`, { method: 'PUT', body: { datos, version: actual.properties.version } });
          if (!otraRed(redId)) red.aplicar(res);
        } catch (err) {
          if (!otraRed(redId) && err.status === 409 && err.data?.actual) red.aplicar({ elemento: err.data.actual });
          throw err;
        }
      },
      // Confirma que un cliente del mapa es el de un contrato de Wispro (queda vinculado).
      async vincularCliente(clienteId, contratoId) {
        const redId = red.state.red;
        const res = await api('api/integracion/vincular', { method: 'POST', body: { cliente: clienteId, contrato: contratoId }, espera: 60000 });
        if (otraRed(redId)) return null;
        red.aplicar(res);
        return res;
      },
      // Ese cliente no es el de ese contrato: se deshace el vínculo y no se lo vuelve a
      // proponer (con deshacer: se vuelve a considerar).
      async desvincularCliente(clienteId, contratoId, { deshacer = false } = {}) {
        const redId = red.state.red;
        const body = { cliente: clienteId, contrato: contratoId, ...(deshacer ? { deshacer: true } : {}) };
        const res = await api('api/integracion/desvincular', { method: 'POST', body, espera: 60000 });
        if (otraRed(redId)) return null;
        red.aplicar(res);
        return res;
      },
      // Traer de Wispro todas las cajas y sus clientes: lo que falta (sin cambiar nada),
      // agregarlo de una vez y deshacerlo.
      previaImportacion(redId, { olts = null, leer = true } = {}) {
        const consulta = new URLSearchParams({ red: String(redId) });
        if (olts) consulta.set('olts', olts.length ? olts.join(',') : '-'); // '-': ninguna
        if (!leer) consulta.set('leer', '0'); // con la última lectura de Wispro
        return api(`api/integracion/importacion?${consulta}`, { espera: 60000 });
      },
      async importarRed(redId, opciones) {
        const res = await api('api/integracion/importacion', { method: 'POST', body: { red: redId, ...opciones }, espera: 90000 });
        if (otraRed(redId)) return null;
        red.aplicar(res);
        encuadrar(res.elementos.map((e) => e.geometry.coordinates));
        return res;
      },
      async quitarOlts(redId, olts) {
        const res = await api('api/integracion/importacion/quitar', { method: 'POST', body: { red: redId, olts }, espera: 60000 });
        if (otraRed(redId)) return null;
        red.aplicar(res);
        return res;
      },
      async deshacerImportacion(redId, version) {
        const res = await api('api/integracion/importacion/deshacer', { method: 'POST', body: { red: redId, version }, espera: 60000 });
        if (otraRed(redId)) return null;
        red.aplicar(res);
        return res;
      },
      toast: (texto) => toast(texto),
      aviso: (texto) => notify(texto),
    },
    // Abre la pantalla para traer de Wispro las cajas y los clientes de la red actual.
    traerDeWispro() {
      if (!redActual) return;
      if (modo !== 'ver') setModo('ver');
      red.seleccionar(null);
      ficha.importarWispro({ redId: redActual.id, nombre: redActual.nombre });
    },
  };

  // Si la red está conectada con Wispro y con el panel de la OLT: se pregunta una
  // vez por red y, cuando llega la respuesta, se rehace la ficha que esté abierta.
  // Si la pregunta falla (sin señal al entrar), se repite en una ficha posterior.
  const REPREGUNTAR_INTEGRACION_MS = 20 * 1000;
  let integracionRed = { red: null, estado: null, fallo: 0 };
  function estadoIntegracion() {
    const redId = red.state.red;
    if (!redId || redId === TODAS) return null;
    const repreguntar = integracionRed.red === redId && integracionRed.fallo
      && Date.now() - integracionRed.fallo > REPREGUNTAR_INTEGRACION_MS;
    if (integracionRed.red !== redId || repreguntar) {
      integracionRed = { red: redId, estado: null, fallo: 0 };
      api(`api/integracion?red=${redId}`).then((estado) => {
        if (integracionRed.red !== redId) return;
        integracionRed.estado = estado;
        if (!estado.wispro && !estado.panel) return;
        const sel = red.seleccionado();
        if (sel?.clase === 'elemento' && ficha.modo() === 'elemento') ficha.verElemento(sel.feature);
      }, () => {
        if (integracionRed.red === redId) integracionRed.fallo = Date.now();
      });
    }
    return integracionRed.estado;
  }

  // La señal: luz, sentido y tráfico (botón del mapa; la carta y las fichas usan sus datos).
  const senal = setupSenal({
    map,
    red,
    irA: (id) => {
      const f = red.state.elementos.get(id);
      if (!f) return;
      if (carta.abierta()) carta.cerrar({ silencioso: true });
      map.jumpTo({ center: f.geometry.coordinates, zoom: Math.max(map.getZoom(), 18) });
      acciones.seleccionar('elemento', id);
    },
    abrirOlt: (pestana) => olt.abrir(pestana),
  });
  // «Caídos»: solo los clientes caídos (o los que coinciden con lo escrito) en el mapa.
  const mapaClientes = setupMapaClientes({
    map,
    red,
    senal,
    irA: (id) => {
      const f = red.state.elementos.get(id);
      if (!f) return;
      if (carta.abierta()) carta.cerrar({ silencioso: true });
      setModo('ver');
      map.jumpTo({ center: f.geometry.coordinates, zoom: Math.max(map.getZoom(), 18) });
      acciones.seleccionar('elemento', id);
    },
  });
  acciones.senal = {
    estados: () => senal.estados(),
    caja: (id) => senal.caja(id),
    pon: (id) => senal.pon(id),
    pedir: () => senal.pedirTodo(),
    on: (fn) => senal.on(fn),
  };

  const ficha = setupFicha({ root: $('ficha'), red, acciones });
  // El menú de filtros: qué se ve en el mapa y contar lo que hay en una zona.
  const filtros = menuFiltros ? setupFiltros({
    red,
    panel: menuFiltros.panel,
    boton: menuFiltros.boton,
    cerrarMenu: menuFiltros.cerrar,
    alZona: () => setModo('zona'),
    alVista: () => contarLoQueSeVe(),
  }) : null;
  const carta = setupCarta({ root: $('carta'), red, acciones, toast });
  // El tablero de la OLT: desde ahí se salta a una caja, a un cliente o a varios.
  const olt = setupOlt({
    root: $('olt'),
    red,
    senal,
    toast,
    acciones: {
      redActual: () => redActual,
      redes: () => redes,
      irAElemento(id) {
        const f = red.state.elementos.get(id);
        if (!f) return;
        olt.cerrar({ devolverFoco: false });
        setModo('ver');
        map.jumpTo({ center: f.geometry.coordinates, zoom: Math.max(map.getZoom(), 17) });
        acciones.seleccionar('elemento', id);
      },
      // La carta de empalme de un nodo, en un puerto de su placa (desde el chasis de la OLT).
      abrirCarta(id, ext = null) {
        const f = red.state.elementos.get(id);
        if (!f) return;
        olt.cerrar({ devolverFoco: false });
        map.jumpTo({ center: f.geometry.coordinates, zoom: Math.max(map.getZoom(), 17) });
        acciones.abrirCarta(f, ext, { elegir: true });
      },
      verPuertoEnMapa: (equipoId, n) => acciones.verPuertoEnMapa(equipoId, n),
      irAClientes(ids) {
        const puntos = ids.map((id) => red.state.elementos.get(id)?.geometry.coordinates).filter(Boolean);
        if (!puntos.length) return;
        olt.cerrar({ devolverFoco: false });
        setModo('ver');
        ficha.cerrar();
        red.seleccionar(null);
        const lons = puntos.map((p) => p[0]);
        const lats = puntos.map((p) => p[1]);
        map.fitBounds([[Math.min(...lons), Math.min(...lats)], [Math.max(...lons), Math.max(...lats)]],
          { padding: { top: ARRIBA, bottom: 70, left: 70, right: 70 }, maxZoom: 18, duration: 0 });
        if (!senal.activa()) senal.alternar(true); // para verlos en rojo o en verde
      },
    },
  });
  // Cuando llega el estado de las ONT, la ficha abierta se rehace (cuentas de tráfico).
  senal.on(() => {
    if (zonaVista && ficha.modo() === 'zona') {
      mostrarZona(zonaVista, { mover: false, vista: ficha.actual()?.vista });
      return;
    }
    const sel = red.seleccionado();
    if (!sel) return;
    if (ficha.modo() === 'cable' && sel.clase === 'cable') ficha.verCable(sel.feature);
    else if (ficha.modo() === 'elemento' && sel.clase === 'elemento') ficha.verElemento(sel.feature);
  });

  // Al pasar el mouse sobre una NAP: bocas, clientes y potencias (como el mapa de SmartOLT).
  const pasar = setupPasar({
    map, maplibregl, red, senal,
    activo: () => modo === 'ver' && !carta.abierta() && !olt.abierta(),
  });

  // Muestra en el mapa un conjunto de puntos, sin que lo tape la ficha.
  function encuadrar(puntos, respaldo) {
    const lista = puntos.length ? puntos : (respaldo ? [respaldo] : []);
    if (!lista.length) return;
    const lngs = lista.map((p) => p[0]);
    const lats = lista.map((p) => p[1]);
    const hoja = $('ficha');
    const panel = hoja.hidden ? null : hoja.getBoundingClientRect();
    const w = window.innerWidth;
    const alto = window.innerHeight;
    const padding = w < 900
      ? { top: ARRIBA, bottom: panel ? Math.min(alto - 160, Math.max(40, alto - panel.top + 24)) : 70, left: 40, right: 40 }
      : { top: ARRIBA, bottom: 70, left: 60, right: panel ? Math.min(w - 200, Math.max(40, w - panel.left + 40)) : 60 };
    if (lista.length === 1) {
      map.easeTo({ center: lista[0], zoom: Math.max(map.getZoom(), 17), padding, duration: 400 });
      return;
    }
    map.fitBounds([[Math.min(...lngs), Math.min(...lats)], [Math.max(...lngs), Math.max(...lats)]], { padding, maxZoom: 18, duration: 500 });
  }

  // ----------------------------------------------------------- cortar

  // Qué va a pasar con el corte elegido: en una caja con carta se corta ahí; en un
  // poste o en un punto suelto se agrega una botella.
  function textoCorte({ feature, lugar }) {
    const props = feature.properties;
    const x = lugar.indice !== undefined ? props.nodos?.[lugar.indice] : null;
    const el = x !== null && x !== undefined ? red.state.elementos.get(x) : null;
    const conCarta = el && ['nodo', 'caja', 'nap', 'botella'].includes(el.properties.tipo);
    const sigue = `${props.nombre || 'el cable'} (2)`;
    if (conCarta) return `Cortar en ${el.properties.nombre}: las fibras que pasan quedan empalmadas ahí y de ahí en adelante es «${sigue}».`;
    const botella = nombreBotellaCorte();
    if (el) return `Cortar en ${el.properties.nombre}: se agrega la botella ${botella} en el poste, con las fibras empalmadas, y de ahí en adelante es «${sigue}».`;
    return `Cortar acá: se agrega la botella ${botella}, con las fibras empalmadas, y de ahí en adelante es «${sigue}».`;
  }

  const nombreBotellaCorte = () => sugerirNombre(ELEMENTOS.botella.prefijo, red.nombres('elemento', 'botella'));

  async function confirmarCorte() {
    if (!corte?.lugar || corte.enviando) return;
    const redId = red.state.red;
    const { feature, lugar } = corte;
    const body = { version: feature.properties.version, nombre: nombreBotellaCorte() };
    if (lugar.indice !== undefined) body.indice = lugar.indice;
    else Object.assign(body, { tramo: lugar.tramo, punto: lugar.punto });
    corte.enviando = true;
    pista();
    try {
      const res = await api(`api/cables/${feature.id}/cortar`, { method: 'POST', body });
      if (otraRed(redId)) return;
      red.aplicar(res);
      setModo('ver');
      const nuevo = res.cables[1];
      const donde = res.corte.botella ? `la botella nueva ${res.corte.nombre}` : res.corte.nombre;
      toast(`${feature.properties.nombre || 'Cable'} cortado en ${donde}: de ahí en adelante es «${nuevo.properties.nombre || 'otro cable'}»`);
      acciones.seleccionar('cable', nuevo.id);
    } catch (err) {
      if (otraRed(redId)) return;
      if (corte) corte.enviando = false;
      if (err.status === 409 && err.data?.actual) {
        red.aplicar({ cable: err.data.actual });
        if (corte) corte.feature = err.data.actual;
      }
      notify(err.message);
      pista();
    }
  }

  // ------------------------------------------------------------- zona

  // Muestra lo que hay en una zona: la marca en el mapa y abre su resumen en la ficha. Las
  // bocas de las NAP y su ubicación en Wispro llegan con la señal (se piden si hacen falta).
  function mostrarZona(caja, { vista = false, mover = true } = {}) {
    if (modo !== 'ver') setModo('ver');
    red.seleccionar(null);
    zonaVista = caja;
    const pintar = () => {
      if (zonaVista !== caja) return;
      const resumen = resumenZona(red.state, caja, { cajas: (id) => senal.caja(id), wispro: (id) => senal.entrada(id) });
      ficha.verZona({ resumen, vista, ocultos: red.ocultos() });
      ficha.actual().vista = vista;
      red.dibujarZona(caja);
    };
    pintar();
    // La zona entera a la vista, sin que la tape la ficha (en el teléfono, la hoja de abajo).
    if (mover && !vista) encuadrar([[caja[0], caja[1]], [caja[2], caja[3]]]);
    senal.pedirTodo();
  }

  function contarLoQueSeVe() {
    if (!red.state.cargada) return;
    // Sin lo que tapan las barras de arriba y la ficha.
    const b = map.getBounds();
    mostrarZona([b.getWest(), b.getSouth(), b.getEast(), b.getNorth()], { vista: true });
  }

  function dibujarZonaEnCurso(hasta) {
    if (!zona?.inicio) return;
    const a = [zona.inicio.lng, zona.inicio.lat];
    if (!hasta) {
      red.dibujar([red.punto(a, { clase: 'marca' })]);
      return;
    }
    red.dibujar([red.punto(a, { clase: 'marca' })]);
    red.dibujarZona(cajaDe(a, [hasta.lng, hasta.lat]));
  }

  function terminarZona(a, b) {
    const caja = cajaDe([a.lng, a.lat], [b.lng, b.lat]);
    zona = null;
    red.dibujar([]);
    if (caja[0] === caja[2] || caja[1] === caja[3]) {
      toast('Esa zona no tiene superficie: marcá dos esquinas opuestas');
      return;
    }
    mostrarZona(caja);
  }

  // Toda la red de un vistazo (el botón de la barra de arriba).
  function verTodaLaRed() {
    const puntos = [];
    for (const e of red.state.elementos.values()) puntos.push(e.geometry.coordinates);
    for (const c of red.state.cables.values()) puntos.push(...c.geometry.coordinates);
    if (!puntos.length) {
      if (!redActual) abrirRedes();
      else toast(red.state.cargada ? 'Esta red todavía no tiene nada en el mapa' : 'La red todavía se está cargando');
      return;
    }
    encuadrar(puntos);
  }

  // La ficha puede tapar lo que se tocó (en el teléfono sube desde abajo; en
  // pantallas grandes ocupa la derecha): el mapa se corre para que quede a la vista.
  function asegurarVisible(coords) {
    const root = $('ficha');
    if (root.hidden) return;
    const panel = root.getBoundingClientRect();
    const p = map.project(coords);
    if (window.innerWidth < 900) {
      if (p.y < panel.top - 30 && p.y > ARRIBA) return;
      map.easeTo({ center: coords, offset: [0, panel.top / 2 - window.innerHeight / 2], duration: 350 });
      return;
    }
    const tapado = p.x > panel.left - 30 && p.x < panel.right + 30 && p.y > panel.top - 30 && p.y < panel.bottom + 30;
    if (!tapado) return;
    map.easeTo({ center: coords, offset: [panel.left / 2 - window.innerWidth / 2, 0], duration: 350 });
  }

  // Punto a mitad de camino (por largo) de una línea.
  function puntoMedio(coords) {
    const tramos = [];
    let total = 0;
    for (let i = 1; i < coords.length; i += 1) {
      const d = new maplibregl.LngLat(...coords[i - 1]).distanceTo(new maplibregl.LngLat(...coords[i]));
      tramos.push(d);
      total += d;
    }
    let resto = total / 2;
    for (let i = 0; i < tramos.length; i += 1) {
      if (resto <= tramos[i] && tramos[i] > 0) {
        const t = resto / tramos[i];
        const [a, b] = [coords[i], coords[i + 1]];
        return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
      }
      resto -= tramos[i];
    }
    return coords[0];
  }

  // Abre la ficha de lo tocado. `donde`: el punto tocado, que tiene que quedar a la vista.
  function mostrar(hit, donde = null) {
    red.seleccionar(hit.clase, hit.feature.id);
    if (hit.clase === 'elemento') {
      ficha.verElemento(hit.feature);
      asegurarVisible(hit.feature.geometry.coordinates);
    } else {
      ficha.verCable(hit.feature);
      asegurarVisible(donde ? [donde.lng, donde.lat] : puntoMedio(hit.feature.geometry.coordinates));
    }
  }

  // --------------------------------------------------------------- barra

  const botonesModo = [];
  function botonHerramienta({ icono, label, title, onclick }) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'tool';
    b.innerHTML = svgIcono(icono); // dibujos fijos del propio código, sin datos
    const texto = document.createElement('span');
    texto.textContent = label;
    b.append(texto);
    b.title = title ?? label;
    b.setAttribute('aria-pressed', 'false');
    b.addEventListener('click', onclick);
    return b;
  }

  const grupo = (...items) => {
    const g = document.createElement('div');
    g.className = 'tool-group';
    g.append(...items);
    return g;
  };
  const registrar = (b, modoBoton, tipo = null) => {
    botonesModo.push({ b, modo: modoBoton, tipo });
    return b;
  };

  barra.append(
    grupo(registrar(botonHerramienta({ icono: 'ver', label: 'Ver', title: 'Ver y tocar elementos', onclick: () => setModo('ver') }), 'ver')),
    grupo(...Object.entries(ELEMENTOS).map(([tipo, def]) => registrar(
      botonHerramienta({ icono: tipo, label: def.label, title: `Agregar: ${def.descripcion}`, onclick: () => setModo('punto', tipo) }),
      'punto', tipo,
    ))),
    grupo(registrar(botonHerramienta({ icono: 'cable', label: 'Cable', title: 'Dibujar un cable', onclick: () => setModo('cable') }), 'cable')),
  );

  // El botón de la red, en la barra de arriba: dice en cuál se está y abre la lista.
  chip.innerHTML = svgIcono('red');
  const chipNombre = document.createElement('span');
  chipNombre.textContent = 'Red';
  chip.append(chipNombre);
  chip.insertAdjacentHTML('beforeend', '<svg class="caret" viewBox="0 0 24 24" aria-hidden="true"><path d="m7 10 5 5 5-5"/></svg>');
  chip.addEventListener('click', abrirRedes);

  // «Editar red»: muestra u oculta las herramientas de carga. Con ellas guardadas el mapa queda
  // limpio para mirar; lo que se elige se recuerda en este navegador.
  let editando = true;
  try {
    editando = localStorage.getItem(EDITAR_KEY) !== '0';
  } catch {
    editando = true;
  }
  function ponerEdicion(si, { recordar = true } = {}) {
    editando = Boolean(si);
    if (!editando && (modo === 'punto' || modo === 'cable')) setModo('ver');
    barra.hidden = !editando;
    editarBoton.setAttribute('aria-pressed', String(editando));
    document.body.classList.toggle('editando', editando);
    if (!recordar) return;
    try {
      localStorage.setItem(EDITAR_KEY, editando ? '1' : '0');
    } catch {
      // sin almacenamiento: dura lo que la página
    }
  }
  editarBoton.hidden = false;
  editarBoton.addEventListener('click', () => ponerEdicion(!editando));

  function pintarBarra() {
    for (const item of botonesModo) {
      const activo = item.modo === modo && (item.modo !== 'punto' || item.tipo === tipoPunto);
      item.b.setAttribute('aria-pressed', String(activo));
    }
    barra.classList.toggle('sin-red', !redActual || !red.state.cargada || Boolean(redActual.todas));
    chip.classList.toggle('sin-elegir', !redActual);
  }
  red.on('cargada', () => pintarBarra());

  // ----------------------------------------------------------------- modos

  function setModo(nuevo, tipo = null) {
    if (!redActual && nuevo !== 'ver') {
      abrirRedes();
      return;
    }
    if (!red.state.cargada && nuevo !== 'ver') {
      notify(`Todavía no llegó la red ${redActual.nombre} del servidor; se sigue intentando sola. Cuando aparezca, ya se puede cargar.`);
      return;
    }
    if (redActual?.todas && (nuevo === 'punto' || nuevo === 'cable' || nuevo === 'trazado')) {
      notify('Estás mirando todas las redes juntas: acá se puede ver, editar y mover lo que hay, pero para agregar elementos o cables elegí una red.');
      return;
    }
    if (nuevo === modo && tipo === tipoPunto && nuevo !== 'ver') {
      // Volver a tocar la herramienta activa: cierra el formulario abierto, si lo hay.
      if (ficha.modo()?.startsWith('form-')) acciones.cancelar();
      return;
    }
    if (arrastre) terminarArrastre(null);
    vertices = [];
    trazado = null;
    moviendo = null;
    if (modo === 'zona' || zona) {
      zona = null;
      if (!map.dragPan.isEnabled()) map.dragPan.enable();
      if (!zonaVista) red.dibujarZona(null);
    }
    corte = null;
    if (nuevo === 'zona') {
      zona = { inicio: null, presion: null, arrastrando: false };
      zonaVista = null;
      red.dibujarZona(null);
    }
    if (ficha.modo()?.startsWith('form-') || (nuevo !== 'ver' && ficha.abierta())) ficha.cerrar();
    if (nuevo !== 'ver') red.seleccionar(null);
    modo = nuevo;
    tipoPunto = nuevo === 'punto' ? tipo : null;
    red.dibujar([]);
    canvas.style.cursor = nuevo === 'ver' ? '' : 'crosshair';
    if (nuevo === 'cable' || nuevo === 'trazado') map.doubleClickZoom.disable();
    else map.doubleClickZoom.enable();
    pintarBarra();
    pista();
  }

  function boton(text, onclick, { clase = '', disabled = false } = {}) {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = text;
    if (clase) b.className = clase;
    b.disabled = disabled;
    b.addEventListener('click', onclick);
    return b;
  }

  // El cartel de abajo: qué hacer en este modo y los botones que corresponden.
  function pista() {
    const t = tactil();
    const items = [];
    let texto = '';
    if (modo === 'punto' && !ficha.abierta()) {
      const que = conArticulo(ELEMENTOS[tipoPunto]);
      texto = t ? `Llevá la mira hasta donde va ${que}, o tocá el lugar.` : `Hacé clic donde va ${que}.`;
      if (t) items.push(boton('Colocar acá', () => colocarEnMira(), { clase: 'primario' }));
      items.push(boton('Listo', () => setModo('ver')));
    } else if (modo === 'mover' && moviendo) {
      const nombre = moviendo.properties.nombre || 'el elemento';
      texto = t ? `Llevá la mira a la nueva posición de ${nombre}, o tocá el lugar.` : `Hacé clic en la nueva posición de ${nombre}.`;
      if (t) items.push(boton('Mover acá', () => colocarEnMira(), { clase: 'primario' }));
      items.push(boton('Cancelar', () => volverAFicha('elemento', moviendo)));
    } else if (modo === 'cable' && ficha.modo() !== 'form-cable') {
      if (!vertices.length) {
        texto = t
          ? 'Llevá la mira al comienzo del cable y tocá Agregar punto. Sobre un poste o una caja, el cable queda pegado.'
          : 'Hacé clic donde empieza el cable. Si hacés clic sobre un poste o una caja, el cable queda pegado.';
      } else {
        const pegados = vertices.filter((v) => v.nodo !== null).length;
        texto = `${plural(vertices.length, 'punto', 'puntos')} · ${formatLargo(largoDe(vertices))}`
          + (pegados ? ` · ${plural(pegados, 'pegado', 'pegados')}` : '')
          + (t ? '' : ' · doble clic para terminar');
      }
      if (t) items.push(boton('Agregar punto', () => colocarEnMira(), { clase: vertices.length >= 2 ? '' : 'primario' }));
      if (vertices.length >= 2) items.push(boton('Terminar', terminarCable, { clase: 'primario' }));
      if (vertices.length) items.push(boton('Deshacer', deshacerVertice));
      items.push(boton(vertices.length ? 'Cancelar' : 'Listo', () => setModo('ver')));
    } else if (modo === 'cortar' && corte) {
      const props = corte.feature.properties;
      if (!corte.lugar) {
        texto = `Tocá ${props.nombre || 'el cable'} donde lo querés cortar: en una caja o botella, en un poste o en cualquier punto.`;
      } else {
        texto = textoCorte(corte);
        items.push(boton(corte.enviando ? 'Cortando…' : 'Cortar acá', () => confirmarCorte(), { clase: 'primario', disabled: corte.enviando }));
      }
      items.push(boton('Cancelar', () => volverAFicha('cable', corte.feature)));
    } else if (modo === 'zona' && zona) {
      if (!zona.inicio) {
        texto = t ? 'Tocá una esquina de la zona que querés contar.' : 'Arrastrá con el mouse sobre la zona que querés contar (o hacé clic en dos esquinas).';
      } else {
        texto = t ? 'Ahora tocá la esquina opuesta.' : 'Ahora hacé clic en la esquina opuesta.';
      }
      items.push(boton('Lo que se ve', () => contarLoQueSeVe(), { clase: zona.inicio ? '' : 'primario' }));
      items.push(boton('Cancelar', () => setModo('ver')));
    } else if (modo === 'trazado' && trazado) {
      const i = trazado.elegido;
      if (i === null) {
        texto = t
          ? 'Tocá un punto del cable para moverlo o quitarlo. Los puntos blancos agregan uno nuevo.'
          : 'Arrastrá los puntos para moverlos; los blancos agregan uno nuevo. Clic en un punto para quitarlo.';
      } else {
        texto = t
          ? `Punto ${i + 1} elegido: llevá la mira al lugar nuevo y tocá Mover acá, o tocá el lugar.`
          : `Punto ${i + 1} elegido: hacé clic en el lugar nuevo, o quitalo.`;
        if (t) items.push(boton('Mover acá', () => colocarEnMira(), { clase: 'primario' }));
        items.push(boton('Quitar punto', quitarPunto, { disabled: trazado.puntos.length <= 2 }));
      }
      items.push(boton('Guardar', guardarTrazado, { clase: i === null ? 'primario' : '', disabled: !trazado.cambiado }));
      items.push(boton('Cancelar', () => volverAFicha('cable', trazado.feature)));
    }
    modoTexto.textContent = texto;
    modoBotones.replaceChildren(...items);
    modoPanel.hidden = !texto;
    actualizarMira();
  }

  function actualizarMira() {
    const ver = tactil() && !ficha.abierta() && (
      modo === 'punto' || modo === 'mover' || modo === 'cable' || (modo === 'trazado' && (trazado && trazado.elegido !== null))
    );
    mira.hidden = !ver;
    if (ver) previsualizarMira();
  }

  function volverAFicha(clase, feature) {
    const id = feature?.id;
    setModo('ver');
    if (id) acciones.seleccionar(clase, id);
  }

  // ---------------------------------------------- la mira (pantallas táctiles)

  function centro() {
    const lngLat = map.getCenter();
    return { lngLat, point: map.project(lngLat) };
  }

  function colocarEnMira() {
    const { point, lngLat } = centro();
    if (modo === 'punto') abrirFormPunto(lngLat);
    else if (modo === 'mover') moverA(lngLat);
    else if (modo === 'cable') agregarVertice(point, lngLat);
    else if (modo === 'trazado' && (trazado && trazado.elegido !== null)) moverPunto(trazado.elegido, point, lngLat);
  }

  // Mientras se mueve el mapa, se ve a qué quedaría pegado el punto de la mira.
  function previsualizarMira() {
    if (mira.hidden) return;
    const { point, lngLat } = centro();
    const iman = modo === 'cable' || modo === 'trazado' ? red.imanEn(point, 26) : null;
    mira.classList.toggle('pegada', Boolean(iman));
    const destino = iman ? iman.lngLat : lngLat;
    if (modo === 'cable' && ficha.modo() !== 'form-cable') {
      red.dibujar(dibujoCable(destino, iman));
    } else if (modo === 'trazado' && (trazado && trazado.elegido !== null)) {
      // El punto elegido acompaña a la mira para ver cómo quedaría el cable.
      const puntos = trazado.puntos.slice();
      puntos[trazado.elegido] = { lngLat: destino, nodo: iman?.id ?? null };
      dibujarTrazado(iman ? [anillo(iman.lngLat)] : [], puntos);
    }
  }
  map.on('move', () => {
    if (!mira.hidden) previsualizarMira();
  });

  // ------------------------------------------------------------- elementos

  function abrirFormPunto(lngLat) {
    red.dibujar([red.punto([lngLat.lng, lngLat.lat], { clase: 'marca' })]);
    mira.hidden = true;
    modoPanel.hidden = true;
    ficha.formElemento({ tipo: tipoPunto, lngLat });
    // En el teléfono el formulario tapa media pantalla: la marca se sube. (En la
    // computadora no se corre el mapa entre un elemento y el siguiente.)
    if (window.innerWidth < 900) asegurarVisible([lngLat.lng, lngLat.lat]);
  }

  async function moverA(lngLat) {
    const f = moviendo;
    if (!f) return;
    const redId = red.state.red;
    moviendo = null;
    mira.hidden = true;
    modoPanel.hidden = true;
    try {
      const res = await api(`api/elementos/${f.id}`, {
        method: 'PUT',
        body: { lon: lngLat.lng, lat: lngLat.lat, version: f.properties.version },
      });
      if (otraRed(redId)) return;
      red.aplicar(res);
      // Si mientras tanto eligió otra herramienta, no se la cambia.
      if (modo !== 'mover') return toast(`${f.properties.nombre} movido`);
      setModo('ver');
      acciones.seleccionar('elemento', f.id);
      const n = res.cables?.length ?? 0;
      toast(`${f.properties.nombre} movido${n ? ` (y ${plural(n, 'cable', 'cables')})` : ''}`);
    } catch (err) {
      if (otraRed(redId)) return;
      if (!resolverConflicto(err, 'elemento', f)) {
        notify(err.message);
        if (modo === 'mover') {
          moviendo = f;
          pista();
        }
      }
    }
  }

  // ---------------------------------------------------------------- cables

  const anillo = (lngLat) => red.punto([lngLat.lng, lngLat.lat], { clase: 'iman' });

  function dibujoCable(cursor, iman) {
    const features = vertices.map((v, i) => red.punto([v.lngLat.lng, v.lngLat.lat], { clase: 'vertice', i }));
    const coords = vertices.map((v) => [v.lngLat.lng, v.lngLat.lat]);
    if (cursor) coords.push([cursor.lng, cursor.lat]);
    if (coords.length >= 2) {
      features.unshift({ type: 'Feature', properties: { clase: 'linea' }, geometry: { type: 'LineString', coordinates: coords } });
    }
    if (iman) features.push(anillo(iman.lngLat));
    return features;
  }

  function agregarVertice(point, lngLat) {
    const iman = red.imanEn(point, tactil() ? 26 : 20);
    const nuevo = { lngLat: iman ? iman.lngLat : lngLat, nodo: iman ? iman.id : null };
    const ultimo = vertices[vertices.length - 1];
    // Dos toques sobre el mismo lugar (o un doble clic) no agregan un tramo de largo cero.
    if (ultimo && ((nuevo.nodo !== null && nuevo.nodo === ultimo.nodo)
      || map.project(ultimo.lngLat).dist(map.project(nuevo.lngLat)) < 6)) return;
    vertices.push(nuevo);
    red.dibujar(dibujoCable());
    pista();
  }

  function deshacerVertice() {
    vertices.pop();
    red.dibujar(dibujoCable());
    pista();
  }

  function terminarCable() {
    if (vertices.length < 2) return;
    const coords = vertices.map((v) => [v.lngLat.lng, v.lngLat.lat]);
    const nodos = vertices.map((v) => v.nodo);
    red.dibujar(dibujoCable());
    mira.hidden = true;
    modoPanel.hidden = true;
    ficha.formCable({ coords, nodos, largo: largoDe(vertices) });
  }

  // ------------------------------------------------------- trazado de cables

  function dibujarTrazado(extra = [], pts = trazado.puntos) {
    const coords = pts.map((p) => [p.lngLat.lng, p.lngLat.lat]);
    const features = [{ type: 'Feature', properties: { clase: 'linea' }, geometry: { type: 'LineString', coordinates: coords } }];
    for (let i = 0; i < pts.length - 1; i += 1) {
      // Punto intermedio solo si el tramo se ve lo bastante largo para tocarlo.
      if (map.project(pts[i].lngLat).dist(map.project(pts[i + 1].lngLat)) < 36) continue;
      const a = pts[i].lngLat;
      const b = pts[i + 1].lngLat;
      features.push(red.punto([(a.lng + b.lng) / 2, (a.lat + b.lat) / 2], { clase: 'medio', i }));
    }
    pts.forEach((p, i) => features.push(red.punto(coords[i], { clase: i === trazado.elegido ? 'elegido' : 'vertice', i })));
    red.dibujar([...features, ...extra]);
  }

  function insertarPunto(i) {
    const a = trazado.puntos[i].lngLat;
    const b = trazado.puntos[i + 1].lngLat;
    trazado.puntos.splice(i + 1, 0, { lngLat: new maplibregl.LngLat((a.lng + b.lng) / 2, (a.lat + b.lat) / 2), nodo: null });
    trazado.cambiado = true;
    return i + 1;
  }

  function moverPunto(i, point, lngLat) {
    const iman = red.imanEn(point, tactil() ? 26 : 20);
    trazado.puntos[i] = { lngLat: iman ? iman.lngLat : lngLat, nodo: iman ? iman.id : null };
    trazado.elegido = null;
    trazado.cambiado = true;
    dibujarTrazado();
    pista();
  }

  function quitarPunto() {
    if (!trazado || trazado.elegido === null || trazado.puntos.length <= 2) return;
    trazado.puntos.splice(trazado.elegido, 1);
    trazado.elegido = null;
    trazado.cambiado = true;
    dibujarTrazado();
    pista();
  }

  function tocarTrazado(event) {
    const m = red.manijaEn(event.point, tactil() ? 22 : 10);
    if (m?.clase === 'vertice') {
      trazado.elegido = trazado.elegido === m.i ? null : m.i;
    } else if (m?.clase === 'medio') {
      trazado.elegido = insertarPunto(m.i);
    } else if (trazado.elegido !== null) {
      moverPunto(trazado.elegido, event.point, event.lngLat);
      return;
    } else {
      return;
    }
    dibujarTrazado();
    pista();
  }

  // Puntos pegados a elementos que otro usuario borró: quedan sueltos en su lugar.
  function soltarFaltantes(faltan) {
    const ids = new Set(faltan);
    for (const v of vertices) if (ids.has(v.nodo)) v.nodo = null;
    if (trazado) for (const p of trazado.puntos) if (ids.has(p.nodo)) p.nodo = null;
    const f = ficha.actual();
    if (ficha.modo() === 'form-cable' && f?.nodos) f.nodos = f.nodos.map((n) => (ids.has(n) ? null : n));
  }

  let guardando = false;
  async function guardarTrazado() {
    if (!trazado?.cambiado || guardando) return;
    const { feature, puntos } = trazado;
    const redId = red.state.red;
    const largo = largoDe(puntos);
    guardando = true;
    try {
      const res = await api(`api/cables/${feature.id}`, {
        method: 'PUT',
        body: {
          coords: puntos.map((p) => [p.lngLat.lng, p.lngLat.lat]),
          nodos: puntos.map((p) => p.nodo),
          version: feature.properties.version,
        },
      });
      if (otraRed(redId)) return;
      red.aplicar(res);
      if (modo === 'trazado' && trazado?.feature.id === feature.id) {
        setModo('ver');
        acciones.seleccionar('cable', feature.id);
      }
      toast(`Trazado de ${feature.properties.nombre} guardado · ${formatLargo(res.cable?.properties.largo_m ?? largo)}`);
    } catch (err) {
      if (otraRed(redId)) return;
      if (err.status === 409 && err.data?.faltan && trazado?.feature.id === feature.id) {
        soltarFaltantes(err.data.faltan);
        dibujarTrazado();
        pista();
        notify(`${err.message} Ese punto quedó suelto en el mismo lugar: revisalo y guardá de nuevo.`);
        red.recargar().catch(() => {});
      } else if (!resolverConflicto(err, 'cable', feature)) {
        notify(err.message);
      }
    } finally {
      guardando = false;
    }
  }

  // Con mouse, los puntos también se arrastran.
  function terminarArrastre(event) {
    const a = arrastre;
    arrastre = null;
    map.dragPan.enable();
    canvas.style.cursor = 'crosshair';
    if (!a || !trazado) return;
    if (a.movido && event) {
      moverPunto(a.i, event.point, event.lngLat);
    } else if (a.movido) {
      dibujarTrazado();
      pista();
    }
  }

  map.on('mousedown', (event) => {
    if (modo === 'zona' && zona && !tactil() && event.originalEvent.button === 0) {
      // Arrastrar marca la zona (el mapa no se corre mientras tanto).
      event.preventDefault();
      map.dragPan.disable();
      zona.presion = { lngLat: event.lngLat, point: event.point };
      zona.arrastrando = false;
      return;
    }
    if (modo !== 'trazado' || !trazado || tactil() || event.originalEvent.button !== 0) return;
    const m = red.manijaEn(event.point, 10);
    if (!m) return;
    event.preventDefault();
    map.dragPan.disable();
    arrastre = { i: m.i, medio: m.clase === 'medio', desde: event.point, movido: false };
    canvas.style.cursor = 'grabbing';
  });

  map.on('mouseup', (event) => {
    if (arrastre) terminarArrastre(event);
    if (modo === 'zona' && zona?.presion) {
      const { presion } = zona;
      zona.presion = null;
      map.dragPan.enable();
      if (zona.arrastrando) {
        zona.arrastrando = false;
        zona.recienArrastrada = true;
        terminarZona(presion.lngLat, event.lngLat);
      }
    }
  });
  // Soltado fuera del mapa (sobre un panel) o al cambiar de ventana: el punto
  // queda donde estaba al salir del mapa.
  window.addEventListener('mouseup', () => {
    if (arrastre) terminarArrastre(null);
    if (zona?.presion) {
      // Soltado fuera del mapa: se descarta lo arrastrado.
      zona.presion = null;
      zona.arrastrando = false;
      map.dragPan.enable();
      red.dibujarZona(null);
      dibujarZonaEnCurso(null);
    }
  });
  window.addEventListener('blur', () => {
    if (arrastre) terminarArrastre(null);
  });

  // ------------------------------------------------------------- el mapa

  map.on('click', (event) => {
    if (arrastre) return;
    if (modo === 'cortar' && corte && !corte.enviando) {
      const cable = red.state.cables.get(corte.feature.id);
      const lugar = lugarDeCorte(cable, event.point, (c) => map.project(c), (p) => {
        const ll = map.unproject([p.x, p.y]);
        return [ll.lng, ll.lat];
      }, tactil() ? 22 : 14);
      if (!lugar || lugar.distancia > (tactil() ? 36 : 24)) {
        toast(`Tocá sobre ${corte.feature.properties.nombre || 'el cable'}`);
        return;
      }
      if (lugar.punta) {
        toast('Ahí termina el cable: no hay nada que cortar');
        return;
      }
      corte.feature = cable;
      corte.lugar = lugar;
      const donde = lugar.indice !== undefined ? cable.geometry.coordinates[lugar.indice] : lugar.punto;
      red.dibujar([red.punto(donde, { clase: 'marca' })]);
      pista();
      return;
    }
    if (modo === 'zona' && zona) {
      if (zona.recienArrastrada) {
        zona.recienArrastrada = false;
        return;
      }
      if (!zona.inicio) {
        zona.inicio = event.lngLat;
        dibujarZonaEnCurso(null);
        pista();
      } else {
        terminarZona(zona.inicio, event.lngLat);
      }
      return;
    }
    if (modo === 'ver') {
      const hit = red.featureEn(event.point, tactil() ? 16 : 8);
      if (hit) {
        mostrar(hit, event.lngLat);
      } else if (ficha.modo() === 'elemento' || ficha.modo() === 'cable') {
        red.seleccionar(null);
        ficha.cerrar();
      }
      return;
    }
    if (modo === 'punto') {
      // Con el formulario abierto, tocar otro lugar corrige la ubicación.
      if (ficha.modo() === 'form-elemento' && ficha.actual()?.lngLat) {
        red.dibujar([red.punto([event.lngLat.lng, event.lngLat.lat], { clase: 'marca' })]);
        ficha.actual().lngLat = event.lngLat;
        return;
      }
      if (!ficha.abierta()) abrirFormPunto(event.lngLat);
      return;
    }
    if (modo === 'cable') {
      if (ficha.modo() !== 'form-cable') agregarVertice(event.point, event.lngLat);
      return;
    }
    if (modo === 'mover') {
      moverA(event.lngLat);
      return;
    }
    if (modo === 'trazado' && trazado) tocarTrazado(event);
  });

  map.on('dblclick', (event) => {
    if (modo !== 'cable' || ficha.modo() === 'form-cable' || tactil()) return;
    event.preventDefault();
    if (vertices.length >= 2) terminarCable();
  });

  // Con mouse: la línea sigue al cursor y se ve a qué elemento se va a pegar.
  map.on('mousemove', (event) => {
    if (modo === 'zona' && zona) {
      if (zona.presion) {
        if (!zona.arrastrando && zona.presion.point.dist(event.point) < 6) return;
        zona.arrastrando = true;
        red.dibujarZona(cajaDe([zona.presion.lngLat.lng, zona.presion.lngLat.lat], [event.lngLat.lng, event.lngLat.lat]));
      } else if (zona.inicio && !tactil()) {
        dibujarZonaEnCurso(event.lngLat);
      }
      return;
    }
    if (arrastre) {
      if (!arrastre.movido && arrastre.desde.dist(event.point) < 4) return;
      if (!arrastre.movido) {
        arrastre.movido = true;
        if (arrastre.medio) arrastre.i = insertarPunto(arrastre.i);
        trazado.elegido = null;
      }
      const iman = red.imanEn(event.point, 20);
      trazado.puntos[arrastre.i] = { lngLat: iman ? iman.lngLat : event.lngLat, nodo: iman ? iman.id : null };
      dibujarTrazado(iman ? [anillo(iman.lngLat)] : []);
      return;
    }
    if (tactil()) return;
    if (modo === 'cable' && ficha.modo() !== 'form-cable') {
      const iman = red.imanEn(event.point, 20);
      red.dibujar(dibujoCable(vertices.length ? (iman ? iman.lngLat : event.lngLat) : null, iman));
      canvas.style.cursor = iman ? 'pointer' : 'crosshair';
    } else if (modo === 'ver') {
      canvas.style.cursor = red.featureEn(event.point, 8) ? 'pointer' : '';
    } else if (modo === 'trazado' && trazado) {
      canvas.style.cursor = red.manijaEn(event.point, 10) ? 'grab' : 'crosshair';
    }
  });

  map.on('zoomend', () => {
    if (modo !== 'trazado' || !trazado || arrastre) return;
    if (!mira.hidden) previsualizarMira();
    else dibujarTrazado();
  });

  const escribiendo = (el) => el && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName));

  document.addEventListener('keydown', (event) => {
    // Con la carta de empalme o el tablero de la OLT abiertos, las teclas son de ellos.
    if (carta.abierta() || olt.abierta()) return;
    // Se mira dónde se apretó la tecla (el buscador, por ejemplo, se suelta
    // solo con Escape antes de que el aviso llegue acá).
    const foco = event.target instanceof Element ? event.target : document.activeElement;
    // El Escape de un campo fuera de la ficha (el buscador) es de ese campo.
    if (escribiendo(foco) && !$('ficha').contains(foco)) return;
    if (event.key === 'Escape') {
      if (ficha.modo()?.startsWith('form-')) acciones.cancelar();
      else if (modo === 'mover') volverAFicha('elemento', moviendo);
      else if (modo === 'trazado' && trazado) volverAFicha('cable', trazado.feature);
      else if (modo !== 'ver') setModo('ver');
      else if (ficha.abierta()) acciones.cancelar();
      return;
    }
    // Enter o Borrar con el foco en un botón son de ese botón.
    if (escribiendo(foco) || foco?.tagName === 'BUTTON' || ficha.modo()?.startsWith('form-')) return;
    if (modo === 'cable' && event.key === 'Enter' && vertices.length >= 2) {
      event.preventDefault();
      terminarCable();
    } else if (modo === 'cable' && event.key === 'Backspace' && vertices.length) {
      event.preventDefault();
      deshacerVertice();
    } else if (modo === 'trazado' && trazado) {
      if (event.key === 'Enter') {
        event.preventDefault();
        guardarTrazado();
      } else if ((event.key === 'Delete' || event.key === 'Backspace') && trazado.elegido !== null) {
        event.preventDefault();
        quitarPunto();
      }
    }
  });

  // Cuando otros cambian lo que estamos mirando, la ficha se actualiza.
  red.on('seleccion', (sel) => {
    const m = ficha.modo();
    if (!sel) {
      if (m === 'elemento' || m === 'cable') ficha.cerrar();
      return;
    }
    if (m === 'elemento' && sel.clase === 'elemento') ficha.verElemento(sel.feature);
    if (m === 'cable' && sel.clase === 'cable') ficha.verCable(sel.feature);
  });
  red.on('cambios', (n) => toast(`${plural(n, 'cambio', 'cambios')} de otros usuarios`));

  // ----------------------------------------------------------------- redes

  async function abrirRedes() {
    try {
      redes = (await api('api/redes')).redes;
    } catch (err) {
      notify(err.message);
      return;
    }
    if (modo !== 'ver') setModo('ver');
    red.seleccionar(null);
    ficha.redes({ lista: redes, actualId: redActual?.id ?? null, administra });
  }

  // El panel de usuarios: quién entra y qué redes ve. Solo para quien administra.
  async function abrirUsuarios() {
    if (!administra) return;
    let usuarios;
    try {
      [usuarios, redes] = await Promise.all([api('auth/usuarios'), api('api/redes').then((r) => r.redes)]);
    } catch (err) {
      notify(err.message);
      return;
    }
    if (modo !== 'ver') setModo('ver');
    red.seleccionar(null);
    ficha.usuarios({ lista: usuarios.usuarios, redes, yo: usuario });
  }

  function pintarRed(r) {
    redActual = r;
    chipNombre.textContent = r ? r.nombre : 'Red';
    chip.title = r ? `Red: ${r.nombre}. Tocá para cambiar de red.` : 'Elegí una red';
    pintarBarra();
  }

  async function elegirRed(id) {
    const elegida = id === TODAS ? (administra ? RED_TODAS : null) : redes.find((r) => r.id === id);
    if (!elegida) return;
    carta.cerrar({ silencioso: true });
    olt.cerrar({ devolverFoco: false });
    setModo('ver');
    pintarRed(elegida);
    try {
      localStorage.setItem(RED_KEY, String(id));
    } catch {
      // sin almacenamiento: se pregunta la próxima vez
    }
    await red.cargar(id);
    estadoIntegracion();
  }

  let avisoInicio = false;
  async function iniciar() {
    try {
      await red.listo;
      redes = (await api('api/redes')).redes;
    } catch (err) {
      // Sin señal al abrir: se avisa una vez y se reintenta solo.
      if (!avisoInicio) notify(`No se pudieron traer las redes: ${err.message} Se reintenta solo.`);
      avisoInicio = true;
      setTimeout(iniciar, 8000);
      return;
    }
    if (avisoInicio) $('notice').hidden = true;
    let guardada = null;
    try {
      guardada = localStorage.getItem(RED_KEY);
    } catch {
      guardada = null;
    }
    const inicial = guardada === TODAS && administra
      ? RED_TODAS
      : redes.find((r) => r.id === Number(guardada)) ?? (redes.length === 1 ? redes[0] : null);
    if (inicial) {
      try {
        await elegirRed(inicial.id);
      } catch (err) {
        notify(`No se pudo cargar la red: ${err.message}`);
      }
    } else {
      pintarBarra();
      ficha.redes({ lista: redes, actualId: null, administra });
    }
  }

  // Búsqueda por nombre desde el buscador de arriba.
  // Un puerto PON ("0/15/0") encuentra, primero, las NAP que pegan en él (0.20.0).
  function napsDelPon(texto) {
    const pon = normalizarPon(texto);
    if (!pon) return [];
    // Con la señal apagada todavía no se leyó la OLT: al llegar la lectura se vuelve a buscar.
    if (!senal.estados()) {
      senal.pedirTodo().then(() => {
        const input = document.getElementById('search-input');
        if (input && normalizarPon(input.value) === pon && senal.estados()) input.dispatchEvent(new Event('input'));
      }).catch(() => {});
    }
    const pones = senal.pones();
    return [...red.state.elementos.values()].filter((f) => f.properties.tipo === 'nap' && pones.get(f.id)?.pon === pon)
      .sort((a, b) => String(a.properties.nombre).localeCompare(String(b.properties.nombre), 'es', { numeric: true }))
      .map((feature) => ({ clase: 'elemento', feature }));
  }

  function buscarEnRed(texto) {
    const deNaps = napsDelPon(texto);
    const vistos = new Set(deNaps.map((x) => x.feature.id));
    const encontrados = [...deNaps, ...red.buscar(texto).filter((x) => x.clase !== 'elemento' || !vistos.has(x.feature.id))]
      .slice(0, Math.max(8, deNaps.length));
    return encontrados.map(({ clase, feature }) => {
      const p = feature.properties;
      const tipo = clase === 'cable' ? `Cable · ${p.fibras} F` : (ELEMENTOS[p.tipo]?.label ?? p.tipo);
      // De un cliente, también cómo está su ONT (si la OLT está conectada).
      const e = clase === 'elemento' && p.tipo === 'cliente' ? senal.estado(feature.id) : null;
      const onu = !e ? null : e.estado === 'offline' ? 'caído'
        : typeof e.rx === 'number' ? `${String(e.rx).replace('-', '−').replace('.', ',')} dBm` : null;
      const pon = clase === 'elemento' && p.tipo === 'nap' ? senal.pon(feature.id)?.pon : null;
      const extra = clase === 'elemento'
        ? [pon ? `PON ${pon}` : null, p.datos?.abonado, p.datos?.direccion, p.datos?.nap_puerto, onu].filter(Boolean).join(' · ') : '';
      return {
        cliente: clase === 'elemento' && p.tipo === 'cliente',
        titulo: p.nombre || tipo,
        detalle: extra ? `${tipo} · ${extra}` : tipo,
        ir: () => {
          const coords = clase === 'cable' ? feature.geometry.coordinates : [feature.geometry.coordinates];
          const lngs = coords.map((c) => c[0]);
          const lats = coords.map((c) => c[1]);
          const actual = (clase === 'elemento' ? red.state.elementos : red.state.cables).get(feature.id) ?? feature;
          setModo('ver');
          if (clase === 'cable') {
            map.fitBounds([[Math.min(...lngs), Math.min(...lats)], [Math.max(...lngs), Math.max(...lats)]],
              { padding: { top: ARRIBA, bottom: 80, left: 80, right: 80 }, maxZoom: 18, duration: 0 });
          } else {
            map.jumpTo({ center: coords[0], zoom: Math.max(map.getZoom(), 18) });
          }
          mostrar({ clase, feature: actual });
        },
      };
    });
  }

  ponerEdicion(editando, { recordar: false });
  pintarBarra();
  pista();
  iniciar();

  return {
    red, ficha, carta, senal, olt, filtros, pasar, setModo, modo: () => modo, redActual: () => redActual, buscarEnRed, abrirUsuarios, verTodaLaRed,
    // Del buscador de arriba: dejar en el mapa solo los clientes que coinciden con lo escrito.
    filtrarClientes: (texto) => mapaClientes.abrir({ modo: '', texto, sinFoco: true }),
    editando: () => editando, ponerEdicion, mostrarZona, contarLoQueSeVe,
  };
}
