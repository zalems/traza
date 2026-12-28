// Cambiar el WiFi de una ONT por el ACS. El cambio lo sigue el servidor; acá se muestra cómo va.
// La clave que se escribe no se guarda en el teléfono y la que tiene la ONT no llega hasta acá.
import { fecha } from './agenda.js';

const CADA_MS = 5000;
const BUSCA_MS = 20000; // mientras la ONT todavía no aparece en el ACS
const $ = (id) => document.getElementById(id);

export function armarWifi({ pedir, el }) {
  let cual = null; // { red, contrato }
  let wifi = null;
  let aviso = '';
  let ocupado = false;
  let reloj;
  let hecho = false; // se mandó un cambio desde esta pantalla

  const esta = (c) => cual !== null && c.red === cual.red && c.contrato === cual.contrato;
  const boton = (texto, props, alTocar) => {
    const b = el('button', { type: 'button', ...props }, texto);
    b.disabled = ocupado;
    b.addEventListener('click', alTocar);
    return b;
  };
  const tarjeta = (...hijos) => $('wifi').replaceChildren(el('div', { class: 'tarjeta' }, el('h3', {}, 'WiFi'), ...hijos,
    el('p', { id: 'aviso-wifi', class: 'gris', role: 'status' }, aviso)));
  const decir = (t) => {
    aviso = t;
    if ($('aviso-wifi')) $('aviso-wifi').textContent = t;
  };

  function dibujar() {
    if (!wifi) return tarjeta(!aviso && el('p', { class: 'gris' }, 'Buscando la ONT en el ACS…'), aviso && boton('Probar de nuevo', {}, leer));
    if (['sin_acs', 'sin_ont'].includes(wifi.estado)) return $('wifi').replaceChildren(); // no hay nada para hacer acá
    if (wifi.estado === 'no_esta') {
      return tarjeta(el('p', {}, `La ONT todavía no está en el ACS. En Wispro, abrí el contrato #${cual.contrato}, menú Herramientas, y asignale el WisproBOX.`),
        el('p', { class: 'gris' }, 'Aparece sola unos minutos después. Si no, reiniciá la ONT.'), el('div', { class: 'acciones' }, boton('Buscar de nuevo', {}, leer)));
    }
    const redes = el('dl', {}, ...wifi.redes.filter((r) => r.activa).flatMap((r) => [el('dt', {}, `${r.banda} GHz`), el('dd', {}, r.nombre)]));
    const { ont } = wifi;
    const como = ont.en_linea ? el('p', { class: ont.tomo_la_ip ? 'bien' : 'gris' }, ont.tomo_la_ip ? 'ONT en línea, ya tomó su IP.' : 'ONT en línea.')
      : el('p', { class: 'aviso' }, `La ONT no se comunica con el ACS${ont.visto ? ` desde ${fecha(ont.visto)}` : ''}. Si cambiás el WiFi ahora, el cambio puede quedar en espera hasta que vuelva.`);
    if (wifi.haciendo) return tarjeta(como, redes, el('p', { class: 'aviso' }, 'Cambiando el WiFi… Puede tardar un minuto y medio.'));
    return tarjeta(como, redes,
      hecho && wifi.confirmado && el('p', { class: 'aviso bueno' }, 'Listo, la ONT ya tiene el WiFi nuevo.'),
      hecho && wifi.falla && el('p', { class: 'aviso', role: 'alert' }, wifi.falla),
      ...formulario());
  }

  function formulario() {
    const principal = (banda) => wifi.redes.find((r) => r.principal && r.banda === banda);
    if (!wifi.redes.some((r) => r.principal)) return [el('p', { class: 'aviso' }, wifi.redes.length
      ? 'El ACS muestra apagado el WiFi de esta ONT.' : 'El ACS no informa el WiFi de esta ONT.')];
    const campo = (id, rotulo, props) => [el('label', { for: id, class: 'rotulo' }, rotulo),
      el('input', { id, autocomplete: 'off', autocapitalize: 'none', autocorrect: 'off', spellcheck: 'false', ...props })];
    const dos = Boolean(principal('2.4') && principal('5')) && !wifi.una_sola;
    // Se respeta cómo se llaman hoy: «Casa» y «Casa-5G» siguen siendo dos nombres.
    const [n2, n5] = [principal('2.4')?.nombre, principal('5')?.nombre];
    const sufijo = dos && n5 !== n2 && n5.startsWith(n2) ? n5.slice(n2.length) : '-5G';
    const aparte = el('input', { type: 'checkbox', id: 'wifi-aparte' });
    aparte.checked = dos && n5 !== n2;
    const form = el('form', { id: 'form-wifi', autocomplete: 'off' },
      ...campo('wifi-nombre', 'Nombre nuevo', { maxlength: '32' }),
      ...campo('wifi-clave', 'Clave nueva', { maxlength: '63' }),
      el('p', { class: 'gris' }, wifi.reglas),
      dos && el('label', { class: 'tilde' }, aparte, `Red de 5 GHz con otro nombre, terminado en «${sufijo}»`),
      el('p', { class: 'gris' }, 'Al cambiarlo se desconectan todos los equipos de la casa.'),
      el('div', { class: 'acciones' }, el('button', { id: 'cambiar-wifi', class: 'primario' }, 'Cambiar el WiFi')));
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      const nombre = $('wifi-nombre').value.trim();
      const clave = $('wifi-clave').value;
      const nombre5 = aparte.checked ? `${nombre}${sufijo}` : nombre;
      const largo = (t) => new TextEncoder().encode(t).length;
      if (!nombre) decir('Escribí el nombre del WiFi.');
      else if (largo(nombre5) > 32) decir('El nombre es demasiado largo.');
      else if (!/^[ -~]{8,63}$/.test(clave)) decir('La clave lleva de 8 a 63 letras, números o signos, sin acentos ni eñes.');
      else mandar({ nombre, clave, ...(nombre5 !== nombre && { nombre5 }) });
    });
    return [form];
  }

  async function leer() {
    clearTimeout(reloj);
    const c = cual;
    try {
      const d = await pedir(`/api/tecnicos/wifi?red=${c.red}&contrato=${c.contrato}`);
      if (!esta(c)) return;
      wifi = d;
      aviso = '';
    } catch (err) {
      if (!esta(c)) return;
      aviso = err.message;
    }
    dibujar();
    clearTimeout(reloj);
    // Con el formulario a la vista no se relee: no se pisa lo que se está escribiendo.
    if (wifi?.haciendo) reloj = setTimeout(leer, CADA_MS);
    else if (wifi?.estado === 'no_esta') reloj = setTimeout(leer, BUSCA_MS);
  }

  async function mandar(datos) {
    const c = cual;
    ocupado = true;
    $('cambiar-wifi').disabled = true;
    decir('Mandando el cambio…');
    try {
      await pedir('/api/tecnicos/wifi', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ red: c.red, contrato: c.contrato, ...datos }) });
      if (!esta(c)) return;
      hecho = true;
      ocupado = false;
      await leer();
    } catch (err) {
      if (!esta(c)) return;
      ocupado = false;
      if ($('cambiar-wifi')) $('cambiar-wifi').disabled = false;
      decir(err.message);
    }
  }

  // La ONT que se ve (o null). Con la misma no toca nada, salvo que se pida refrescar.
  return function mostrar(c, refrescar = false) {
    $('wifi').hidden = !c;
    if (c && esta(c)) {
      if (refrescar && !ocupado) leer();
      return;
    }
    clearTimeout(reloj);
    cual = c;
    [wifi, aviso, ocupado, hecho] = [null, '', false, false];
    $('wifi').replaceChildren();
    if (!c) return;
    dibujar();
    leer();
  };
}
