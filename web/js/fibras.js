// Fibras, colores y uniones: la lógica de las cartas de empalme, sin nada de
// pantalla. Cómo se numeran y colorean las fibras de un cable, qué lados de
// cada cable hay en un elemento, qué está unido con qué y por dónde va un pelo.

import { ELEMENTOS } from './modelo.js';

// Elementos donde se arma una carta de empalme (en el mismo orden que la API).
export const CON_CARTA = new Set(['nodo', 'caja', 'nap', 'botella']);

const color = (nombre, hex) => ({ nombre, hex });
const AZUL = color('azul', '#1f63d6');
const NARANJA = color('naranja', '#f07f1a');
const VERDE = color('verde', '#2b9a43');
const MARRON = color('marrón', '#86562c');
const GRIS = color('gris', '#8a949b');
const BLANCO = color('blanco', '#ffffff');
const ROJO = color('rojo', '#d8282b');
const NEGRO = color('negro', '#1c1c1c');
const AMARILLO = color('amarillo', '#f3d02a');
const VIOLETA = color('violeta', '#8a4bd0');
const ROSA = color('rosa', '#f49ac1');
const AGUA = color('agua', '#3cc9cf');

// Del 13 en adelante se repiten los colores con una marca (anillos o raya):
// negra, salvo sobre el negro, que la lleva amarilla.
const conMarcas = (lista, i) => {
  const base = lista[(i - 1) % lista.length];
  return { ...base, marcas: Math.floor((i - 1) / lista.length), marca: base === NEGRO ? AMARILLO.hex : NEGRO.hex };
};

const TIA = [AZUL, NARANJA, VERDE, MARRON, GRIS, BLANCO, ROJO, NEGRO, AMARILLO, VIOLETA, ROSA, AGUA];
const ABNT = [VERDE, AMARILLO, BLANCO, AZUL, ROJO, VIOLETA, MARRON, ROSA, NEGRO, GRIS, NARANJA, AGUA];

export const CODIGOS = {
  tia598: {
    label: 'TIA-598',
    detalle: 'azul, naranja, verde, marrón…',
    fibra: (pos) => conMarcas(TIA, pos),
    tubo: (t) => conMarcas(TIA, t),
  },
  abnt: {
    label: 'ABNT',
    detalle: 'verde, amarillo, blanco, azul…',
    fibra: (pos) => conMarcas(ABNT, pos),
    // Cables brasileños: tubo piloto verde, direccional amarillo, el resto blancos.
    tubo: (t) => ({ ...(t === 1 ? VERDE : t === 2 ? AMARILLO : BLANCO), marcas: 0 }),
  },
};

export const POR_TUBO = [1, 2, 4, 6, 8, 12, 16, 24];

const codigoDe = (props) => CODIGOS[props.colores] ?? CODIGOS.tia598;

// Fibras por tubo y cantidad de tubos. Automático: hasta 12 fibras en un tubo;
// más, en tubos de 12.
export function estructura(props) {
  const fibras = Math.max(1, Number(props.fibras) || 1);
  const pedido = Number(props.por_tubo) || 0;
  const porTubo = pedido > 0 ? Math.min(pedido, fibras) : (fibras <= 12 ? fibras : 12);
  return { fibras, porTubo, tubos: Math.ceil(fibras / porTubo), codigo: codigoDe(props) };
}

export function infoFibra(props, n) {
  const { porTubo, tubos, codigo } = estructura(props);
  const tubo = Math.ceil(n / porTubo);
  const pos = n - (tubo - 1) * porTubo;
  return { n, tubo, pos, tubos, color: codigo.fibra(pos), colorTubo: codigo.tubo(tubo) };
}

export const nombreColor = (c) => (c.marcas ? `${c.nombre} ${c.marcas === 1 ? 'con marca' : `con ${c.marcas} marcas`}` : c.nombre);

// "F15 (T2 naranja · verde)" o, con un solo tubo, "F3 (verde)".
export function etiquetaFibra(props, n) {
  const i = infoFibra(props, n);
  return i.tubos > 1
    ? `F${n} (T${i.tubo} ${nombreColor(i.colorTubo)} · ${nombreColor(i.color)})`
    : `F${n} (${nombreColor(i.color)})`;
}

// ------------------------------------------------------------- extremos

export const extremoCable = (cableId, lado, n) => `c${cableId}:${lado}:${n}`;
export const extremoEquipo = (equipoId, lado, n) => `q${equipoId}:${lado}:${n}`;

export function parseExtremo(ext) {
  const m = /^([cq])(\d+):([abes]):(\d+)$/.exec(ext ?? '');
  return m ? { tipo: m[1], id: Number(m[2]), lado: m[3], n: Number(m[4]) } : null;
}

// Igual que la API: 'a' (hacia el comienzo del cable) si no empieza acá, 'b'
// (hacia el final) si no termina acá; si pasa más de una vez, cuentan la
// primera entrada y la última salida.
export function ladosEn(nodos, elementoId) {
  const pos = [];
  (nodos ?? []).forEach((n, i) => { if (n === elementoId) pos.push(i); });
  const out = new Set();
  if (!pos.length) return out;
  if (pos[0] > 0) out.add('a');
  if (pos[pos.length - 1] < nodos.length - 1) out.add('b');
  return out;
}

const otroLado = (lado) => (lado === 'a' ? 'b' : 'a');

function distancia(a, b) {
  const rad = Math.PI / 180;
  const dLat = (b[1] - a[1]) * rad;
  const dLon = (b[0] - a[0]) * rad;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a[1] * rad) * Math.cos(b[1] * rad) * Math.sin(dLon / 2) ** 2;
  return 2 * 6371008.8 * Math.asin(Math.min(1, Math.sqrt(h)));
}

// ------------------------------------------------------------- índices

// Lo que se calcula una vez por cada estado de la red (se rehace cuando cambia).
const cache = new WeakMap();

export function indice(state) {
  const previo = cache.get(state);
  if (previo && previo.rev === state.rev) return previo;
  const usado = new Map(); // `${elemento}|${extremo}` -> unión
  const fusionesEn = new Map(); // elemento -> [uniones]
  const equiposEn = new Map(); // elemento -> [equipos]
  const porCable = new Map(); // cable -> fibra -> [{ elemento, lado, fusion }]
  const cablesEn = new Map(); // elemento -> [cables]
  const posiciones = new Map(); // cable -> elemento -> [índices de sus puntos sobre ese elemento]
  for (const f of state.fusiones.values()) {
    usado.set(`${f.elemento}|${f.a}`, f);
    usado.set(`${f.elemento}|${f.b}`, f);
    if (!fusionesEn.has(f.elemento)) fusionesEn.set(f.elemento, []);
    fusionesEn.get(f.elemento).push(f);
    for (const ext of [f.a, f.b]) {
      const p = parseExtremo(ext);
      if (p?.tipo !== 'c') continue;
      if (!porCable.has(p.id)) porCable.set(p.id, new Map());
      const fibras = porCable.get(p.id);
      if (!fibras.has(p.n)) fibras.set(p.n, []);
      fibras.get(p.n).push({ elemento: f.elemento, lado: p.lado, fusion: f });
    }
  }
  for (const e of state.equipos.values()) {
    if (!equiposEn.has(e.elemento)) equiposEn.set(e.elemento, []);
    equiposEn.get(e.elemento).push(e);
  }
  for (const lista of equiposEn.values()) lista.sort((x, y) => x.id - y.id);
  for (const c of state.cables.values()) {
    const pos = new Map();
    (c.properties.nodos ?? []).forEach((id, i) => {
      if (id === null) return;
      if (!pos.has(id)) pos.set(id, []);
      pos.get(id).push(i);
    });
    posiciones.set(c.id, pos);
    for (const id of pos.keys()) {
      if (!cablesEn.has(id)) cablesEn.set(id, []);
      cablesEn.get(id).push(c);
    }
  }
  const out = { rev: state.rev, usado, fusionesEn, equiposEn, porCable, cablesEn, posiciones, distancias: null };
  cache.set(state, out);
  return out;
}

// --------------------------------------------------------- puntas y lados

const RANGO_CABLE = { troncal: 0, distribucion: 1, bajada: 2 };

// Hacia dónde va un lado de un cable desde un elemento: el próximo elemento con
// carta (o cliente) por ese lado, o el final del cable.
export function hacia(state, cable, elementoId, lado) {
  const nodos = cable.properties.nodos ?? [];
  const coords = cable.geometry.coordinates;
  const pos = [];
  nodos.forEach((n, i) => { if (n === elementoId) pos.push(i); });
  if (!pos.length) return null;
  const paso = lado === 'b' ? 1 : -1;
  let j = lado === 'b' ? pos[pos.length - 1] : pos[0];
  let metros = 0;
  let primero = null;
  for (let k = j + paso; k >= 0 && k < nodos.length; k += paso) {
    metros += distancia(coords[j], coords[k]);
    j = k;
    const el = nodos[j] === null ? null : state.elementos.get(nodos[j]);
    if (!el) continue;
    const info = { elemento: el, metros, indice: j };
    if (!primero) primero = info;
    if (CON_CARTA.has(el.properties.tipo) || el.properties.tipo === 'cliente') return { ...info, primero };
  }
  const fin = nodos[j] === null ? null : state.elementos.get(nodos[j]);
  return { elemento: fin ?? null, metros, indice: j, suelto: !fin, primero };
}

// Los lados de cable que hay en un elemento (cada uno es una "punta" en la carta).
export function puntas(state, elementoId) {
  const idx = indice(state);
  const out = [];
  const rotos = []; // empiezan y terminan acá: la carta no sabe qué lado es cuál
  const repetidos = []; // pasan más de una vez: cuentan la primera entrada y la última salida
  for (const cable of idx.cablesEn.get(elementoId) ?? []) {
    const lados = ladosEn(cable.properties.nodos, elementoId);
    if (!lados.size) {
      rotos.push(cable);
      continue;
    }
    if ((idx.posiciones.get(cable.id)?.get(elementoId)?.length ?? 0) > 1) repetidos.push(cable);
    for (const lado of ['a', 'b']) {
      if (!lados.has(lado)) continue;
      out.push({
        key: `c${cable.id}:${lado}`,
        cable,
        lado,
        pasante: lados.size === 2,
        hacia: hacia(state, cable, elementoId, lado),
      });
    }
  }
  out.sort((x, y) => (RANGO_CABLE[x.cable.properties.tipo] ?? 9) - (RANGO_CABLE[y.cable.properties.tipo] ?? 9)
    || String(x.cable.properties.nombre).localeCompare(String(y.cable.properties.nombre), 'es', { numeric: true })
    || x.cable.id - y.cable.id || x.lado.localeCompare(y.lado));
  return { puntas: out, rotos, repetidos };
}

// Distancia por los cables desde cada elemento hasta el nodo más cercano.
function distanciasANodos(state) {
  const idx = indice(state);
  if (idx.distancias) return idx.distancias;
  const vecinos = new Map();
  const unir = (a, b, m) => {
    if (!vecinos.has(a)) vecinos.set(a, []);
    vecinos.get(a).push([b, m]);
  };
  for (const c of state.cables.values()) {
    const nodos = c.properties.nodos ?? [];
    const coords = c.geometry.coordinates;
    let anterior = null;
    let metros = 0;
    for (let i = 0; i < nodos.length; i += 1) {
      if (i > 0) metros += distancia(coords[i - 1], coords[i]);
      if (nodos[i] === null) continue;
      if (anterior !== null && anterior !== nodos[i]) {
        unir(anterior, nodos[i], metros);
        unir(nodos[i], anterior, metros);
      }
      anterior = nodos[i];
      metros = 0;
    }
  }
  const dist = new Map();
  const cola = []; // montículo binario de [distancia, id]
  const subir = (i) => {
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (cola[p][0] <= cola[i][0]) break;
      [cola[p], cola[i]] = [cola[i], cola[p]];
      i = p;
    }
  };
  const bajar = (i) => {
    for (;;) {
      const l = 2 * i + 1;
      const r = l + 1;
      let m = i;
      if (l < cola.length && cola[l][0] < cola[m][0]) m = l;
      if (r < cola.length && cola[r][0] < cola[m][0]) m = r;
      if (m === i) break;
      [cola[m], cola[i]] = [cola[i], cola[m]];
      i = m;
    }
  };
  for (const e of state.elementos.values()) {
    if (e.properties.tipo === 'nodo') {
      dist.set(e.id, 0);
      cola.push([0, e.id]);
    }
  }
  cola.sort((x, y) => x[0] - y[0]);
  while (cola.length) {
    const [d, id] = cola[0];
    const ultimo = cola.pop();
    if (cola.length) {
      cola[0] = ultimo;
      bajar(0);
    }
    if (d > (dist.get(id) ?? Infinity)) continue;
    for (const [v, m] of vecinos.get(id) ?? []) {
      const nd = d + m;
      if (nd < (dist.get(v) ?? Infinity)) {
        dist.set(v, nd);
        cola.push([nd, v]);
        subir(cola.length - 1);
      }
    }
  }
  idx.distancias = dist;
  return dist;
}

// De qué lado de la carta va cada punta: a la izquierda lo que viene del nodo,
// a la derecha lo que sale. Lo que el usuario acomodó a mano manda.
export function ladosDeCarta(state, elemento, lista) {
  const guardado = elemento.properties.carta?.lados ?? {};
  const out = new Map();
  if (elemento.properties.tipo === 'nodo') {
    for (const p of lista) out.set(p.key, 'd');
  } else {
    const dist = distanciasANodos(state);
    const puntaje = (p) => {
      const sig = p.hacia?.primero;
      if (!sig) return Infinity;
      return (dist.get(sig.elemento.id) ?? Infinity) + sig.metros;
    };
    const conPuntaje = lista.map((p) => ({ p, s: puntaje(p) })).filter((x) => Number.isFinite(x.s));
    if (conPuntaje.length) {
      conPuntaje.sort((x, y) => x.s - y.s || (RANGO_CABLE[x.p.cable.properties.tipo] ?? 9) - (RANGO_CABLE[y.p.cable.properties.tipo] ?? 9)
        || y.p.cable.properties.fibras - x.p.cable.properties.fibras);
      const entrada = conPuntaje[0].p;
      for (const p of lista) out.set(p.key, 'd');
      out.set(entrada.key, 'i');
      // De los cables que pasan, el lado que viene del nodo va a la izquierda.
      const pasantes = new Map();
      for (const p of lista) if (p.pasante) pasantes.set(p.cable.id, [...(pasantes.get(p.cable.id) ?? []), p]);
      for (const [, par] of pasantes) {
        if (par.length !== 2) continue;
        const [x, y] = par;
        const izquierda = par.includes(entrada) ? entrada : (puntaje(x) <= puntaje(y) ? x : y);
        out.set(izquierda.key, 'i');
        out.set((izquierda === x ? y : x).key, 'd');
      }
    } else {
      for (const p of lista) out.set(p.key, p.lado === 'a' ? 'i' : 'd');
    }
  }
  for (const p of lista) if (guardado[p.key] === 'i' || guardado[p.key] === 'd') out.set(p.key, guardado[p.key]);
  return out;
}

// --------------------------------------------------------------- equipos

// Los puertos PON se numeran desde 1 o, en las OLT Huawei, desde 0 (placas de 0 a 15).
// Por dentro siempre van de 1 a N (`qID:s:N`): esto es solo cómo se muestran.
export const primerPuerto = (eq) => (eq?.tipo === 'olt' && eq.datos?.desde === 0 ? 0 : 1);
export const numeroPuerto = (eq, n) => n - 1 + primerPuerto(eq);

// Una placa de OLT de la carta de un nodo puede estar vinculada con una placa real
// de una OLT que traza lee (datos.olt, su nombre, y datos.placa, "0/13": chasis y
// slot). Su puerto N es entonces el PON 0/13/N, y de él se sabe lo que se lee.
export const vinculada = (eq) => eq?.tipo === 'olt' && typeof eq.datos?.placa === 'string' && eq.datos.placa !== ''
  && typeof eq.datos?.olt === 'string' && eq.datos.olt !== '';
export const interfazPuerto = (eq, n) => (vinculada(eq) ? `${eq.datos.placa}/${numeroPuerto(eq, n)}` : null);

export function describirEquipo(eq) {
  if (eq.tipo === 'olt') {
    const desde = primerPuerto(eq);
    if (vinculada(eq)) return `${eq.salidas} PON (${eq.datos.placa}/${desde} a ${eq.datos.placa}/${desde + eq.salidas - 1})`;
    return `${eq.salidas} PON (${desde} a ${desde + eq.salidas - 1})`;
  }
  const datos = eq.datos ?? {};
  if (datos.modo === 'fbt') return `Desbalanceado ${datos.relacion ?? ''}`.trim();
  return `PLC ${eq.entradas}x${eq.salidas}`;
}

// olt: cómo se llama hoy la OLT de una placa vinculada (si se sabe; si no, como se
// llamaba cuando se la vinculó).
export function etiquetaPuerto(eq, lado, n, olt = null) {
  const nombre = eq.nombre || (eq.tipo === 'olt' ? 'OLT' : 'Splitter');
  // El puerto de una placa vinculada se llama como en la OLT: "OLT - CARCA PON 0/13/2".
  if (vinculada(eq)) return `${olt || eq.datos.olt} PON ${interfazPuerto(eq, n)}`;
  if (eq.tipo === 'olt') return `${nombre} PON ${numeroPuerto(eq, n)}`;
  if (lado === 'e') return eq.entradas > 1 ? `${nombre} entrada ${n}` : `${nombre} entrada`;
  if (eq.datos?.modo === 'fbt') {
    const [x, y] = String(eq.datos.relacion ?? '').split('/');
    const pct = n === 1 ? x : y;
    return pct ? `${nombre} salida ${pct} %` : `${nombre} salida ${n}`;
  }
  return `${nombre} salida ${n}`;
}

// Etiqueta de cualquier extremo, para avisos, listas y el recorrido.
export function etiquetaExtremo(state, ext) {
  const p = parseExtremo(ext);
  if (!p) return ext;
  if (p.tipo === 'q') {
    const eq = state.equipos.get(p.id);
    return eq ? etiquetaPuerto(eq, p.lado, p.n, nombreOlt(state, eq)) : 'equipo borrado';
  }
  const cable = state.cables.get(p.id);
  if (!cable) return 'cable borrado';
  return `${cable.properties.nombre || 'Cable'} ${etiquetaFibra(cable.properties, p.n)}`;
}

// ------------------------------------------------- lo que se lee de las OLT

// Las placas PON de las OLT que traza lee y, de cada puerto, lo que se sabe (la
// señal lo trae una vez por minuto: `olts` de /api/integracion/estados):
//   [{ red, id, nombre, modelo, leido, error, placas: [{ placa: '0/13', slot, nombre, desde,
//      puertos: [{ n, interfaz, estado, tx, entra, sale, onts, en_linea, fibra, energia, cortadas, otras,
//                  criticas, rx_prom, rx_min, ultima_caida, nivel }] }] }]
// Van aparte del estado de la red (que es lo cargado a mano): cambian solas, cada minuto.
const lecturas = new WeakMap(); // estado de la red -> { version, olts }

export function ponerLecturas(state, olts) {
  lecturas.set(state, { version: (lecturas.get(state)?.version ?? 0) + 1, olts: Array.isArray(olts) ? olts : [] });
}

export const versionLecturas = (state) => lecturas.get(state)?.version ?? 0;
export const oltsLeidas = (state) => lecturas.get(state)?.olts ?? [];

const igualNombre = (a, b) => String(a ?? '').trim().toLowerCase() === String(b ?? '').trim().toLowerCase();

// La OLT y la placa leídas con que está vinculada una placa de la carta: { olt, placa }
// (placa: null si esa OLT hoy no la informa). null si no está vinculada o si esa OLT
// no está entre las que se leen. A la OLT se la busca por su número en traza y, si
// no, por su nombre (así el vínculo sigue si la renombran o si la vuelven a cargar).
export function placaReal(state, eq) {
  if (!vinculada(eq)) return null;
  const olts = oltsLeidas(state).filter((o) => o.red === eq.red);
  const olt = olts.find((o) => eq.datos.olt_id && o.id === eq.datos.olt_id) ?? olts.find((o) => igualNombre(o.nombre, eq.datos.olt));
  if (!olt) return null;
  return { olt, placa: olt.placas.find((x) => x.placa === eq.datos.placa) ?? null };
}

// Cómo se llama hoy la OLT de una placa vinculada (null si no está entre las leídas).
export function nombreOlt(state, eq) {
  return placaReal(state, eq)?.olt.nombre ?? null;
}

// Lo que se lee del puerto real de un puerto de la carta (null si no hay).
export function lecturaPuerto(state, eq, n) {
  const placa = placaReal(state, eq)?.placa;
  if (!placa) return null;
  const numero = numeroPuerto(eq, n);
  return placa.puertos.find((x) => x.n === numero) ?? null;
}

// Con cuánto sale la luz de un puerto de OLT: lo que emite de verdad su módulo, si la
// placa está vinculada y la OLT lo informa; si no, la potencia cargada a mano en la
// placa. { dbm, leida } o null.
export function potenciaPuerto(state, eq, n) {
  const tx = lecturaPuerto(state, eq, n)?.tx;
  if (Number.isFinite(tx)) return { dbm: tx, leida: true };
  return Number.isFinite(eq?.datos?.potencia) ? { dbm: eq.datos.potencia, leida: false } : null;
}

// La placa real entera, en números: puertos con ONT, ONT, en línea y entre cuánto y
// cuánto emiten sus puertos. null si no hay lectura de esa placa.
export function resumenPlaca(placa) {
  if (!placa) return null;
  const out = { puertos: placa.puertos.length, conOnt: 0, onts: 0, enLinea: 0, caidos: 0, txMin: null, txMax: null };
  for (const x of placa.puertos) {
    if (x.onts) {
      out.conOnt += 1;
      out.onts += x.onts;
      out.enLinea += x.en_linea ?? 0;
      if (x.nivel === 'caido') out.caidos += 1;
    }
    if (Number.isFinite(x.tx)) {
      out.txMin = out.txMin === null ? x.tx : Math.min(out.txMin, x.tx);
      out.txMax = out.txMax === null ? x.tx : Math.max(out.txMax, x.tx);
    }
  }
  return out;
}

// Las placas de OLT de las cartas vinculadas con cada placa real: `${red}|${olt.id}|${placa}` -> equipo.
export function placasEnMapa(state) {
  const out = new Map();
  for (const eq of state.equipos.values()) {
    if (!vinculada(eq) || !state.elementos.has(eq.elemento)) continue;
    const real = placaReal(state, eq);
    if (real) out.set(`${eq.red}|${real.olt.id}|${eq.datos.placa}`, eq);
  }
  return out;
}

// ------------------------------------------------------- secuencias

// La fibra o el puerto que sigue (dentro del mismo tubo), o null al final.
export function siguienteExtremo(state, ext) {
  const p = parseExtremo(ext);
  if (!p) return null;
  if (p.tipo === 'q') {
    const eq = state.equipos.get(p.id);
    if (!eq) return null;
    const limite = p.lado === 'e' ? eq.entradas : eq.salidas;
    return p.n < limite ? extremoEquipo(p.id, p.lado, p.n + 1) : null;
  }
  const cable = state.cables.get(p.id);
  if (!cable) return null;
  const { fibras, porTubo } = estructura(cable.properties);
  if (p.n >= fibras || p.n % porTubo === 0) return null;
  return extremoCable(p.id, p.lado, p.n + 1);
}

// Primera fibra del tubo siguiente, si el extremo es la última de su tubo.
export function siguienteTubo(state, ext) {
  const p = parseExtremo(ext);
  if (p?.tipo !== 'c') return null;
  const cable = state.cables.get(p.id);
  if (!cable) return null;
  const { fibras, porTubo } = estructura(cable.properties);
  if (p.n % porTubo !== 0 || p.n >= fibras) return null;
  return extremoCable(p.id, p.lado, p.n + 1);
}

// --------------------------------------------------------------- recorrido

const LIMITE_PASOS = 600;

// Sigue la fibra n de un cable desde un elemento, por el lado indicado, hasta
// la próxima unión o hasta donde termine.
function porCable(state, idx, cable, elementoId, lado, n) {
  const nodos = cable.properties.nodos ?? [];
  const coords = cable.geometry.coordinates;
  const posiciones = idx.posiciones.get(cable.id) ?? new Map();
  const pos = posiciones.get(elementoId) ?? [];
  // ini y fin: los índices de los puntos del cable donde empieza y termina el tramo
  // (de ini a fin es el sentido en que se recorrió). pasaPorM: a cuántos metros de
  // su comienzo pasa por cada elemento de pasaPor.
  const tramo = {
    tipo: 'tramo', cable: cable.id, fibra: n, desde: elementoId, hasta: null, metros: 0, coords: [], pasaPor: [], pasaPorM: [],
    ini: null, fin: null,
  };
  // El cable ya no pasa por acá (una unión vieja que quedó colgada): no hay por dónde seguir.
  if (!pos.length) return { tramo, fin: { motivo: 'sin-union', elemento: elementoId } };
  const paso = lado === 'b' ? 1 : -1;
  let j = lado === 'b' ? pos[pos.length - 1] : pos[0];
  tramo.ini = j;
  tramo.coords.push(coords[j]);
  const llegada = otroLado(lado);
  const listo = (r) => {
    tramo.fin = j;
    return { tramo, ...r };
  };
  for (;;) {
    const k = j + paso;
    if (k < 0 || k >= nodos.length) return listo({ fin: { motivo: 'suelto' } });
    tramo.metros += distancia(coords[j], coords[k]);
    tramo.coords.push(coords[k]);
    j = k;
    const id = nodos[j];
    if (id === null || !state.elementos.has(id)) continue;
    const apariciones = posiciones.get(id) ?? [j];
    if (j !== (lado === 'b' ? apariciones[0] : apariciones[apariciones.length - 1])) continue;
    const ext = extremoCable(cable.id, llegada, n);
    const f = idx.usado.get(`${id}|${ext}`);
    if (f) {
      tramo.hasta = id;
      return listo({ siguiente: { elemento: id, ext, fusion: f } });
    }
    const lados = new Set();
    if (apariciones[0] > 0) lados.add('a');
    if (apariciones[apariciones.length - 1] < nodos.length - 1) lados.add('b');
    if (!lados.has(lado)) {
      tramo.hasta = id;
      const tipo = state.elementos.get(id).properties.tipo;
      return listo({ fin: { motivo: tipo === 'cliente' ? 'cliente' : 'sin-union', elemento: id } });
    }
    if (idx.usado.get(`${id}|${extremoCable(cable.id, lado, n)}`)) {
      tramo.hasta = id;
      return listo({ fin: { motivo: 'cortada', elemento: id } });
    }
    // En paso: la fibra sigue de largo por este elemento (los postes no se nombran).
    if (CON_CARTA.has(state.elementos.get(id).properties.tipo)) {
      tramo.pasaPor.push(id);
      tramo.pasaPorM.push(tramo.metros);
    }
    const salida = lado === 'b' ? apariciones[apariciones.length - 1] : apariciones[0];
    for (let s = j + paso; lado === 'b' ? s <= salida : s >= salida; s += paso) tramo.coords.push(coords[s]);
    j = salida;
  }
}

// Desde un extremo de un elemento, en una dirección: 'union' (cruza la unión
// de ese extremo) o 'adentro' (sigue por el cable o atraviesa el equipo).
function seguir(state, idx, elementoId, ext, direccion, vistos) {
  const pasos = [];
  let actual = { elemento: elementoId, ext, direccion };
  for (let guardia = 0; guardia < LIMITE_PASOS; guardia += 1) {
    const { elemento, ext: e, direccion: dir } = actual;
    const clave = `${elemento}|${e}|${dir}`;
    if (vistos.has(clave)) {
      pasos.push({ tipo: 'fin', motivo: 'lazo', elemento });
      return pasos;
    }
    vistos.add(clave);
    const p = parseExtremo(e);
    if (dir === 'union') {
      const f = idx.usado.get(`${elemento}|${e}`);
      if (!f) {
        pasos.push({ tipo: 'fin', motivo: 'sin-union', elemento, ext: e });
        return pasos;
      }
      const otro = f.a === e ? f.b : f.a;
      pasos.push({ tipo: 'union', elemento, fusion: f, de: e, a: otro });
      actual = { elemento, ext: otro, direccion: 'adentro' };
      continue;
    }
    if (p.tipo === 'c') {
      const cable = state.cables.get(p.id);
      if (!cable) {
        pasos.push({ tipo: 'fin', motivo: 'sin-union', elemento });
        return pasos;
      }
      const r = porCable(state, idx, cable, elemento, p.lado, p.n);
      pasos.push(r.tramo);
      if (r.fin) {
        pasos.push({ tipo: 'fin', ...r.fin });
        return pasos;
      }
      actual = { elemento: r.siguiente.elemento, ext: r.siguiente.ext, direccion: 'union' };
      continue;
    }
    const eq = state.equipos.get(p.id);
    if (!eq) {
      pasos.push({ tipo: 'fin', motivo: 'sin-union', elemento });
      return pasos;
    }
    if (eq.tipo === 'olt') {
      pasos.push({ tipo: 'fin', motivo: 'olt', elemento, equipo: eq.id, puerto: p.n });
      return pasos;
    }
    if (p.lado === 'e') {
      // Entró a un splitter: de acá se abre en varias salidas.
      pasos.push({ tipo: 'fin', motivo: 'splitter', elemento, equipo: eq.id });
      return pasos;
    }
    // Salida de splitter: se sigue por su entrada (la conectada, si hay dos).
    let entrada = extremoEquipo(eq.id, 'e', 1);
    if (eq.entradas > 1 && !idx.usado.has(`${elemento}|${entrada}`)) {
      const segunda = extremoEquipo(eq.id, 'e', 2);
      if (idx.usado.has(`${elemento}|${segunda}`)) entrada = segunda;
    }
    pasos.push({ tipo: 'equipo', elemento, equipo: eq.id, de: e, a: entrada });
    actual = { elemento, ext: entrada, direccion: 'union' };
  }
  pasos.push({ tipo: 'fin', motivo: 'largo', elemento: actual.elemento });
  return pasos;
}

function invertir(paso) {
  if (paso.tipo === 'tramo') {
    return {
      ...paso,
      desde: paso.hasta,
      hasta: paso.desde,
      coords: paso.coords.slice().reverse(),
      pasaPor: paso.pasaPor.slice().reverse(),
      pasaPorM: (paso.pasaPorM ?? []).slice().reverse().map((m) => paso.metros - m),
      ini: paso.fin,
      fin: paso.ini,
    };
  }
  if (paso.tipo === 'union' || paso.tipo === 'equipo') return { ...paso, de: paso.a, a: paso.de };
  return paso;
}

// El camino completo de un pelo que pasa por un extremo: hacia los dos lados.
export function recorrido(state, elementoId, ext) {
  const idx = indice(state);
  const p = parseExtremo(ext);
  const vistos = new Set();
  let ida;
  let vuelta;
  if (p?.tipo === 'c') {
    const cable = state.cables.get(p.id);
    const lados = cable ? ladosEn(cable.properties.nodos, elementoId) : new Set();
    vuelta = seguir(state, idx, elementoId, ext, 'adentro', vistos);
    const otro = extremoCable(p.id, otroLado(p.lado), p.n);
    if (idx.usado.has(`${elementoId}|${ext}`)) {
      ida = seguir(state, idx, elementoId, ext, 'union', vistos);
    } else if (lados.has(otroLado(p.lado)) && !idx.usado.has(`${elementoId}|${otro}`)) {
      // En paso por este elemento: sigue por el otro lado del mismo cable.
      ida = seguir(state, idx, elementoId, otro, 'adentro', vistos);
    } else if (lados.has(otroLado(p.lado))) {
      ida = [{ tipo: 'fin', motivo: 'cortada', elemento: elementoId }];
    } else {
      const tipo = state.elementos.get(elementoId)?.properties.tipo;
      ida = [{ tipo: 'fin', motivo: tipo === 'cliente' ? 'cliente' : 'sin-union', elemento: elementoId, ext }];
    }
  } else {
    ida = seguir(state, idx, elementoId, ext, 'union', vistos);
    vuelta = seguir(state, idx, elementoId, ext, 'adentro', vistos);
  }
  // Lo de un lado se recorrió alejándose del punto de partida: para leerlo de
  // punta a punta se da vuelta (orden y sentido de cada paso).
  let pasos = [...ida.slice().reverse().map(invertir), { tipo: 'inicio', elemento: elementoId, ext }, ...vuelta];
  // Se lee desde la central: primero la OLT si se llega, si no, un nodo.
  const centralEn = (paso) => (paso?.motivo === 'olt' ? 2 : state.elementos.get(paso?.elemento)?.properties.tipo === 'nodo' ? 1 : 0);
  if (centralEn(pasos[pasos.length - 1]) > centralEn(pasos[0])) pasos = pasos.reverse().map(invertir);
  const tramos = pasos.filter((x) => x.tipo === 'tramo');
  const uniones = pasos.filter((x) => x.tipo === 'union');
  return {
    pasos,
    metros: tramos.reduce((s, x) => s + x.metros, 0),
    fusiones: uniones.filter((x) => x.fusion.tipo !== 'conector').length,
    conectores: uniones.filter((x) => x.fusion.tipo === 'conector').length,
    splitters: pasos.filter((x) => x.tipo === 'equipo').map((x) => state.equipos.get(x.equipo)).filter(Boolean),
    lineas: tramos.map((x) => x.coords),
    // Cada tramo con el color de su fibra (y el de su tubo, si el cable tiene varios).
    segmentos: tramos.map((x) => ({ coords: x.coords, ...coloresDeTramo(state, x) })),
  };
}

// El color de la fibra que lleva un tramo y el de su tubo (null con un solo tubo).
export function coloresDeTramo(state, tramo) {
  const cable = state.cables.get(tramo.cable);
  if (!cable) return { color: null, tubo: null };
  const info = infoFibra(cable.properties, tramo.fibra);
  return { color: info.color, tubo: info.tubos > 1 ? info.colorTubo : null };
}

// ------------------------------------------------------------- potencias

// Pérdidas para estimar (valores de planificación, no de medición): fibra en
// 1490 nm, la bajada de GPON; una fusión; un conector (par SC); los splitters
// PLC según cuántas salidas tienen y los desbalanceados según el porcentaje de
// cada salida. Es una guía para comparar con lo medido, no un reemplazo.
export const PERDIDAS = { fibraKm: 0.3, fusion: 0.1, conector: 0.5, excesoFbt: 0.3, entradaDoble: 0.3 };
const PLC_DB = { 2: 3.8, 4: 7.2, 8: 10.5, 16: 13.8, 32: 17.1, 64: 20.5, 128: 24 };

// Lo que pierde una salida de un splitter (dB), o null si no se sabe.
export function perdidaSplitter(eq, salida) {
  const datos = eq?.datos ?? {};
  if (datos.modo === 'fbt') {
    const [x, y] = String(datos.relacion ?? '').split('/').map(Number);
    const pct = salida === 2 ? y : x;
    if (!(pct > 0 && pct < 100)) return null;
    return -10 * Math.log10(pct / 100) + PERDIDAS.excesoFbt;
  }
  const base = PLC_DB[Number(eq?.salidas)];
  if (base === undefined) return null;
  return base + (Number(eq?.entradas) > 1 ? PERDIDAS.entradaDoble : 0);
}

// Pérdida de cada paso de un recorrido y lo acumulado desde su comienzo (la
// central, si se llega). Si el recorrido sale de un puerto de OLT del que se sabe
// con cuánto sale la luz (lo que emite de verdad, si su placa está vinculada con
// la real; si no, la potencia cargada en la placa), también la potencia estimada
// después de cada paso; `leida` dice si ese punto de partida es una lectura.
// Llegar a un cliente suma el conector de la ONT.
export function potencias(state, resultado) {
  const pasos = resultado.pasos;
  const primero = pasos[0];
  const olt = primero?.motivo === 'olt' ? state.equipos.get(primero.equipo) ?? null : null;
  const sale = olt ? potenciaPuerto(state, olt, primero.puerto) : null;
  const inicial = sale ? sale.dbm : null;
  let acumulada = 0;
  let incompleta = false;
  const porPaso = pasos.map((paso) => {
    let perdida = 0;
    if (paso.tipo === 'tramo') perdida = (paso.metros / 1000) * PERDIDAS.fibraKm;
    else if (paso.tipo === 'union') perdida = paso.fusion.tipo === 'conector' ? PERDIDAS.conector : PERDIDAS.fusion;
    else if (paso.tipo === 'equipo') {
      const eq = state.equipos.get(paso.equipo);
      const salida = [paso.de, paso.a].map(parseExtremo).find((x) => x?.lado === 's');
      const l = eq ? perdidaSplitter(eq, salida?.n) : null;
      if (l === null) incompleta = true;
      else perdida = l;
    } else if (paso.tipo === 'fin' && paso.motivo === 'cliente') perdida = PERDIDAS.conector;
    acumulada += perdida;
    return { perdida, acumulada, potencia: inicial === null ? null : inicial - acumulada };
  });
  return { porPaso, total: acumulada, olt, inicial, leida: Boolean(sale?.leida), llega: inicial === null ? null : inicial - acumulada, incompleta };
}

// Hasta dónde llega lo que sale de un extremo (por su unión): el último paso.
export function destino(state, elementoId, ext) {
  const idx = indice(state);
  if (!idx.usado.has(`${elementoId}|${ext}`)) return null;
  const pasos = seguir(state, idx, elementoId, ext, 'union', new Set());
  return pasos[pasos.length - 1] ?? null;
}

// La conexión de un cliente: sigue la fibra 1 de su bajada hasta la primera
// unión (la NAP, casi siempre) y dice hasta dónde llega el pelo.
export function conexionCliente(state, cliente) {
  const idx = indice(state);
  for (const cable of idx.cablesEn.get(cliente.id) ?? []) {
    for (const lado of ladosEn(cable.properties.nodos, cliente.id)) {
      const ext = extremoCable(cable.id, lado, 1);
      const pasos = seguir(state, idx, cliente.id, ext, 'adentro', new Set());
      const union = pasos.find((x) => x.tipo === 'union');
      if (union) return { cable, ext, union, origen: pasos[pasos.length - 1] };
    }
  }
  return null;
}

// Los clientes de cada caja según las cartas: caja -> [clientes] cuya bajada tiene
// su primera unión en esa caja. Se calcula una vez por estado de la red.
export function clientesPorCaja(state) {
  const idx = indice(state);
  if (idx.clientesPorCaja) return idx.clientesPorCaja;
  const out = new Map();
  for (const e of state.elementos.values()) {
    if (e.properties.tipo !== 'cliente') continue;
    const caja = conexionCliente(state, e)?.union.elemento;
    if (caja === undefined) continue;
    if (!out.has(caja)) out.set(caja, []);
    out.get(caja).push(e.id);
  }
  idx.clientesPorCaja = out;
  return out;
}

export const nombreElemento = (state, id) => {
  const e = state.elementos.get(id);
  if (!e) return 'un elemento borrado';
  return e.properties.nombre || ELEMENTOS[e.properties.tipo]?.nombre || e.properties.tipo;
};

// ---------------------------------------------------------------- señal

// Qué tiene luz según las cartas de empalme. Desde cada puerto PON unido de cada
// OLT, la luz cruza las uniones, sigue por las fibras (de largo por donde pasan sin
// cortar) y se abre en las salidas de los splitters. De cada tramo de fibra con luz
// se sabe hacia dónde va (de `ini` a `fin`, los puntos del cable), la pérdida y la
// potencia estimadas al entrar y al llegar, de qué OLT y puerto viene y qué clientes
// quedan abajo. La potencia parte de lo que emite de verdad el puerto, si su placa
// está vinculada con la real y la OLT lo informa (`leida`); si no, de la cargada a
// mano en la placa. `partida` dice si la luz ya pasó por un splitter: hasta ahí
// lleva todo lo del puerto. Se calcula una vez por estado de la red y de las lecturas.
//
//   tramos     [{ cable, fibra, desde, hasta, ini, fin, metros, coords, perdida,
//                 perdidaFin, potencia, potenciaFin, raiz, clientes, termina, partida }]
//   extremos   `${elemento}|${extremo}` -> { sentido: sale | llega | entra | paso,
//                 perdida, potencia, raiz, clientes, incompleta, partida }
//   clientes   cliente -> { perdida, potencia, raiz } (con el conector de la ONT)
//   puertos    `${equipo}:${n}` -> el puerto PON (raíz): { olt, puerto, potencia0, leida, clientes }
//   porCable   cable -> [tramos]
//   porElemento elemento -> [extremos con luz en ese elemento]
//   conflictos [{ elemento, ext, motivo }]: dos-fuentes | otra-olt | contramano
export function iluminacion(state) {
  const idx = indice(state);
  const version = versionLecturas(state);
  if (idx.luz && idx.luz.lecturas === version) return idx.luz;
  const km = PERDIDAS.fibraKm / 1000;
  const tramos = [];
  const extremos = new Map();
  const clientes = new Map();
  const puertos = new Map();
  const porCableLuz = new Map();
  const porElemento = new Map();
  const conflictos = [];
  const anotar = (reg) => {
    if (!porElemento.has(reg.elemento)) porElemento.set(reg.elemento, []);
    porElemento.get(reg.elemento).push(reg);
  };
  const cola = [];
  const conPotencia = (raiz, perdida) => (raiz.potencia0 === null ? null : raiz.potencia0 - perdida);

  // Un extremo con luz; null si ya tenía (de otra fuente o por un lazo): por ahí no se sigue.
  function marcar(elemento, ext, sentido, perdida, padre, raiz, incompleta = false) {
    const clave = `${elemento}|${ext}`;
    const previo = extremos.get(clave);
    if (previo) {
      if (previo.raiz !== raiz) conflictos.push({ elemento, ext, motivo: 'dos-fuentes' });
      return null;
    }
    const reg = {
      tipo: 'extremo', elemento, ext, sentido, perdida, potencia: conPotencia(raiz, perdida), padre, raiz,
      // Lo que pasa de largo tiene abajo lo mismo que su tramo.
      clientes: sentido === 'paso' ? padre.clientes : new Set(),
      incompleta: incompleta || Boolean(padre?.incompleta),
      partida: Boolean(padre?.partida),
    };
    extremos.set(clave, reg);
    anotar(reg);
    return reg;
  }

  for (const eq of [...state.equipos.values()].sort((a, b) => a.id - b.id)) {
    if (eq.tipo !== 'olt' || !state.elementos.has(eq.elemento)) continue;
    for (let n = 1; n <= eq.salidas; n += 1) {
      const ext = extremoEquipo(eq.id, 's', n);
      if (!idx.usado.has(`${eq.elemento}|${ext}`)) continue;
      const sale = potenciaPuerto(state, eq, n);
      const potencia0 = sale ? sale.dbm : null;
      const raiz = {
        tipo: 'extremo', elemento: eq.elemento, ext, sentido: 'sale', perdida: 0, potencia: potencia0, padre: null,
        olt: eq.id, puerto: n, potencia0, leida: Boolean(sale?.leida), clientes: new Set(), incompleta: false, partida: false,
      };
      raiz.raiz = raiz;
      extremos.set(`${eq.elemento}|${ext}`, raiz);
      anotar(raiz);
      puertos.set(`${eq.id}:${n}`, raiz);
      cola.push({ elemento: eq.elemento, ext, direccion: 'union', reg: raiz });
    }
  }

  for (let i = 0; i < cola.length; i += 1) {
    const { elemento, ext, direccion, reg } = cola[i];
    const { raiz } = reg;
    if (direccion === 'union') {
      const f = idx.usado.get(`${elemento}|${ext}`);
      if (!f) continue;
      const otro = f.a === ext ? f.b : f.a;
      const p = parseExtremo(otro);
      const perdida = reg.perdida + (f.tipo === 'conector' ? PERDIDAS.conector : PERDIDAS.fusion);
      const sentido = p?.tipo === 'c' ? 'sale' : 'entra';
      const siguiente = marcar(elemento, otro, sentido, perdida, reg, raiz);
      if (siguiente) cola.push({ elemento, ext: otro, direccion: 'adentro', reg: siguiente });
      continue;
    }
    const p = parseExtremo(ext);
    if (p?.tipo === 'c') {
      const cable = state.cables.get(p.id);
      if (!cable) continue;
      const r = porCable(state, idx, cable, elemento, p.lado, p.n);
      const t = r.tramo;
      const perdidaFin = reg.perdida + t.metros * km;
      const tramo = {
        tipo: 'tramo', cable: p.id, fibra: p.n, desde: elemento, hasta: t.hasta, ini: t.ini, fin: t.fin, metros: t.metros,
        coords: t.coords, pasaPor: t.pasaPor, pasaPorM: t.pasaPorM, perdida: reg.perdida, perdidaFin, potencia: reg.potencia,
        potenciaFin: conPotencia(raiz, perdidaFin), padre: reg, raiz, clientes: new Set(), incompleta: reg.incompleta,
        termina: r.siguiente ? 'union' : r.fin?.motivo ?? null, partida: reg.partida,
      };
      tramos.push(tramo);
      if (!porCableLuz.has(p.id)) porCableLuz.set(p.id, []);
      porCableLuz.get(p.id).push(tramo);
      const llegada = otroLado(p.lado);
      t.pasaPor.forEach((x, k) => {
        const perdida = reg.perdida + t.pasaPorM[k] * km;
        marcar(x, extremoCable(p.id, llegada, p.n), 'paso', perdida, tramo, raiz);
        marcar(x, extremoCable(p.id, p.lado, p.n), 'paso', perdida, tramo, raiz);
      });
      if (r.siguiente) {
        const llega = marcar(r.siguiente.elemento, r.siguiente.ext, 'llega', perdidaFin, tramo, raiz);
        if (llega) cola.push({ elemento: r.siguiente.elemento, ext: r.siguiente.ext, direccion: 'union', reg: llega });
      } else if (r.fin?.motivo === 'cliente') {
        const cliente = r.fin.elemento;
        if (clientes.has(cliente)) {
          conflictos.push({ elemento: cliente, ext: null, motivo: 'dos-fuentes' });
        } else {
          const perdida = perdidaFin + PERDIDAS.conector;
          clientes.set(cliente, {
            tipo: 'cliente', elemento: cliente, perdida, potencia: conPotencia(raiz, perdida), padre: tramo, raiz, incompleta: tramo.incompleta,
          });
        }
      } else if (t.hasta !== null) {
        // La luz llega hasta acá y no sigue: la fibra no está unida (o está cortada de este lado).
        marcar(t.hasta, extremoCable(p.id, llegada, p.n), 'llega', perdidaFin, tramo, raiz);
      }
      continue;
    }
    const eq = p ? state.equipos.get(p.id) : null;
    if (!eq) continue;
    if (eq.tipo === 'olt') {
      conflictos.push({ elemento, ext, motivo: 'otra-olt' });
      continue;
    }
    if (p.lado === 's') {
      // Entra luz por una salida: el splitter está al revés (o la luz llega de dos lados).
      conflictos.push({ elemento, ext, motivo: 'contramano' });
      continue;
    }
    for (let s = 1; s <= eq.salidas; s += 1) {
      const l = perdidaSplitter(eq, s);
      const salida = extremoEquipo(eq.id, 's', s);
      const r = marcar(elemento, salida, 'sale', reg.perdida + (l ?? 0), reg, raiz, l === null);
      if (r) r.partida = true; // de un splitter para abajo ya no va todo lo del puerto
      if (r && idx.usado.has(`${elemento}|${salida}`)) cola.push({ elemento, ext: salida, direccion: 'union', reg: r });
    }
  }

  // Cada cliente cuenta para todo lo que tiene arriba, hasta su puerto PON.
  for (const llegada of clientes.values()) {
    for (let x = llegada.padre; x; x = x.padre) x.clientes.add(llegada.elemento);
  }

  const out = { rev: state.rev, lecturas: version, tramos, extremos, clientes, puertos, porCable: porCableLuz, porElemento, conflictos, segmentos: null };
  idx.luz = out;
  return out;
}

// Lo que alimenta un puerto PON según las cartas: todos los tramos con su luz y,
// aparte, el tronco, que va del puerto al primer splitter (por ahí pasa todo lo del
// puerto: si se quedó sin ninguna ONT en línea, el corte está en el tronco). null si
// ese puerto no está unido a nada.
//   { raiz, tramos, tronco, metros (del tronco), hasta (el elemento donde termina el
//     tronco, o null si queda en una punta suelta), cables, cajas, clientes }
export function arbolDePuerto(state, equipoId, n) {
  const luz = iluminacion(state);
  const raiz = luz.puertos.get(`${equipoId}:${n}`);
  if (!raiz) return null;
  const tramos = luz.tramos.filter((t) => t.raiz === raiz);
  const tronco = tramos.filter((t) => !t.partida);
  const cajas = new Set();
  for (const [elemento, regs] of luz.porElemento) {
    if (state.elementos.get(elemento)?.properties.tipo === 'nap' && regs.some((r) => r.raiz === raiz)) cajas.add(elemento);
  }
  return {
    raiz,
    tramos,
    tronco,
    metros: tronco.reduce((a, t) => a + t.metros, 0),
    hasta: tronco.length ? tronco[tronco.length - 1].hasta : raiz.elemento,
    cables: new Set(tramos.map((t) => t.cable)),
    cajas,
    clientes: raiz.clientes,
  };
}

// Dónde está en el mapa un puerto PON real (el de una OLT leída, por su interfaz
// "0/13/2"): la placa de la carta vinculada con su placa y el número de ese puerto en
// ella. null si esa placa no está en el mapa.
export function puertoEnMapa(state, redId, oltNombre, interfaz) {
  const corte = String(interfaz ?? '').lastIndexOf('/');
  if (corte < 0) return null;
  const placa = interfaz.slice(0, corte);
  const numero = Number(interfaz.slice(corte + 1));
  for (const eq of state.equipos.values()) {
    if (!vinculada(eq) || eq.red !== redId || eq.datos.placa !== placa || !state.elementos.has(eq.elemento)) continue;
    const real = placaReal(state, eq);
    if (!(real ? igualNombre(real.olt.nombre, oltNombre) : igualNombre(eq.datos.olt, oltNombre))) continue;
    const n = numero - primerPuerto(eq) + 1;
    return n >= 1 && n <= eq.salidas ? { eq, n } : null;
  }
  return null;
}

// Dónde se juntan los recorridos de la luz de varios clientes: el elemento (caja,
// botella o nodo) más cercano a ellos por el que pasa la luz de todos. Si cayeron
// juntos, el problema está ahí o antes. Devuelve null si ninguno tiene luz en el
// mapa; si no, { elemento, conLuz (cuántos de la lista tienen luz), abajo (cuántos
// clientes cuelgan de ese elemento por esas fibras), todos (no cuelga nadie más
// que los de la lista), cable (el cable por el que le llega la luz, si es uno solo) }.
export function comunDeClientes(state, ids) {
  const luz = iluminacion(state);
  const cadenas = [];
  for (const id of ids) {
    const llegada = luz.clientes.get(id);
    if (!llegada) continue;
    const cadena = []; // del cliente hacia la OLT: [{ elemento, regs }]
    for (let reg = llegada.padre; reg; reg = reg.padre) {
      if (reg.tipo !== 'extremo') continue;
      if (cadena.at(-1)?.elemento === reg.elemento) cadena.at(-1).regs.push(reg);
      else cadena.push({ elemento: reg.elemento, regs: [reg] });
    }
    cadenas.push(cadena.reverse());
  }
  if (!cadenas.length) return null;
  let nivel = -1;
  while (cadenas[0][nivel + 1] && cadenas.every((c) => c[nivel + 1]?.elemento === cadenas[0][nivel + 1].elemento)) nivel += 1;
  if (nivel < 0) return null; // salen de nodos distintos
  const lista = new Set(ids);
  const abajo = new Set();
  const cables = new Set();
  for (const c of cadenas) {
    // El primer registro de la luz en ese elemento (por donde entra): lo de abajo y el cable que la trae.
    const entrada = c[nivel].regs.at(-1);
    for (const cliente of entrada.clientes) abajo.add(cliente);
    cables.add(entrada.padre?.tipo === 'tramo' ? entrada.padre.cable : null);
  }
  return {
    elemento: cadenas[0][nivel].elemento,
    conLuz: cadenas.length,
    abajo: abajo.size,
    todos: [...abajo].every((cliente) => lista.has(cliente)),
    cable: cables.size === 1 ? [...cables][0] : null,
  };
}

// ------------------------------------------------------- cortar y unir cables

// Los cables con los que se puede volver a unir uno: los que tienen una punta en el
// mismo elemento que una punta de este, con las mismas fibras, fibras por tubo y colores.
//   [{ cable, elemento }]
export function cablesParaUnir(state, cableId) {
  const c = state.cables.get(cableId);
  if (!c) return [];
  const nodos = c.properties.nodos ?? [];
  const puntas = new Set([nodos[0], nodos.at(-1)].filter((x) => x !== null && x !== undefined && state.elementos.has(x)));
  const out = [];
  for (const otro of state.cables.values()) {
    if (otro.id === cableId) continue;
    const p = otro.properties;
    if (p.fibras !== c.properties.fibras || (p.por_tubo ?? 0) !== (c.properties.por_tubo ?? 0) || p.colores !== c.properties.colores) continue;
    const n = p.nodos ?? [];
    for (const x of [n[0], n.at(-1)]) {
      if (puntas.has(x) && !out.some((o) => o.cable.id === otro.id)) out.push({ cable: otro, elemento: x });
    }
  }
  return out;
}

// El lado de un cable que hay en un elemento donde termina o empieza: 'a' si termina
// ahí (el tramo va hacia su comienzo), 'b' si empieza.
const ladoEnPunta = (cable, x) => ((cable.properties.nodos ?? []).at(-1) === x ? 'a' : 'b');

// Qué pasaría al unir dos cables en el elemento x: empalmes directos fibra con fibra
// entre los dos (se quitan: la fibra pasa de largo), fibras sueltas de los dos lados
// (van a quedar pasando de largo) y uniones con otra cosa (quedan como están).
export function previaUnion(state, aId, bId, x) {
  const a = state.cables.get(aId);
  const b = state.cables.get(bId);
  if (!a || !b) return { directas: 0, sueltas: 0, otras: 0 };
  const la = ladoEnPunta(a, x);
  const lb = ladoEnPunta(b, x);
  const usados = new Map();
  for (const f of indice(state).fusionesEn.get(x) ?? []) {
    usados.set(f.a, f.b);
    usados.set(f.b, f.a);
  }
  let directas = 0;
  let sueltas = 0;
  let otras = 0;
  for (let n = 1; n <= a.properties.fibras; n += 1) {
    const ea = extremoCable(aId, la, n);
    const eb = extremoCable(bId, lb, n);
    if (usados.get(ea) === eb) directas += 1;
    else if (!usados.has(ea) && !usados.has(eb)) sueltas += 1;
    else otras += Number(usados.has(ea)) + Number(usados.has(eb));
  }
  return { directas, sueltas, otras };
}

// Dónde queda el corte de un cable si se toca en `punto` (en píxeles de la pantalla, con
// `proyectar` que pasa [lon, lat] a {x, y}): sobre un punto del cable que no sea una
// punta (a menos de `iman` píxeles), o en un punto nuevo sobre el tramo más cercano.
//   { indice } | { tramo, punto: [lon, lat] }, con la distancia; null si el cable no existe.
export function lugarDeCorte(cable, punto, proyectar, desproyectar, iman = 14) {
  const coords = cable?.geometry.coordinates;
  if (!coords || coords.length < 2) return null;
  const pts = coords.map(proyectar);
  let mejor = null;
  for (let i = 0; i < pts.length - 1; i += 1) {
    const p = pts[i];
    const q = pts[i + 1];
    const dx = q.x - p.x;
    const dy = q.y - p.y;
    const l2 = dx * dx + dy * dy;
    const u = l2 ? Math.max(0, Math.min(1, ((punto.x - p.x) * dx + (punto.y - p.y) * dy) / l2)) : 0;
    const x = p.x + u * dx;
    const y = p.y + u * dy;
    const d = Math.hypot(punto.x - x, punto.y - y);
    if (!mejor || d < mejor.distancia) mejor = { tramo: i, u, x, y, distancia: d };
  }
  // ¿Cae sobre un punto del cable?
  let vertice = null;
  pts.forEach((p, k) => {
    const d = Math.hypot(punto.x - p.x, punto.y - p.y);
    if (d <= iman && (!vertice || d < vertice.d)) vertice = { k, d };
  });
  if (vertice) return { indice: vertice.k, distancia: mejor.distancia, punta: vertice.k === 0 || vertice.k === pts.length - 1 };
  const ll = desproyectar({ x: mejor.x, y: mejor.y });
  return { tramo: mejor.tramo, punto: ll, distancia: mejor.distancia, punta: false };
}

// ------------------------------------------------------- traza al nodo

// Los cables como un grafo entre elementos: de cada elemento pegado a un cable, al
// siguiente elemento pegado del mismo cable, con los puntos de ese pedazo y su largo.
function grafoDeCables(state) {
  const idx = indice(state);
  if (idx.grafo) return idx.grafo;
  const vecinos = new Map();
  const unir = (a, b, arista) => {
    if (!vecinos.has(a)) vecinos.set(a, []);
    vecinos.get(a).push({ ...arista, hacia: b });
  };
  for (const c of state.cables.values()) {
    const nodos = c.properties.nodos ?? [];
    const coords = c.geometry.coordinates;
    let anterior = null;
    let metros = 0;
    for (let i = 0; i < nodos.length; i += 1) {
      if (i > 0) metros += distancia(coords[i - 1], coords[i]);
      if (nodos[i] === null || !state.elementos.has(nodos[i])) continue;
      if (anterior !== null && nodos[anterior] !== nodos[i]) {
        const tramo = coords.slice(anterior, i + 1);
        unir(nodos[anterior], nodos[i], { cable: c.id, coords: tramo, metros });
        unir(nodos[i], nodos[anterior], { cable: c.id, coords: tramo.slice().reverse(), metros });
      }
      anterior = i;
      metros = 0;
    }
  }
  idx.grafo = vecinos;
  return vecinos;
}

// El camino más corto por los cables dibujados desde un elemento hasta el nodo más
// cercano: [{ cable, coords, metros, desde, hasta }] del nodo al elemento, o null.
function caminoPorCables(state, elementoId) {
  const vecinos = grafoDeCables(state);
  const dist = new Map([[elementoId, 0]]);
  const previo = new Map();
  const cola = [[0, elementoId]];
  const vistos = new Set();
  while (cola.length) {
    // (las redes de un cliente tienen cientos de elementos: alcanza con ordenar)
    cola.sort((x, y) => x[0] - y[0]);
    const [d, id] = cola.shift();
    if (vistos.has(id)) continue;
    vistos.add(id);
    if (id !== elementoId && state.elementos.get(id)?.properties.tipo === 'nodo') {
      const tramos = [];
      for (let x = id; x !== elementoId;) {
        const p = previo.get(x);
        // p va del elemento hacia el nodo: se da vuelta para leerlo desde el nodo.
        tramos.push({ cable: p.cable, coords: p.coords.slice().reverse(), metros: p.metros, desde: x, hasta: p.desde });
        x = p.desde;
      }
      return tramos;
    }
    for (const a of vecinos.get(id) ?? []) {
      const nd = d + a.metros;
      if (nd < (dist.get(a.hacia) ?? Infinity)) {
        dist.set(a.hacia, nd);
        previo.set(a.hacia, { ...a, desde: id });
        cola.push([nd, a.hacia]);
      }
    }
  }
  return null;
}

// Los puntos de una línea hasta el punto más cercano a `punto` (para cortar un tramo
// de fibra que sigue de largo justo donde pasa por el elemento).
function cortarEn(coords, punto) {
  let mejor = coords.length - 1;
  let menor = Infinity;
  coords.forEach((c, i) => {
    const d = distancia(c, punto);
    if (d < menor) {
      menor = d;
      mejor = i;
    }
  });
  return coords.slice(0, mejor + 1);
}

// La traza de un elemento (una caja, una NAP, una botella o un cliente) hasta la
// central, como el mapa de SmartOLT. Si las cartas de empalme llevan luz de una OLT
// hasta el elemento, es el camino exacto de esa fibra ('fibra'), con el puerto PON del
// que sale y la potencia estimada al llegar. Si no, el camino más corto por los cables
// dibujados hasta el nodo más cercano ('cables'). null si el elemento no existe.
//   { via: 'fibra' | 'cables' | null, elementos (del nodo al elemento), tramos
//     [{ cable, fibra?, coords, metros }], metros, nodo, raiz?, potencia?, perdida?,
//     puertos (de cuántos puertos PON le llega luz), segmentos (para el mapa) }
export function trazaAlNodo(state, elementoId) {
  const el = state.elementos.get(elementoId);
  if (!el) return null;
  const luz = iluminacion(state);
  const aca = el.geometry.coordinates;
  let regs;
  if (el.properties.tipo === 'cliente') {
    const llegada = luz.clientes.get(elementoId);
    regs = llegada ? [llegada] : [];
  } else {
    regs = luz.porElemento.get(elementoId) ?? [];
  }
  // Por dónde entra la luz de cada puerto: lo que llega (o pasa de largo) con la menor pérdida.
  const porRaiz = new Map();
  for (const r of regs) {
    if (r.tipo === 'extremo' && !['llega', 'paso'].includes(r.sentido)) continue;
    const previo = porRaiz.get(r.raiz);
    const mejor = !previo || (previo.sentido === 'paso' && r.sentido !== 'paso') || (previo.sentido === r.sentido && r.perdida < previo.perdida);
    if (mejor) porRaiz.set(r.raiz, r);
  }
  if (porRaiz.size) {
    // Con varios puertos, el que trae luz con menos pérdida.
    const reg = [...porRaiz.values()].sort((a, b) => a.perdida - b.perdida)[0];
    const tramosLuz = [];
    for (let x = reg; x; x = x.padre) if (x.tipo === 'tramo') tramosLuz.push(x);
    tramosLuz.reverse();
    const tramos = tramosLuz.map((t, i) => {
      // Una fibra que pasa de largo por el elemento se corta donde pasa por él.
      const ultimo = i === tramosLuz.length - 1 && reg.tipo === 'extremo' && reg.sentido === 'paso';
      const k = ultimo ? t.pasaPor.indexOf(elementoId) : -1;
      return {
        cable: t.cable,
        fibra: t.fibra,
        coords: ultimo ? cortarEn(t.coords, aca) : t.coords,
        metros: k >= 0 ? t.pasaPorM[k] : t.metros,
        desde: t.desde,
        hasta: ultimo ? elementoId : t.hasta,
        pasaPor: k >= 0 ? t.pasaPor.slice(0, k) : t.pasaPor,
        tramo: t,
      };
    });
    const elementos = [];
    const sumar = (id) => {
      if (id !== null && id !== undefined && elementos.at(-1) !== id) elementos.push(id);
    };
    sumar(reg.raiz.elemento);
    for (const t of tramos) {
      sumar(t.desde);
      for (const p of t.pasaPor) sumar(p);
      sumar(t.hasta);
    }
    sumar(elementoId);
    return {
      via: 'fibra',
      elementos,
      tramos,
      metros: tramos.reduce((a, t) => a + t.metros, 0),
      nodo: reg.raiz.elemento,
      raiz: reg.raiz,
      potencia: reg.potencia,
      perdida: reg.perdida,
      incompleta: Boolean(reg.incompleta),
      puertos: porRaiz.size,
      segmentos: tramos.map((t) => ({ coords: t.coords, ...coloresDeTramo(state, t.tramo) })),
    };
  }
  if (el.properties.tipo === 'nodo') return { via: null, elementos: [elementoId], tramos: [], metros: 0, nodo: elementoId, puertos: 0, segmentos: [] };
  const camino = caminoPorCables(state, elementoId);
  if (!camino) return { via: null, elementos: [elementoId], tramos: [], metros: 0, nodo: null, puertos: 0, segmentos: [] };
  const elementos = [camino[0].desde, ...camino.map((t) => t.hasta)];
  return {
    via: 'cables',
    elementos,
    tramos: camino,
    metros: camino.reduce((a, t) => a + t.metros, 0),
    nodo: camino[0].desde,
    puertos: 0,
    segmentos: camino.map((t) => ({ coords: t.coords, color: null, tubo: null })),
  };
}

// Los tramos con luz partidos en segmentos (de un elemento con carta o un cliente al
// siguiente), para dibujarlos: cada segmento con sus puntos (desde, hasta), su
// sentido (1: en el orden de los puntos del cable; -1: al revés), las fibras con luz
// que van en ese sentido y los clientes que quedan abajo.
export function segmentosConLuz(state) {
  const luz = iluminacion(state);
  if (luz.segmentos) return luz.segmentos;
  const cortesDe = new Map();
  const cortes = (cable) => {
    if (!cortesDe.has(cable.id)) {
      const nodos = cable.properties.nodos ?? [];
      const out = [0];
      for (let i = 1; i < nodos.length - 1; i += 1) {
        const tipo = nodos[i] === null ? null : state.elementos.get(nodos[i])?.properties.tipo;
        if (CON_CARTA.has(tipo) || tipo === 'cliente') out.push(i);
      }
      if (nodos.length > 1) out.push(nodos.length - 1);
      cortesDe.set(cable.id, out);
    }
    return cortesDe.get(cable.id);
  };
  const porClave = new Map();
  for (const t of luz.tramos) {
    const cable = state.cables.get(t.cable);
    if (!cable || t.ini === null || t.fin === null || t.ini === t.fin) continue;
    const c = cortes(cable);
    const sentido = t.fin > t.ini ? 1 : -1;
    const lo = Math.min(t.ini, t.fin);
    const hi = Math.max(t.ini, t.fin);
    for (let s = 0; s < c.length - 1; s += 1) {
      if (c[s] < lo || c[s + 1] > hi) continue;
      const clave = `${t.cable}:${s}:${sentido}`;
      let seg = porClave.get(clave);
      if (!seg) {
        seg = { cable: t.cable, segmento: s, desde: c[s], hasta: c[s + 1], sentido, fibras: new Set(), clientes: new Set(), tramos: [] };
        porClave.set(clave, seg);
      }
      seg.fibras.add(t.fibra);
      for (const x of t.clientes) seg.clientes.add(x);
      seg.tramos.push(t);
    }
  }
  luz.segmentos = [...porClave.values()];
  return luz.segmentos;
}

// El sentido de la red en los cables sin luz: del nodo hacia afuera, según la
// distancia por los cables (cada tramo entre dos elementos va del más cercano a un
// nodo al más lejano). Tramos seguidos en el mismo sentido van juntos. Lo que no
// llega a ningún nodo, y las puntas sueltas, quedan sin sentido.
export function sentidoDeRed(state) {
  const luz = iluminacion(state);
  const dist = distanciasANodos(state);
  const out = [];
  for (const c of state.cables.values()) {
    if (luz.porCable.has(c.id)) continue;
    const nodos = c.properties.nodos ?? [];
    const marcas = [];
    nodos.forEach((id, i) => {
      if (id !== null && dist.has(id)) marcas.push(i);
    });
    let tramo = null;
    for (let k = 1; k < marcas.length; k += 1) {
      const a = marcas[k - 1];
      const b = marcas[k];
      const da = dist.get(nodos[a]);
      const db = dist.get(nodos[b]);
      const sentido = db > da ? 1 : db < da ? -1 : 0;
      if (tramo && tramo.sentido === sentido && tramo.hasta === a) {
        tramo.hasta = b;
      } else {
        if (tramo?.sentido) out.push(tramo);
        tramo = { cable: c.id, desde: a, hasta: b, sentido };
      }
    }
    if (tramo?.sentido) out.push(tramo);
  }
  return out;
}

// Cómo está lo que queda abajo de un punto con luz, según el estado de las ONT de
// sus clientes (estados: cliente -> { estado }): con tráfico (alguna en línea),
// caída (ninguna en línea y alguna sin señal) o solo con luz (sin datos).
export function estadoAbajo(clientes, estados) {
  let enLinea = 0;
  let caidos = 0;
  for (const id of clientes ?? []) {
    const e = estados?.get(id)?.estado;
    if (!e) continue;
    if (e === 'online') enLinea += 1;
    else caidos += 1;
  }
  const total = clientes?.size ?? 0;
  return {
    estado: enLinea ? 'trafico' : caidos ? 'caida' : 'luz',
    clientes: total,
    enLinea,
    caidos,
    sinDato: total - enLinea - caidos,
  };
}

// Cómo está la luz en un punto (un extremo o un tramo de `iluminacion`): lo que
// dicen las ONT de los clientes que tiene abajo y, si el puerto PON del que sale
// está vinculado con el real, lo que se lee de ese puerto. Mientras la luz no pasó
// por un splitter lleva todas las ONT del puerto: con alguna en línea hay tráfico
// y con todas caídas no (aunque en el mapa no haya ningún cliente cruzado con su
// ONT). Y si el puerto entero se quedó sin ONT en línea, todo lo que cuelga de él
// está caído. Devuelve lo de estadoAbajo más { puerto, entero } si hay lectura.
export function estadoLuz(state, reg, estados, clientes = reg?.clientes) {
  const abajo = estadoAbajo(clientes, estados);
  const raiz = reg?.raiz;
  const eq = raiz ? state.equipos.get(raiz.olt) : null;
  const puerto = eq ? lecturaPuerto(state, eq, raiz.puerto) : null;
  if (!puerto?.onts) return abajo;
  abajo.puerto = puerto;
  abajo.entero = !reg.partida;
  if (!puerto.en_linea) abajo.estado = 'caida';
  else if (!reg.partida) abajo.estado = 'trafico';
  return abajo;
}

// Lo mismo para un segmento de cable con luz (de `segmentosConLuz`), que puede llevar
// fibras de varios puertos: con tráfico si alguna lo tiene; caído si ninguna lo tiene
// y alguna está caída. onts y ontsEnLinea: las de los puertos que pasan enteros.
export function estadoSegmento(state, seg, estados) {
  const abajo = estadoAbajo(seg.clientes, estados);
  let trafico = abajo.estado === 'trafico';
  let caida = abajo.estado === 'caida';
  const puertos = new Set();
  for (const t of seg.tramos) {
    const e = estadoLuz(state, t, estados);
    if (e.estado === 'trafico') trafico = true;
    else if (e.estado === 'caida') caida = true;
    if (e.puerto && e.entero) puertos.add(e.puerto);
  }
  abajo.estado = trafico ? 'trafico' : caida ? 'caida' : 'luz';
  abajo.onts = 0;
  abajo.ontsEnLinea = 0;
  for (const x of puertos) {
    abajo.onts += x.onts;
    abajo.ontsEnLinea += x.en_linea ?? 0;
  }
  return abajo;
}

const numeroComa = (x) => Math.abs(x).toFixed(1).replace('.', ',');

// "≈ −14,2 dBm" si la OLT tiene cargada su potencia; si no, lo que se perdió desde ella.
export function textoPotencia(reg) {
  if (!reg) return '';
  const aprox = reg.incompleta ? ' (falta la pérdida de un splitter)' : '';
  if (Number.isFinite(reg.potencia)) return `≈ ${reg.potencia < -0.05 ? '−' : ''}${numeroComa(reg.potencia)} dBm${aprox}`;
  return `${numeroComa(reg.perdida)} dB perdidos desde la OLT${aprox}`;
}

// "OLT-1 PON 3": de dónde viene la luz de un punto.
export function origenLuz(state, reg) {
  const raiz = reg?.raiz;
  const eq = raiz ? state.equipos.get(raiz.olt) : null;
  return eq ? etiquetaPuerto(eq, 's', raiz.puerto, nombreOlt(state, eq)) : 'una OLT';
}

// "8 clientes abajo, 7 en línea". Con la lectura del puerto real (estadoLuz), antes de
// un splitter: "40 ONT en el puerto, 37 en línea; en el mapa, 8 clientes abajo".
export function textoAbajo(abajo) {
  const partes = [];
  if (abajo?.clientes) {
    partes.push(`${abajo.clientes} cliente${abajo.clientes === 1 ? '' : 's'} abajo`);
    if (abajo.enLinea || abajo.caidos) {
      partes.push(`${abajo.enLinea} en línea`);
      if (abajo.caidos) partes.push(`${abajo.caidos} sin señal`);
    }
  }
  const delMapa = partes.join(', ');
  const p = abajo?.puerto;
  if (p && abajo.entero) {
    return `${p.onts} ONT en el puerto, ${p.en_linea ?? 0} en línea${delMapa ? `; en el mapa, ${delMapa}` : ''}`;
  }
  if (p && !p.en_linea) return `${delMapa || 'sin clientes abajo'}; su puerto PON no tiene ninguna ONT en línea`;
  // Varias fibras juntas (un cable): las ONT de los puertos que pasan enteros por ahí.
  if (!p && abajo?.onts) {
    return `${abajo.onts} ONT en sus puertos PON, ${abajo.ontsEnLinea} en línea${delMapa ? `; en el mapa, ${delMapa}` : ''}`;
  }
  return delMapa || 'sin clientes abajo';
}

// Lo que se lee de un puerto PON real, en una línea: "40 ONT, 37 en línea, 3 sin señal
// (2 sin energía, 1 LOS) · emite 5,3 dBm · reciben −22,1 dBm (la peor, −27,0)".
export function textoLectura(p) {
  if (!p) return '';
  const db = (x) => `${x < -0.05 ? '−' : ''}${numeroComa(x)}`;
  const partes = [];
  if (p.onts) {
    const caidas = p.onts - (p.en_linea ?? 0);
    const causas = [p.energia ? `${p.energia} sin energía` : null, p.fibra ? `${p.fibra} LOS` : null,
      p.cortadas ? `${p.cortadas} por corte` : null, p.otras ? `${p.otras} por otra causa` : null].filter(Boolean).join(', ');
    partes.push(`${p.onts} ONT, ${p.en_linea ?? 0} en línea${caidas ? `, ${caidas} sin señal${causas ? ` (${causas})` : ''}` : ''}`);
  } else {
    partes.push(p.estado === 'up' ? 'en servicio, sin ONT' : p.estado === 'down' ? 'sin ONT en línea' : 'sin ONT');
  }
  if (Number.isFinite(p.tx)) partes.push(`emite ${db(p.tx)} dBm`);
  if (Number.isFinite(p.rx_prom)) partes.push(`reciben ${db(p.rx_prom)} dBm${Number.isFinite(p.rx_min) && p.en_linea > 1 ? ` (la peor, ${db(p.rx_min)})` : ''}`);
  return partes.join(' · ');
}

// Cómo está un puerto PON real, para pintarlo: caido (tiene ONT y ninguna en línea),
// parcial (cayeron varias juntas), atencion (alguna recibe al límite o se quedó sin
// luz; las que están apagadas, sin energía, no cuentan), bien, libre (en servicio,
// sin ONT) o apagado.
export function nivelLectura(p) {
  if (!p) return null;
  if (p.onts) {
    if (p.nivel === 'caido' || p.nivel === 'parcial') return p.nivel;
    return p.nivel === 'atencion' || p.fibra > 0 ? 'atencion' : 'bien';
  }
  return p.estado === 'up' ? 'libre' : p.estado ? 'apagado' : 'libre';
}
