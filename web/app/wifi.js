// Cambiar el WiFi de una ONT por el ACS. El cambio lo sigue el servidor; acá se muestra cómo va.
// Si la ONT todavía no está en el ACS se deja cargado, y el servidor lo pone cuando aparece.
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
  let escrito = {}; // lo que se va escribiendo
  let corrigiendo = false; // se vuelve a escribir lo que quedó en espera
  let hecho = false; // se mandó un cambio desde esta pantalla

  const esta = (c) => cual !== null && c.red === cual.red && c.contrato === cual.contrato && c.alta === cual.alta;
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
    const foco = document.activeElement?.id;
    pintar();
    if (foco && $(foco) && $('wifi').contains($(foco))) $(foco).focus();
  }

  function pintar() {
    if (!wifi) return tarjeta(!aviso && el('p', { class: 'gris' }, 'Buscando la ONT en el ACS…'), aviso && boton('Probar de nuevo', {}, leer));
    if (wifi.estado === 'sin_acs' || (wifi.estado === 'sin_ont' && !cual.alta)) return $('wifi').replaceChildren(); // no hay nada para hacer acá
    if (wifi.estado !== 'listo') {
      const aMano = `En Wispro, abrí el contrato #${cual.contrato}, menú Herramientas, y asignale el WisproBOX.`;
      const falta = wifi.estado === 'no_esta' && (wifi.pedido ? [el('p', { class: 'aviso' }, 'La ONT todavía no está en el ACS. El alta ya lo pidió: puede tardar unos minutos, y acá se ve.'),
        el('p', { class: 'gris' }, `Si en diez minutos no aparece, reiniciá la ONT. Si sigue igual: ${aMano}`)] : [el('p', { class: 'aviso' }, `La ONT todavía no está en el ACS. ${aMano}`),
        el('p', { class: 'gris' }, 'Aparece sola unos minutos después, y acá se ve. Si no, reiniciá la ONT.')]);
      return tarjeta(...(falta || []), comoSalio(), ...(wifi.espera && !corrigiendo ? cargado()
        : [el('p', {}, 'Dejá cargado el WiFi: se pone solo cuando la ONT aparezca en el ACS.'), ...formulario(true)]));
    }
    const redes = el('dl', {}, ...wifi.redes.filter((r) => r.activa).flatMap((r) => [el('dt', {}, `${r.banda} GHz`), el('dd', {}, r.nombre)]));
    const { ont } = wifi;
    const como = ont.en_linea ? el('p', { class: ont.tomo_la_ip ? 'bien' : 'gris' }, ont.tomo_la_ip ? 'La ONT está en el ACS, en línea, y ya tomó su IP.' : 'La ONT está en el ACS, en línea.')
      : el('p', { class: 'aviso' }, `La ONT no se comunica con el ACS${ont.visto ? ` desde ${fecha(ont.visto)}` : ''}. Si cambiás el WiFi ahora, el cambio puede quedar en espera hasta que vuelva.`);
    if (wifi.haciendo) return tarjeta(como, redes, el('p', { class: 'aviso' }, 'Cambiando el WiFi… Puede tardar un minuto y medio.'));
    if (wifi.espera) return tarjeta(como, redes, el('p', { class: 'aviso' }, `El WiFi «${wifi.espera.nombre}» está cargado: se pone solo ${ont.en_linea ? 'en un momento' : 'cuando la ONT vuelva a comunicarse'}.`),
      el('div', { class: 'acciones' }, boton('No ponerlo', { id: 'cancelar-wifi' }, () => mandar({ cancelar: true }))));
    return tarjeta(como, redes,
      hecho && wifi.confirmado && el('p', { class: 'aviso bueno' }, 'Listo, la ONT ya tiene el WiFi nuevo.'),
      hecho && wifi.falla && el('p', { class: 'aviso', role: 'alert' }, wifi.falla),
      wifi.solo && !hecho && comoSalio(),
      ...formulario(false));
  }

  // El mismo formulario para cambiarlo ahora o dejarlo cargado. Lo escrito no se pierde al volver a dibujar.
  function formulario(espera) {
    const principal = (banda) => wifi.redes.find((r) => r.principal && r.banda === banda);
    if (!espera && !wifi.redes.some((r) => r.principal)) return [el('p', { class: 'aviso' }, wifi.redes.length
      ? 'El ACS muestra apagado el WiFi de esta ONT.' : 'El ACS no informa el WiFi de esta ONT.')];
    const campo = (id, rotulo, clave, props) => {
      const c = el('input', { id, autocomplete: 'off', autocapitalize: 'none', autocorrect: 'off', spellcheck: 'false', ...props });
      c.value = escrito[clave] ?? '';
      c.addEventListener('input', () => { escrito[clave] = c.value; });
      return [el('label', { for: id, class: 'rotulo' }, rotulo), c];
    };
    const dos = espera || (Boolean(principal('2.4') && principal('5')) && !wifi.una_sola);
    // Se respeta cómo se llaman hoy: «Casa» y «Casa-5G» siguen siendo dos nombres.
    const [n2, n5] = [principal('2.4')?.nombre, principal('5')?.nombre];
    const sufijo = !espera && dos && n5 !== n2 && n5.startsWith(n2) ? n5.slice(n2.length) : '-5G';
    const aparte = el('input', { type: 'checkbox', id: 'wifi-aparte' });
    aparte.checked = escrito.aparte ?? (!espera && dos && n5 !== n2);
    aparte.addEventListener('change', () => { escrito.aparte = aparte.checked; });
    const enviar = el('button', { id: 'cambiar-wifi', class: 'primario' }, espera ? 'Dejar cargado' : 'Cambiar el WiFi');
    enviar.disabled = ocupado;
    const form = el('form', { id: 'form-wifi', autocomplete: 'off' },
      ...campo('wifi-nombre', 'Nombre nuevo', 'nombre', { maxlength: '32' }),
      ...campo('wifi-clave', 'Clave nueva', 'clave', { maxlength: '63' }),
      el('p', { class: 'gris' }, wifi.reglas),
      dos && el('label', { class: 'tilde' }, aparte, `Red de 5 GHz con otro nombre, terminado en «${sufijo}»`),
      !espera && el('p', { class: 'gris' }, 'Al cambiarlo se desconectan todos los equipos de la casa.'),
      el('div', { class: 'acciones' }, enviar, corrigiendo && boton('Volver', {}, () => { corrigiendo = false; decir(''); dibujar(); })));
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      const nombre = $('wifi-nombre').value.trim();
      const clave = $('wifi-clave').value;
      const nombre5 = dos && aparte.checked ? `${nombre}${sufijo}` : nombre;
      const largo = (t) => new TextEncoder().encode(t).length;
      if (!nombre) decir('Escribí el nombre del WiFi.');
      else if (largo(nombre5) > 32) decir('El nombre es demasiado largo.');
      else if (!/^[ -~]{8,63}$/.test(clave)) decir('La clave lleva de 8 a 63 letras, números o signos, sin acentos ni eñes.');
      else mandar({ nombre, clave, ...(nombre5 !== nombre && { nombre5 }) });
    });
    return [form];
  }

  // Lo que quedó cargado para cuando la ONT aparezca.
  const cargado = () => [el('p', { class: 'aviso bueno' }, `El WiFi «${wifi.espera.nombre}» quedó cargado. Se pone solo cuando la ONT aparezca en el ACS: podés cerrar la app.`),
    el('div', { class: 'acciones' }, boton('Corregirlo', {}, () => { corrigiendo = true; escrito = { nombre: wifi.espera.nombre, aparte: wifi.espera.nombre5 !== wifi.espera.nombre }; dibujar(); }),
      boton('No ponerlo', { id: 'cancelar-wifi' }, () => mandar({ cancelar: true })))];
  const comoSalio = () => wifi.solo && el('p', { class: wifi.solo.confirmado ? 'aviso bueno' : 'aviso' }, wifi.solo.confirmado
    ? `El WiFi «${wifi.solo.nombre}» se puso solo (${fecha(new Date(wifi.solo.cuando * 1000).toISOString())}).` : `El WiFi «${wifi.solo.nombre}» que quedó cargado: ${wifi.solo.falla}`);

  async function leer() {
    clearTimeout(reloj);
    const c = cual;
    let igual = false;
    try {
      const d = await pedir(`/api/tecnicos/wifi?red=${c.red}&contrato=${c.contrato}`);
      if (!esta(c)) return;
      igual = JSON.stringify(d) === JSON.stringify(wifi) && !aviso;
      wifi = d;
      if (!igual) aviso = '';
      if (!d.espera) corrigiendo = false;
    } catch (err) {
      if (!esta(c)) return;
      igual = wifi !== null; // una búsqueda que falla no borra lo que se ve
      aviso = err.message;
      if (igual) decir(aviso);
    }
    if (!igual) dibujar();
    clearTimeout(reloj);
    if (wifi?.haciendo) reloj = setTimeout(leer, CADA_MS);
    else if (wifi?.espera || (wifi && ['no_esta', 'sin_ont'].includes(wifi.estado))) reloj = setTimeout(leer, BUSCA_MS);
  }

  async function mandar(datos) {
    const c = cual;
    ocupado = true;
    for (const b of $('wifi').querySelectorAll('button')) b.disabled = true;
    decir('Mandando…');
    try {
      await pedir('/api/tecnicos/wifi', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ red: c.red, contrato: c.contrato, ...datos }) });
      if (!esta(c)) return;
      hecho = !datos.cancelar;
      ocupado = false;
      [escrito, corrigiendo, wifi] = [{}, false, null];
      decir('');
      await leer();
    } catch (err) {
      if (!esta(c)) return;
      ocupado = false;
      for (const b of $('wifi').querySelectorAll('button')) b.disabled = false;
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
    [wifi, aviso, ocupado, hecho, escrito, corrigiendo] = [null, '', false, false, {}, false];
    $('wifi').replaceChildren();
    if (!c) return;
    dibujar();
    leer();
  };
}
