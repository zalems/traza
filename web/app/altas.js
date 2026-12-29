// Dar un alta: elegir la ONT y seguir cómo el servidor la autoriza, espera la MAC y actualiza el MikroTik.
// Lo hace el servidor, no el teléfono: si la app se cierra, sigue igual, y al volver se ve por dónde va.
import { pasosAlta } from './agenda.js';

const CADA_MS = 5000;
const IP_MS = 20000; // mientras la ONT no toma su IP
const $ = (id) => document.getElementById(id);
const SENAL = { hecho: '✓', haciendo: '…', sigue: '→', falta: '' };
const DICE = { hecho: 'hecho', haciendo: 'en curso', sigue: 'sigue este', falta: 'pendiente' };

export function armarAlta({ pedir, el, fichaCliente, alCambiar, alVer }) {
  let cual = null; // { red, contrato }
  let alta = null;
  let onts = null; // null: sin buscar
  let elegida = null;
  let mac = '';
  let ocupado = false;
  let aviso = '';
  let reloj;

  const esta = (c) => cual !== null && c.red === cual.red && c.contrato === cual.contrato;
  const consulta = (c) => `red=${c.red}&contrato=${c.contrato}`;
  const boton = (texto, props, alTocar) => {
    const b = el('button', { type: 'button', ...props }, texto);
    b.disabled = ocupado;
    b.addEventListener('click', alTocar);
    return b;
  };

  // Lo que se está escribiendo o eligiendo no se pierde al volver a dibujar.
  function dibujar() {
    const foco = document.activeElement?.id;
    const nap = $('nap')?.value;
    $('alta').replaceChildren(...(alta ? contenido() : [el('p', { class: aviso ? 'aviso' : 'vacio', role: 'status' }, aviso || 'Leyendo Wispro…')]).filter(Boolean));
    if (nap && $('nap')) $('nap').value = nap;
    if (foco && $(foco) && $('alta').contains($(foco))) $(foco).focus();
  }

  function contenido() {
    const quieta = !alta.haciendo;
    return [fichaCliente(alta.cliente),
      el('div', { class: 'tarjeta' },
        el('h3', {}, 'Alta'),
        el('ol', {}, ...pasosAlta(alta).map((p) => el('li', { 'data-estado': p.estado }, el('span', { class: 'marca', 'aria-hidden': 'true' }, SENAL[p.estado]),
          el('div', {}, el('strong', {}, p.titulo), el('span', { class: 'oculto' }, `, ${DICE[p.estado]}`), p.detalle && el('p', { class: 'gris' }, p.detalle))))),
        quieta && alta.falla && el('p', { class: 'aviso', role: 'alert' }, alta.falla),
        alta.haciendo && el('p', { class: 'gris' }, 'Podés cerrar la app: el alta sigue en el servidor.'),
        ...(quieta ? loQueSigue() : []),
        el('p', { id: 'aviso-alta', class: 'gris', role: 'status' }, aviso)),
      cajaNap()];
  }

  function loQueSigue() {
    if (alta.paso === 'datos') return [el('p', { class: 'gris' }, 'Completá el contrato en Wispro y tocá «Actualizar».')];
    if (alta.paso === 'listo' && alta.tomo_la_ip) return [el('p', { class: 'aviso bueno' }, 'Listo: la ONT ya tomó su IP. Comprobá que navega.')];
    if (alta.paso === 'listo') return [el('p', { class: 'aviso bueno' }, 'Listo. Ahora comprobá que la ONT navega: puede tardar hasta diez minutos en tomar la IP. Si no toma, reiniciala.')];
    if (alta.paso === 'ont') {
      return [onts && !onts.length && el('p', { class: 'aviso' }, 'La OLT no ve ninguna ONT sin autorizar. Fijate que esté prendida y con la fibra conectada, y buscá de nuevo.'),
        onts?.length > 0 && el('fieldset', {}, el('legend', {}, '¿Cuál es? Mirá la serie en la etiqueta'), ...onts.map((o) => {
          const r = el('input', { type: 'radio', name: 'ont', value: o.serie });
          r.checked = elegida?.serie === o.serie;
          r.disabled = ocupado;
          r.addEventListener('change', () => { elegida = o; dibujar(); });
          return el('label', {}, r, el('span', {}, o.serie, el('span', { class: 'gris' }, ` · PON ${o.interfaz}`)));
        })),
        el('div', { class: 'acciones' }, boton(onts ? 'Buscar de nuevo' : 'Buscar la ONT', { class: onts ? null : 'primario' }, buscar),
          elegida && boton('Dar el alta', { id: 'seguir', class: 'primario' }, () => seguir({ serie: elegida.serie, interfaz: elegida.interfaz })))].filter(Boolean);
    }
    if (alta.paso === 'mac') {
      const campo = el('input', { id: 'mac', autocomplete: 'off', autocapitalize: 'characters', spellcheck: 'false', placeholder: 'Vacía: se lee sola' });
      campo.value = mac;
      campo.addEventListener('input', () => { mac = campo.value; });
      const otro = alta.mac_en;
      if (otro?.se_puede) {
        return [el('p', {}, `Esta ONT ya se usó: su MAC quedó en el contrato #${otro.contrato}, de ${otro.nombre || 'un cliente sin nombre'} (${otro.estado}). Para usarla acá hay que sacarla de ahí.`),
          otro.estado === 'activo' && el('p', { class: 'aviso' }, 'Ese contrato está activo: antes de seguir, fijate que ese cliente ya no use esta ONT.'),
          el('div', { class: 'acciones' }, boton(`Sacarla del #${otro.contrato} y seguir`, { id: 'sacar-mac', class: 'primario' }, () => seguir({ sacar_de: otro.contrato, ...(mac.trim() && { mac: mac.trim() }) })),
            boton('Probar de nuevo', {}, () => seguir({})))].filter(Boolean);
      }
      return [el('label', { for: 'mac', class: 'rotulo' }, 'MAC de la WAN, solo si hace falta cargarla a mano'), campo,
        el('div', { class: 'acciones' }, boton('Seguir', { id: 'seguir', class: 'primario' }, () => {
          if (mac.trim() && mac.replace(/[\s:.-]/g, '').length !== 12) {
            aviso = 'La MAC son 12 letras o números, como 48:27:C5:D3:6F:E8.';
            dibujar();
          } else seguir(mac.trim() ? { mac: mac.trim() } : {});
        }))];
    }
    return [el('div', { class: 'acciones' }, boton('Seguir', { id: 'seguir', class: 'primario' }, () => seguir({})))];
  }

  function cajaNap() {
    if (alta.nap) return el('div', { class: 'tarjeta' }, el('p', {}, `Caja NAP: ${alta.nap}`));
    if (!alta.naps.length) return null;
    return el('div', { class: 'tarjeta' }, el('label', { for: 'nap', class: 'rotulo' }, 'Caja NAP (las más cercanas)'),
      el('select', { id: 'nap' }, el('option', { value: '' }, 'Elegir…'), ...alta.naps.map((n) => el('option', { value: n.id }, `${n.nombre} · a ${n.metros} m`))),
      el('div', { class: 'acciones' }, boton('Guardar la caja', { id: 'guardar-nap' }, () => {
        const nap = $('nap').value;
        if (nap) mandar('/api/tecnicos/alta/nap', { nap }, 'Guardando…', 'Caja NAP guardada en Wispro.');
      })));
  }

  async function leer() {
    clearTimeout(reloj);
    const c = cual;
    const antes = alta?.paso;
    try {
      const d = await pedir(`/api/tecnicos/alta?${consulta(c)}`);
      if (!esta(c)) return;
      alta = d;
      if (antes && antes !== d.paso) alCambiar();
      alVer(c.contrato, d.paso);
    } catch (err) {
      if (!esta(c)) return;
      aviso = err.message;
    }
    dibujar();
    clearTimeout(reloj);
    if (alta?.haciendo) reloj = setTimeout(leer, CADA_MS);
    else if (alta?.paso === 'listo' && alta.tomo_la_ip === false) reloj = setTimeout(leer, IP_MS);
  }

  async function buscar() {
    const c = cual;
    ocupado = true;
    aviso = 'Buscando en la OLT… puede tardar un minuto.';
    dibujar();
    try {
      const d = await pedir(`/api/tecnicos/alta/onts?${consulta(c)}`);
      if (!esta(c)) return;
      onts = d.onts;
      if (!onts.some((o) => o.serie === elegida?.serie && o.interfaz === elegida?.interfaz)) elegida = null;
      aviso = '';
    } catch (err) {
      if (esta(c)) aviso = err.message;
    } finally {
      if (esta(c)) {
        ocupado = false;
        dibujar();
      }
    }
  }

  async function mandar(ruta, datos, diciendo, listo) {
    const c = cual;
    ocupado = true;
    aviso = diciendo;
    dibujar();
    try {
      await pedir(ruta, { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ red: c.red, contrato: c.contrato, ...datos }) });
      if (esta(c)) aviso = listo;
    } catch (err) {
      if (esta(c)) aviso = err.message;
    }
    if (!esta(c)) return;
    ocupado = false;
    await leer();
  }
  const seguir = (datos) => mandar('/api/tecnicos/alta', datos, 'Empezando…', '');

  document.addEventListener('visibilitychange', () => { if (cual && !ocupado && document.visibilityState === 'visible') leer(); });

  // El alta que se ve (o null); con refrescar, la vuelve a leer.
  return function mostrar(c, refrescar = false) {
    $('alta').hidden = !c;
    if (c && esta(c)) {
      if (refrescar && !ocupado) leer();
      return;
    }
    clearTimeout(reloj);
    cual = c;
    [alta, onts, elegida, mac, ocupado, aviso] = [null, null, null, '', false, ''];
    if (!c) return;
    dibujar();
    leer();
  };
}
