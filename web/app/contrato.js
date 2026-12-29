// Cargar en Wispro el cliente y el contrato: de un interesado, desde su orden de instalación, o de un alta desde cero (sin orden).
// El técnico revisa los datos y elige el plan; lo demás (IP, servidor, OLT) lo pone el servidor como en las otras altas.
import { ruta } from './agenda.js';
import config from '../js/config.js';

const $ = (id) => document.getElementById(id);
const CAMPOS = [['nombre', 'Nombre y apellido, o razón social', { maxlength: '120', autocapitalize: 'words' }], ['documento', 'DNI (empresas: CUIT)', { inputmode: 'numeric', maxlength: '15' }],
  ['telefono', 'Celular, con código de área', { type: 'tel', maxlength: '30' }], ['correo', 'Correo (puede faltar)', { type: 'email', maxlength: '120' }],
  ['cuit', 'CUIT para la factura (puede faltar)', { inputmode: 'numeric', maxlength: '15' }], ['calle', 'Calle', { maxlength: '120', autocapitalize: 'words' }],
  ['numero', 'Número', { maxlength: '20' }], ['ciudad', 'Ciudad', { maxlength: '80', autocapitalize: 'words' }]];
const PUEDE_FALTAR = ['correo', 'cuit'];
// Los datos de facturación. Si hay una sola opción no se pregunta: va la que tienen todos. Las opciones son las que ya usa Wispro, con su nombre en castellano si se conoce.
const FACTURA = [['persona', 'Tipo de persona'], ['iva', 'Condición de IVA']];
const EN_CASTELLANO = { physical: 'Persona física', natural: 'Persona física', legal: 'Persona jurídica', juridical: 'Persona jurídica',
  final_consumer: 'Consumidor final', registered: 'Responsable inscripto', responsable_inscripto: 'Responsable inscripto', monotributo: 'Monotributo',
  monotax: 'Monotributo', exempt: 'Exento', fantasy: 'Fantasía', other: 'Otro' };
export const opcion = (v) => EN_CASTELLANO[v] ?? String(v).replaceAll('_', ' ').replace(/^./, (l) => l.toUpperCase());

const dondeEstoy = () => new Promise((bien, mal) => {
  if (!navigator.geolocation) mal(new Error('Este teléfono no da la ubicación.'));
  else navigator.geolocation.getCurrentPosition((p) => bien({ latitud: p.coords.latitude, longitud: p.coords.longitude, dice: `Tu ubicación, con un error de ${Math.round(p.coords.accuracy)} m.` }),
    (e) => mal(new Error(e.code === 1 ? 'La app no tiene permiso para ver la ubicación: dáselo en los ajustes del teléfono.' : 'El teléfono no pudo dar la ubicación. Probá al aire libre.')),
    { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 });
});
async function porDireccion({ calle, numero, ciudad }) {
  const url = new URL(config.geocoder.url);
  url.search = new URLSearchParams({ format: 'jsonv2', q: `${calle} ${numero}, ${ciudad}`, limit: '1', 'accept-language': 'es', countrycodes: 'ar' });
  const r = await fetch(url, { signal: AbortSignal.timeout(15000) }).then((x) => (x.ok ? x.json() : null)).catch(() => null);
  if (!r) throw new Error('El buscador de direcciones no contestó.');
  if (!r.length) throw new Error('No encontré esa dirección: usá tu ubicación en el domicilio.');
  return { latitud: Number(r[0].lat), longitud: Number(r[0].lon), dice: `Encontré: ${r[0].display_name}. Puede ser aproximada: miralo en el mapa.` };
}

export function armarContrato({ pedir, el, alCargar }) {
  let cual = null; // { red, orden }: sin orden, un alta desde cero
  let sabe = null; // lo que contestó el servidor
  let datos = null; // lo que se ve en el formulario
  let lugar = null; // { latitud, longitud, dice } de un alta desde cero
  let parecidos = null;
  let avisos = [];
  let aviso = '';
  let ocupado = false;

  const esta = (c) => cual !== null && c.red === cual.red && c.orden === cual.orden;
  const boton = (texto, props, alTocar) => {
    const b = el('button', { type: 'button', ...props }, texto);
    b.disabled = ocupado;
    if (alTocar) b.addEventListener('click', alTocar);
    return b;
  };

  function dibujar() {
    $('nuevo').replaceChildren(el('div', { class: 'tarjeta' }, el('h3', {}, 'Cliente y contrato'), ...contenido().filter(Boolean),
      el('p', { id: 'aviso-nuevo', class: aviso && !ocupado ? 'aviso' : 'gris', role: 'status' }, aviso)));
  }

  function contenido() {
    if (!sabe) return [!aviso && el('p', { class: 'gris' }, 'Leyendo Wispro…'), aviso && el('div', { class: 'acciones' }, boton('Probar de nuevo', {}, () => leer(true)))];
    if (sabe.contrato) {
      return [el('p', { class: 'aviso bueno' }, `Listo: es el contrato #${sabe.contrato}.`), ...avisos.map((t) => el('p', { class: 'aviso', role: 'alert' }, t)),
        el('div', { class: 'acciones' }, el('a', { class: 'primario', href: ruta('altas', sabe.contrato) }, 'Seguir con la ONT y el WiFi'))];
    }
    if (sabe.impide) return [el('p', { class: 'aviso' }, sabe.impide)];
    return parecidos ? decidir() : [formulario()];
  }

  function formulario() {
    const form = el('form', { id: 'form-contrato', autocomplete: 'off' }, el('p', { class: 'gris' }, cual.orden === null ? 'Se cargan en Wispro y con ellos se factura.' : 'Revisá los datos: se cargan en Wispro y con ellos se factura.'),
      ...CAMPOS.flatMap(([k, rotulo, props]) => {
        const campo = el('input', { id: `c-${k}`, autocomplete: 'off', ...props });
        campo.value = datos[k] ?? '';
        campo.disabled = ocupado;
        campo.addEventListener('input', () => { datos[k] = campo.value; });
        return [el('label', { for: `c-${k}`, class: 'rotulo' }, rotulo), campo];
      }));
    for (const [k, rotulo] of FACTURA) {
      if (!(sabe.opciones?.[k]?.length > 1)) continue;
      const lista = el('select', { id: `c-${k}` }, el('option', { value: '' }, 'Elegir…'), ...sabe.opciones[k].map((v) => el('option', { value: v }, opcion(v))));
      lista.value = datos[k] ?? '';
      lista.disabled = ocupado;
      lista.addEventListener('change', () => { datos[k] = lista.value || null; });
      form.append(el('label', { for: `c-${k}`, class: 'rotulo' }, rotulo), lista);
    }
    if (cual.orden === null) form.append(...ubicar());
    const plan = el('select', { id: 'c-plan' }, el('option', { value: '' }, 'Elegir…'), ...sabe.planes.map((p) => el('option', { value: p.id }, p.nombre)));
    plan.value = datos.plan ?? '';
    plan.disabled = ocupado;
    plan.addEventListener('change', () => { datos.plan = plan.value || null; });
    const enviar = el('button', { id: 'cargar-contrato', class: 'primario' }, 'Cargar en Wispro');
    enviar.disabled = ocupado;
    form.append(el('label', { for: 'c-plan', class: 'rotulo' }, 'Plan'), plan, el('div', { class: 'acciones' }, enviar));
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      const falta = [...CAMPOS.filter(([k]) => !PUEDE_FALTAR.includes(k)), ...FACTURA.filter(([k]) => sabe.opciones?.[k]?.length)].find(([k]) => !String(datos[k] ?? '').trim());
      const sinLugar = cual.orden === null && !lugar;
      if (falta || sinLugar || !datos.plan) {
        aviso = falta ? `Falta completar: ${falta[1]}.` : sinLugar ? 'Falta la ubicación del domicilio.' : 'Elegí el plan.';
        dibujar();
        $(falta ? `c-${falta[0]}` : sinLugar ? 'c-aca' : 'c-plan').focus();
      } else mandar({});
    });
    return form;
  }

  // Dónde queda el domicilio: Wispro lo pide para el contrato, y con eso se elige la caja NAP.
  function ubicar() {
    const buscar = async (como) => {
      const c = cual;
      ocupado = true;
      aviso = 'Buscando la ubicación…';
      dibujar();
      try {
        const hallado = await como();
        if (!esta(c)) return;
        lugar = hallado;
        aviso = '';
      } catch (err) {
        if (!esta(c)) return;
        aviso = err.message;
      }
      ocupado = false;
      dibujar();
    };
    const mapa = lugar && `https://www.google.com/maps/search/?api=1&query=${lugar.latitud},${lugar.longitud}`;
    return [el('p', { class: 'rotulo' }, 'Ubicación del domicilio'), el('p', { id: 'c-lugar', class: 'gris' }, lugar ? lugar.dice : 'Todavía sin marcar.'),
      el('div', { class: 'acciones' }, boton('Estoy en el domicilio', { id: 'c-aca' }, () => buscar(dondeEstoy)),
        boton('Buscar por la dirección', { id: 'c-buscar' }, () => {
          if (['calle', 'numero', 'ciudad'].every((k) => String(datos[k] ?? '').trim())) buscar(() => porDireccion(datos));
          else { aviso = 'Escribí la calle, el número y la ciudad.'; dibujar(); }
        }), mapa && el('a', { href: mapa, target: '_blank', rel: 'noopener' }, 'Ver en el mapa'))];
  }

  // Alguien con ese documento, nombre o teléfono ya es cliente: se elige, para no cargarlo dos veces.
  function decidir() {
    return [el('p', { class: 'aviso' }, 'En Wispro ya hay alguien parecido. ¿Es la misma persona?'),
      ...parecidos.map((p) => el('div', { class: 'parecido' }, el('strong', {}, p.nombre),
        el('p', { class: 'gris' }, `Mismo ${p.por}${p.contratos.length ? `, contrato ${p.contratos.map((n) => `#${n}`).join(', ')}` : ', sin contratos'}`),
        el('div', { class: 'acciones' }, boton('Sí, usar ese cliente', { 'data-cliente': p.id }, () => mandar({ cliente: p.id }))))),
      el('div', { class: 'acciones' }, boton('Corregir los datos', {}, () => { parecidos = null; aviso = ''; dibujar(); }),
        !parecidos.some((p) => p.por === 'documento') && boton('Es otra persona', { id: 'es-otra' }, () => mandar({ cliente: 'nuevo' })))];
  }

  async function leer(refrescar = false) {
    const c = cual;
    aviso = '';
    dibujar();
    try {
      const d = await pedir(`/api/tecnicos/contrato?red=${c.red}${c.orden === null ? '&nueva=1' : `&orden=${encodeURIComponent(c.orden)}`}${refrescar ? '&refrescar=1' : ''}`);
      if (!esta(c)) return;
      sabe = d;
      datos ??= d.datos && { ...d.datos }; // lo que ya se escribió no se pisa
    } catch (err) {
      if (!esta(c)) return;
      aviso = err.message;
    }
    dibujar();
  }

  async function mandar(mas) {
    const c = cual;
    ocupado = true;
    aviso = 'Cargando en Wispro… puede tardar un minuto.';
    dibujar();
    try {
      const d = await pedir('/api/tecnicos/contrato', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ red: c.red, ...(c.orden === null ? { nueva: true, latitud: lugar.latitud, longitud: lugar.longitud } : { orden: c.orden }), ...datos, ...mas }) });
      if (d.contrato) alCargar();
      if (!esta(c)) return;
      if (d.contrato) [sabe, avisos, parecidos] = [{ ...sabe, contrato: d.contrato }, d.avisos, null];
      else parecidos = d.parecidos;
      aviso = '';
    } catch (err) {
      if (!esta(c)) return;
      aviso = err.message;
    }
    ocupado = false;
    dibujar();
  }

  // La orden que se está cargando (o null).
  return function mostrar(c, refrescar = false) {
    $('nuevo').hidden = !c;
    if (c && esta(c)) {
      if (refrescar && !ocupado) leer(true);
      return;
    }
    if (!c && cual?.orden === null && !sabe?.contrato) return; // un alta a medio escribir espera, aunque se mire otra cosa
    cual = c;
    [sabe, datos, lugar, parecidos, avisos, aviso, ocupado] = [null, null, null, null, [], '', false];
    if (c) leer();
  };
}
