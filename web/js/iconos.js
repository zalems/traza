// Íconos: los mismos dibujos (24 × 24, de trazo) sirven para la barra de
// herramientas y, dentro de un disco del color de cada tipo, para el mapa.

import { ELEMENTOS } from './modelo.js';

export const GLIFOS = {
  ver: '<path d="M5 3l14 8-6 2-3 6z"/>',
  nodo: '<rect x="3" y="4" width="18" height="6" rx="1.5"/><rect x="3" y="14" width="18" height="6" rx="1.5"/><path d="M7 7h.01M7 17h.01"/>',
  poste: '<path d="M12 3v18M7 7h10M8 21h8"/>',
  caja: '<rect x="4" y="5" width="16" height="14" rx="2"/><path d="M4 11h16"/>',
  nap: '<rect x="4" y="4" width="16" height="16" rx="3"/><circle cx="9" cy="10" r="1.2"/><circle cx="15" cy="10" r="1.2"/><circle cx="9" cy="15" r="1.2"/><circle cx="15" cy="15" r="1.2"/>',
  botella: '<rect x="7" y="3" width="10" height="18" rx="5"/><path d="M7 9h10M7 15h10"/>',
  cliente: '<path d="M4 11.5 12 5l8 6.5"/><path d="M6.5 10v9.5h11V10"/><path d="M10.5 19.5v-5h3v5"/>',
  reserva: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><path d="M20 12h2"/>',
  cable: '<path d="M3 18c4 0 4-10 8-10s4 8 8 8"/><circle cx="3" cy="18" r="1.8"/><circle cx="19" cy="16" r="1.8"/>',
  red: '<circle cx="12" cy="5" r="2.2"/><circle cx="5" cy="19" r="2.2"/><circle cx="19" cy="19" r="2.2"/><path d="M12 7.2V12m0 0-5.4 5.4M12 12l5.4 5.4"/>',
};

export const svgIcono = (nombre) => `<svg viewBox="0 0 24 24" aria-hidden="true">${GLIFOS[nombre] ?? ''}</svg>`;

export const VARIANTES = ['lleno', 'proyectado', 'baja'];
const GRIS_BAJA = '#9aa3ab';

// Marcador del mapa, dibujado al doble de resolución (pixelRatio 2).
function svgMarcador(tipo, variante) {
  const def = ELEMENTOS[tipo];
  const d = def.tam * 2; // diámetro en px del dibujo
  const w = d + 8;
  const c = w / 2;
  const relleno = variante === 'proyectado' ? '#ffffff' : variante === 'baja' ? GRIS_BAJA : def.color;
  const borde = variante === 'proyectado' ? def.color : '#ffffff';
  const trazo = variante === 'proyectado' ? def.color : '#ffffff';
  const grosor = tipo === 'poste' ? 3 : 4; // el borde blanco: 1,5 y 2 px en pantalla
  const guiones = variante === 'proyectado' ? ' stroke-dasharray="7 4"' : '';
  const r = d / 2 - grosor / 2;
  const forma = tipo === 'nodo'
    ? (k, extra) => `<rect x="${c - r - k}" y="${c - r - k}" width="${2 * (r + k)}" height="${2 * (r + k)}" rx="${d * 0.22}" ${extra}/>`
    : (k, extra) => `<circle cx="${c}" cy="${c}" r="${r + k}" ${extra}/>`;
  let glifo = '';
  if (tipo !== 'poste') {
    const escala = (d * 0.6) / 24;
    const desde = c - 12 * escala;
    glifo = `<g transform="translate(${desde} ${desde}) scale(${escala})" fill="none" stroke="${trazo}" stroke-width="2.4" `
      + `stroke-linecap="round" stroke-linejoin="round">${GLIFOS[tipo]}</g>`;
  }
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${w}" viewBox="0 0 ${w} ${w}">`
    + forma(grosor / 2 + 1, 'fill="none" stroke="rgba(0,0,0,0.38)" stroke-width="2"')
    + forma(0, `fill="${relleno}" stroke="${borde}" stroke-width="${grosor}"${guiones}`)
    + glifo
    + '</svg>';
}

// Los dibujos de cerca (48 × 48): cada equipo con su forma y sus partes. `cuerpo` es la silueta;
// `partes` lo que va adentro, con t: la tinta (blanca, o del color del tipo si está proyectado) y
// s: la sombra que separa las partes.
const DETALLES = {
  // La NAP: la tapa con su cierre, dos filas de bocas y las salidas de las bajadas.
  nap: {
    cuerpo: 'M13 4h22a6 6 0 0 1 6 6v26a5 5 0 0 1-5 5h-1v3h-5v-3h-3.5v3h-5v-3H18v3h-5v-3h-1a5 5 0 0 1-5-5V10a6 6 0 0 1 6-6z',
    partes: (t, s) => `<path d="M13 4h22a6 6 0 0 1 6 6v4H7v-4a6 6 0 0 1 6-6z" fill="${s}"/>`
      + `<path d="M7 14h34" stroke="${t}" stroke-width="1.6"/><path d="M20 9.5h8" stroke="${t}" stroke-width="2.6"/>`
      + [11, 18, 25, 32].flatMap((x) => [18.5, 29].map((y) => `<rect x="${x}" y="${y}" width="5" height="7.5" rx="1.3" fill="${t}"/>`
        + `<circle cx="${x + 2.5}" cy="${y + 3.75}" r="1.25" fill="${s === 'none' ? '#ffffff' : '#7a2c02'}"/>`)).join(''),
  },
  // La caja de distribución: bisagras, bandeja y la fibra enrollada.
  caja: {
    cuerpo: 'M9 8h30a5 5 0 0 1 5 5v22a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5V13a5 5 0 0 1 5-5z',
    partes: (t, s) => `<path d="M9 8h30a5 5 0 0 1 5 5v3H4v-3a5 5 0 0 1 5-5z" fill="${s}"/><path d="M4 16h40" stroke="${t}" stroke-width="1.6"/>`
      + `<path d="M12 12h5M31 12h5" stroke="${t}" stroke-width="2.2"/>`
      + `<rect x="9" y="20.5" width="30" height="15" rx="7.5" stroke="${t}" stroke-width="1.8"/>`
      + `<rect x="13.5" y="24.5" width="21" height="7" rx="3.5" stroke="${t}" stroke-width="1.5"/><path d="M20 28h8" stroke="${t}" stroke-width="2.6"/>`,
  },
  // La botella: el domo, la abrazadera y los cables que entran por abajo.
  botella: {
    cuerpo: 'M24 3c6.6 0 11 4.8 11 11v15h2v6h-3v9h-4.5v-9h-3.25v9h-4.5v-9H18.5v9H14v-9h-3v-6h2V14C13 7.8 17.4 3 24 3z',
    partes: (t, s) => `<path d="M11 29h26v6H11z" fill="${s}"/><path d="M11 29h26M11 35h26" stroke="${t}" stroke-width="1.5"/>`
      + `<path d="M18 13v11M24 11v13M30 13v11" stroke="${t}" stroke-width="1.9"/>`,
  },
  // El nodo: un gabinete con sus equipos, los puertos y las luces.
  nodo: {
    cuerpo: 'M9 4h30a4 4 0 0 1 4 4v32a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4V8a4 4 0 0 1 4-4z',
    partes: (t) => [9, 20, 31].map((y) => `<rect x="9.5" y="${y}" width="29" height="8" rx="1.6" stroke="${t}" stroke-width="1.6"/>`
      + `<path d="M13.5 ${y + 4}h12" stroke="${t}" stroke-width="2.6" stroke-dasharray="1.8 1.6" stroke-linecap="butt"/>`
      + `<circle cx="30.5" cy="${y + 4}" r="1.5" fill="#4ade80"/><circle cx="34.5" cy="${y + 4}" r="1.5" fill="#fbbf24"/>`).join(''),
  },
  // El cliente: la casa, con su techo, la puerta y la ventana.
  cliente: {
    cuerpo: 'M24 4a20 20 0 1 1 0 40 20 20 0 0 1 0-40z',
    partes: (t, s, fondo) => `<path d="M10.5 24 24 12l13.5 12" stroke="${t}" stroke-width="3.2"/>`
      + `<path d="M14.5 24 24 15.800l9.5 8.200V35h-19z" fill="${t}"/><rect x="17.5" y="25.5" width="5" height="5" rx="0.8" fill="${fondo}"/>`
      + `<path d="M26 35v-8.5h5V35z" fill="${fondo}"/>`,
  },
};
const NITIDEZ = 4; // px de imagen por px de pantalla: de cerca el dibujo se agranda y no se tiene que ver borroso

function svgDetalle(tipo, variante) {
  const def = ELEMENTOS[tipo];
  const { cuerpo, partes } = DETALLES[tipo];
  const w = (def.tam + 4) * NITIDEZ;
  const proyectado = variante === 'proyectado';
  const relleno = proyectado ? '#ffffff' : variante === 'baja' ? GRIS_BAJA : def.color;
  const tinta = proyectado ? def.color : '#ffffff';
  const borde = proyectado
    ? `<path d="${cuerpo}" fill="#ffffff" stroke="${def.color}" stroke-width="2.4" stroke-dasharray="4 2.5"/>`
    : `<path d="${cuerpo}" fill="${relleno}" stroke="#ffffff" stroke-width="4"/><path d="${cuerpo}" fill="${relleno}"/>`;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${w}" viewBox="-1.5 -1.5 51 51" fill="none" stroke-linecap="round" stroke-linejoin="round">`
    + `<path d="${cuerpo}" stroke="rgba(0,0,0,0.38)" stroke-width="6"/>${borde}`
    + `${partes(tinta, proyectado ? 'none' : 'rgba(0,0,0,0.22)', relleno)}</svg>`;
}

async function cargarImagen(svg) {
  const img = new Image();
  img.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
  await img.decode();
  return img;
}

export const idIcono = (tipo, variante) => `red-${tipo}-${variante}`;

// Registra en el mapa dos íconos (de lejos y de cerca) por tipo y variante. Hay que esperarlo antes
// de agregar las capas que los usan.
export async function registrarIconos(map) {
  const pendientes = [];
  for (const tipo of Object.keys(ELEMENTOS)) {
    for (const variante of VARIANTES) {
      const id = idIcono(tipo, variante);
      pendientes.push(cargarImagen(svgMarcador(tipo, variante)).then((img) => [id, img, 2]));
      // Los que no tienen dibujo de cerca (poste, reserva) siguen con el simple.
      pendientes.push(cargarImagen(DETALLES[tipo] ? svgDetalle(tipo, variante) : svgMarcador(tipo, variante))
        .then((img) => [`${id}-detalle`, img, DETALLES[tipo] ? NITIDEZ : 2]));
    }
  }
  for (const [id, img, pixelRatio] of await Promise.all(pendientes)) {
    if (map.hasImage(id)) map.removeImage(id);
    map.addImage(id, img, { pixelRatio });
  }
}
