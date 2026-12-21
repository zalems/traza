// Buscador: acepta coordenadas ("-26.1849, -58.1731"), el nombre de algo de la
// red ("NAP-012", "pablo lezcano": se busca en lo ya cargado, y mientras se
// escribe ya se ven las coincidencias) o un texto que se consulta en Nominatim
// (OpenStreetMap). Nominatim: una búsqueda por envío, nunca mientras se escribe;
// es la condición de uso del servicio público.

const COORDS = /^\s*(-?\d{1,2}(?:\.\d+)?)\s*[,;\s]\s*(-?\d{1,3}(?:\.\d+)?)\s*$/;
const MIN_INTERVAL_MS = 1100;
const TECLEO_MS = 150;

export function setupSearch({ map, maplibregl, config, buscarEnRed = () => [], filtrarClientes = null }) {
  const form = document.getElementById('search');
  const input = document.getElementById('search-input');
  const results = document.getElementById('search-results');
  const geocoder = config.geocoder;

  if (!geocoder) input.placeholder = 'Coordenadas: -26.1849, -58.1731';

  let marker;
  let lastRequestAt = 0;
  let pending;

  // En el teléfono el buscador es un botón de la barra: se despliega sobre ella mientras se
  // escribe o hay resultados a la vista (la hoja de estilo usa la clase «abierto»).
  const plegar = () => {
    if (results.hidden && document.activeElement !== input) form.classList.remove('abierto');
  };

  const closeResults = () => {
    results.hidden = true;
    results.replaceChildren();
    plegar();
  };

  function goTo(lngLat, bounds) {
    marker?.remove();
    marker = new maplibregl.Marker({ color: '#e8590c' }).setLngLat(lngLat).addTo(map);
    if (bounds) map.fitBounds(bounds, { maxZoom: 17, padding: 60 });
    else map.flyTo({ center: lngLat, zoom: Math.max(map.getZoom(), 17) });
  }

  function showMessage(text) {
    const p = document.createElement('p');
    p.className = 'search-message';
    p.textContent = text;
    results.replaceChildren(p);
    results.hidden = false;
  }

  function showPlaces(places) {
    const list = document.createElement('ul');
    for (const place of places) {
      const item = document.createElement('li');
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = place.display_name;
      button.addEventListener('click', () => {
        const lngLat = [Number(place.lon), Number(place.lat)];
        const [south, north, west, east] = (place.boundingbox ?? []).map(Number);
        const bounds = Number.isFinite(south) ? [[west, south], [east, north]] : null;
        goTo(lngLat, bounds);
        closeResults();
        input.blur();
      });
      item.append(button);
      list.append(item);
    }
    const credit = document.createElement('p');
    credit.className = 'search-credit';
    credit.textContent = 'Búsqueda de Nominatim con datos de © OpenStreetMap';
    results.replaceChildren(list, credit);
    results.hidden = false;
  }

  // Coincidencias en la red, con la opción de seguir buscando el texto como lugar.
  function showNetwork(matches, query) {
    const list = document.createElement('ul');
    for (const match of matches) {
      const item = document.createElement('li');
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'search-red';
      const title = document.createElement('strong');
      title.textContent = match.titulo;
      const detail = document.createElement('small');
      detail.textContent = match.detalle;
      button.append(title, detail);
      button.addEventListener('click', () => {
        marker?.remove();
        closeResults();
        input.blur();
        match.ir();
      });
      item.append(button);
      list.append(item);
    }
    const children = [list];
    // Varios clientes (o uno): que el mapa muestre solo los que coinciden.
    if (filtrarClientes && matches.some((m) => m.cliente)) {
      const solo = document.createElement('button');
      solo.type = 'button';
      solo.className = 'search-more search-filtrar';
      solo.textContent = 'Mostrar en el mapa solo estos clientes';
      solo.addEventListener('click', () => {
        marker?.remove();
        closeResults();
        input.blur();
        filtrarClientes(query);
      });
      children.push(solo);
    }
    if (geocoder) {
      const more = document.createElement('button');
      more.type = 'button';
      more.className = 'search-more';
      more.textContent = `Buscar "${query}" como lugar`;
      more.addEventListener('click', () => searchAsPlace(query));
      children.push(more);
    }
    results.replaceChildren(...children);
    results.hidden = false;
  }

  async function searchAsPlace(query) {
    showMessage('Buscando…');
    try {
      const places = await searchPlaces(query);
      if (places.length === 0) showMessage(`No hay resultados para "${query}". Probá con la localidad y la provincia.`);
      else showPlaces(places);
    } catch (err) {
      if (err.name === 'AbortError') return;
      console.warn(err);
      showMessage('El buscador no respondió. Revisá la conexión y probá de nuevo.');
    }
  }

  async function searchPlaces(query) {
    const wait = lastRequestAt + MIN_INTERVAL_MS - Date.now();
    if (wait > 0) await new Promise((resolve) => setTimeout(resolve, wait));
    lastRequestAt = Date.now();

    pending?.abort();
    pending = new AbortController();
    const url = new URL(geocoder.url);
    url.search = new URLSearchParams({
      format: 'jsonv2',
      q: query,
      limit: '6',
      'accept-language': 'es',
      ...(geocoder.countryCodes ? { countrycodes: geocoder.countryCodes } : {}),
    });
    const res = await fetch(url, { signal: pending.signal, headers: { Accept: 'application/json' } });
    if (!res.ok) throw new Error(`El buscador respondió ${res.status}`);
    return res.json();
  }

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    clearTimeout(tecleo);
    const query = input.value.trim();
    if (!query) {
      // La lupa sin nada escrito: lleva al campo (y, en el teléfono, lo despliega).
      closeResults();
      input.focus();
      return;
    }

    const coords = query.match(COORDS);
    if (coords) {
      const lat = Number(coords[1]);
      const lng = Number(coords[2]);
      if (Math.abs(lat) > 90 || Math.abs(lng) > 180) return showMessage('Esas coordenadas están fuera de rango. El orden es latitud, longitud.');
      closeResults();
      return goTo([lng, lat]);
    }

    const matches = buscarEnRed(query);
    if (matches.length === 1 && matches[0].titulo.toLowerCase() === query.toLowerCase()) {
      closeResults();
      input.blur();
      marker?.remove();
      return matches[0].ir();
    }
    if (matches.length) return showNetwork(matches, query);

    if (!geocoder) return showMessage('No hay nada con ese nombre en la red. Las coordenadas van como latitud, longitud: -26.1849, -58.1731');
    return searchAsPlace(query);
  });

  // Mientras se escribe: lo que coincide en la red (nunca Nominatim; eso, con Enter).
  let tecleo = null;
  input.addEventListener('input', () => {
    clearTimeout(tecleo);
    tecleo = setTimeout(() => {
      const query = input.value.trim();
      if (query.length < 2 || COORDS.test(query)) {
        if (!results.hidden && !results.querySelector('.search-credit')) closeResults();
        return;
      }
      const matches = buscarEnRed(query);
      if (matches.length) showNetwork(matches, query);
      else showMessage(geocoder ? 'Nada con ese nombre en la red. Enter: buscarlo como lugar.' : 'Nada con ese nombre en la red.');
    }, TECLEO_MS);
  });

  input.addEventListener('focus', () => form.classList.add('abierto'));
  input.addEventListener('blur', () => setTimeout(plegar, 0));
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      closeResults();
      input.blur();
    }
  });
  input.addEventListener('search', () => {
    if (!input.value) {
      closeResults();
      marker?.remove();
    }
  });
  document.addEventListener('pointerdown', (event) => {
    if (!results.hidden && !form.contains(event.target)) closeResults();
  });
}
