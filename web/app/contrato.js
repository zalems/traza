// Cargar en Wispro el cliente y el contrato de un interesado, desde su orden de instalación.
// El técnico revisa los datos y elige el plan; lo demás (IP, servidor, OLT) lo pone el servidor como en las otras altas.
import { ruta } from './agenda.js';

const $ = (id) => document.getElementById(id);
const CAMPOS = [['nombre', 'Nombre y apellido', { maxlength: '120', autocapitalize: 'words' }], ['documento', 'Documento', { inputmode: 'numeric', maxlength: '15' }],
  ['telefono', 'Celular, con código de área', { type: 'tel', maxlength: '30' }], ['calle', 'Calle', { maxlength: '120', autocapitalize: 'words' }],
  ['numero', 'Número', { maxlength: '20' }], ['ciudad', 'Ciudad', { maxlength: '80', autocapitalize: 'words' }]];

export function armarContrato({ pedir, el, alCargar }) {
  let cual = null; // { red, orden }
  let sabe = null; // lo que contestó el servidor
  let datos = null; // lo que se ve en el formulario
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
        el('div', { class: 'acciones' }, el('a', { class: 'primario', href: ruta('altas', sabe.contrato) }, 'Seguir con la ONT'))];
    }
    if (sabe.impide) return [el('p', { class: 'aviso' }, sabe.impide)];
    return parecidos ? decidir() : [formulario()];
  }

  function formulario() {
    const form = el('form', { id: 'form-contrato', autocomplete: 'off' }, el('p', { class: 'gris' }, 'Revisá los datos: se cargan en Wispro y con ellos se factura.'),
      ...CAMPOS.flatMap(([k, rotulo, props]) => {
        const campo = el('input', { id: `c-${k}`, autocomplete: 'off', ...props });
        campo.value = datos[k] ?? '';
        campo.disabled = ocupado;
        campo.addEventListener('input', () => { datos[k] = campo.value; });
        return [el('label', { for: `c-${k}`, class: 'rotulo' }, rotulo), campo];
      }));
    const plan = el('select', { id: 'c-plan' }, el('option', { value: '' }, 'Elegir…'), ...sabe.planes.map((p) => el('option', { value: p.id }, p.nombre)));
    plan.value = datos.plan ?? '';
    plan.disabled = ocupado;
    plan.addEventListener('change', () => { datos.plan = plan.value || null; });
    const enviar = el('button', { id: 'cargar-contrato', class: 'primario' }, 'Cargar en Wispro');
    enviar.disabled = ocupado;
    form.append(el('label', { for: 'c-plan', class: 'rotulo' }, 'Plan'), plan, el('div', { class: 'acciones' }, enviar));
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      const falta = CAMPOS.find(([k]) => !String(datos[k] ?? '').trim());
      if (falta || !datos.plan) {
        aviso = falta ? `Falta completar: ${falta[1]}.` : 'Elegí el plan.';
        dibujar();
        $(falta ? `c-${falta[0]}` : 'c-plan').focus();
      } else mandar({});
    });
    return form;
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
      const d = await pedir(`/api/tecnicos/contrato?red=${c.red}&orden=${encodeURIComponent(c.orden)}${refrescar ? '&refrescar=1' : ''}`);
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
        body: JSON.stringify({ red: c.red, orden: c.orden, ...datos, ...mas }) });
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
    cual = c;
    [sabe, datos, parecidos, avisos, aviso, ocupado] = [null, null, null, [], '', false];
    if (c) leer();
  };
}
