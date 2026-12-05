// Lo que hay dentro de una zona del mapa (un rectángulo marcado con el mouse o con dos
// toques, o lo que se ve en la pantalla): cuántos elementos de cada tipo, cuántos metros
// de cable (y de fibra) quedan adentro, las bocas de las NAP, los splitters y las
// uniones de las cartas, y las cajas que no están donde dice Wispro. Sin pantalla: lo
// usa el menú de filtros y se prueba con Node.

import { CABLES, ELEMENTOS } from './modelo.js';
import { indice } from './fibras.js';

const RADIO = 6371008.8;

export function metros(a, b) {
  const rad = Math.PI / 180;
  const dLat = (b[1] - a[1]) * rad;
  const dLon = (b[0] - a[0]) * rad;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a[1] * rad) * Math.cos(b[1] * rad) * Math.sin(dLon / 2) ** 2;
  return 2 * RADIO * Math.asin(Math.min(1, Math.sqrt(h)));
}

// Una caja [oeste, sur, este, norte] con sus lados en orden, desde dos esquinas cualesquiera.
export function cajaDe(a, b) {
  return [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[0], b[0]), Math.max(a[1], b[1])];
}

export const dentro = ([lon, lat], [w, s, e, n]) => lon >= w && lon <= e && lat >= s && lat <= n;

// Superficie aproximada de la caja, en m² (para decir de qué tamaño es la zona).
export function superficie([w, s, e, n]) {
  const ancho = metros([w, (s + n) / 2], [e, (s + n) / 2]);
  const alto = metros([w, s], [w, n]);
  return ancho * alto;
}

// La parte de un segmento que queda dentro de la caja, como fracción de su largo
// (recorte de Liang-Barsky en longitud y latitud: en una zona de unas cuadras es lo mismo).
function fraccionDentro(a, b, [w, s, e, n]) {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  let t0 = 0;
  let t1 = 1;
  for (const [p, q] of [[-dx, a[0] - w], [dx, e - a[0]], [-dy, a[1] - s], [dy, n - a[1]]]) {
    if (p === 0) {
      if (q < 0) return 0;
    } else {
      const r = q / p;
      if (p < 0) t0 = Math.max(t0, r);
      else t1 = Math.min(t1, r);
    }
  }
  return t1 > t0 ? t1 - t0 : 0;
}

// Los metros de una línea que quedan dentro de la caja.
export function largoEnCaja(coords, caja) {
  let total = 0;
  for (let i = 1; i < coords.length; i += 1) {
    const f = fraccionDentro(coords[i - 1], coords[i], caja);
    if (f > 0) total += f * metros(coords[i - 1], coords[i]);
  }
  return total;
}

// Lo que hay en la zona. `cajas(id)`: el resumen de una NAP (bocas y clientes, el de la
// señal) o null; `wispro(id)`: la entrada de Wispro de esa caja ({ nap: { nombre, ubicacion } })
// o null. Cuenta todo, esté o no oculto en el mapa.
//   { caja, superficie, elementos {tipo: n}, cables {tipo: {cables, metros}}, metros, fibraMetros,
//     reservaMetros, bocas {capacidad, ocupadas, libres, llenas, sinDato, cajas}, clientesNap
//     {clientes, enLinea, sinSenal}, splitters {descripcion: n}, olts, uniones {fusiones, conectores},
//     cajasLista [{ id, nombre, tipo, coords, resumen, wispro, lejos }], sinUbicacionWispro, lejosDeWispro }
export function resumenZona(state, caja, { cajas = () => null, wispro = () => null, mismoLugarM = 8 } = {}) {
  const elementos = Object.fromEntries(Object.keys(ELEMENTOS).map((t) => [t, 0]));
  const adentro = new Set();
  const cajasLista = [];
  let reservaMetros = 0;
  for (const e of state.elementos.values()) {
    const coords = e.geometry.coordinates;
    if (!dentro(coords, caja)) continue;
    const tipo = e.properties.tipo;
    adentro.add(e.id);
    elementos[tipo] = (elementos[tipo] ?? 0) + 1;
    if (tipo === 'reserva') {
      const m = Number(e.properties.datos?.metros);
      if (Number.isFinite(m) && m > 0) reservaMetros += m;
    }
    if (tipo === 'nap' || tipo === 'caja') {
      const w = wispro(e.id);
      const ubic = w?.nap?.ubicacion ?? null;
      cajasLista.push({
        id: e.id,
        nombre: e.properties.nombre || ELEMENTOS[tipo].nombre,
        tipo,
        coords,
        resumen: tipo === 'nap' ? cajas(e.id) : null,
        wispro: w?.nap ?? null,
        lejos: ubic ? metros(coords, ubic) : null,
      });
    }
  }
  cajasLista.sort((a, b) => String(a.nombre).localeCompare(String(b.nombre), 'es', { numeric: true }));

  const cables = Object.fromEntries(Object.keys(CABLES).map((t) => [t, { cables: 0, metros: 0 }]));
  let total = 0;
  let fibraMetros = 0;
  for (const c of state.cables.values()) {
    const m = largoEnCaja(c.geometry.coordinates, caja);
    if (m <= 0) continue;
    const tipo = c.properties.tipo;
    if (!cables[tipo]) cables[tipo] = { cables: 0, metros: 0 };
    cables[tipo].cables += 1;
    cables[tipo].metros += m;
    total += m;
    const f = Number(c.properties.fibras);
    if (Number.isFinite(f) && f > 0) fibraMetros += m * f;
  }

  // Las bocas de las NAP que dicen cuántas tienen (las ocupadas de más en una NAP sobrecargada
  // se cuentan aparte); las que no lo dicen, aparte.
  const bocas = { capacidad: 0, ocupadas: 0, libres: 0, llenas: 0, deMas: 0, sinDato: 0, cajas: 0 };
  const clientesNap = { clientes: 0, enLinea: 0, sinSenal: 0, conLectura: 0 };
  for (const x of cajasLista) {
    if (x.tipo !== 'nap') continue;
    bocas.cajas += 1;
    const r = x.resumen;
    if (!r || r.capacidad === null) {
      bocas.sinDato += 1;
    } else {
      bocas.capacidad += r.capacidad;
      bocas.ocupadas += Math.min(r.ocupados, r.capacidad);
      bocas.deMas += Math.max(0, r.ocupados - r.capacidad);
      bocas.libres += r.libres;
      if (r.libres === 0) bocas.llenas += 1;
    }
    if (r) {
      clientesNap.clientes += r.clientes;
      clientesNap.enLinea += r.enLinea;
      clientesNap.sinSenal += r.sinSenal;
      clientesNap.conLectura += r.conLectura;
    }
  }

  const splitters = {};
  let olts = 0;
  for (const eq of state.equipos.values()) {
    if (!adentro.has(eq.elemento)) continue;
    if (eq.tipo === 'olt') {
      olts += 1;
      continue;
    }
    const clave = eq.datos?.modo === 'fbt' ? `FBT ${eq.datos?.relacion ?? ''}`.trim() : `${eq.entradas}x${eq.salidas}`;
    splitters[clave] = (splitters[clave] ?? 0) + 1;
  }
  const uniones = { fusiones: 0, conectores: 0 };
  const { fusionesEn } = indice(state);
  for (const id of adentro) {
    for (const f of fusionesEn.get(id) ?? []) {
      if (f.tipo === 'conector') uniones.conectores += 1;
      else uniones.fusiones += 1;
    }
  }

  const conWispro = cajasLista.filter((x) => x.wispro);
  return {
    caja,
    superficie: superficie(caja),
    elementos,
    cables,
    metros: total,
    fibraMetros,
    reservaMetros,
    bocas,
    clientesNap,
    splitters,
    olts,
    uniones,
    cajasLista,
    conWispro: conWispro.length,
    sinUbicacionWispro: conWispro.filter((x) => !x.wispro.ubicacion),
    lejosDeWispro: conWispro.filter((x) => x.lejos !== null && x.lejos >= mismoLugarM),
  };
}

// Las coordenadas de las cajas como una tabla para pegar en una planilla o cargar en
// Wispro: nombre, NAP de Wispro, latitud y longitud, separados por tabulaciones.
export function tablaCoordenadas(lista) {
  const filas = [['Caja', 'NAP en Wispro', 'Latitud', 'Longitud'].join('\t')];
  for (const x of lista) {
    filas.push([x.nombre, x.wispro?.nombre ?? '', x.coords[1].toFixed(6), x.coords[0].toFixed(6)].join('\t'));
  }
  return filas.join('\n');
}
