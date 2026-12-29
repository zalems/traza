// Completar una orden o un reclamo: notas, imágenes y cierre. Vive fuera de la lista, que se vuelve a dibujar
// cada minuto: así no se corta lo que se está escribiendo. El borrador queda en el teléfono.
import { fecha, medidas } from './agenda.js';

const LADO = 1600;
const PESO = 950000; // el servidor acepta hasta 1.000.000
const $ = (id) => document.getElementById(id);

// Achica una imagen y la pasa a JPEG; de paso se van los datos de la cámara (dónde y cuándo se sacó).
async function achicar(archivo) {
  const img = await createImageBitmap(archivo, { imageOrientation: 'from-image' }).catch(() => null);
  if (!img) throw new Error(`No se pudo abrir «${archivo.name}»: ¿es una imagen?`);
  const lienzo = document.createElement('canvas');
  for (const [lado, calidad] of [[LADO, 0.82], [LADO, 0.65], [1200, 0.65], [1000, 0.5]]) {
    [lienzo.width, lienzo.height] = medidas(img.width, img.height, lado);
    lienzo.getContext('2d').drawImage(img, 0, 0, lienzo.width, lienzo.height);
    const blob = await new Promise((ok) => lienzo.toBlob(ok, 'image/jpeg', calidad));
    if (blob && blob.size <= PESO) {
      img.close();
      return blob;
    }
  }
  img.close();
  throw new Error(`«${archivo.name}» es demasiado grande.`);
}

// pedir(ruta, opciones): fetch que devuelve JSON o falla con el motivo. borrador: { leer, guardar }.
// firma(): el técnico que firma. alCerrar(orden): cuando quedó cerrada. alAnotar(): cuando se guardó una nota.
export function armarTrabajo({ pedir, el, borrador, firma, alCerrar, alAnotar }) {
  const texto = $('hecho');
  let orden = null; // lo que se ve: { que: 'orden' o 'reclamo', id, numero, red, abierta }
  let ocupado = false;
  let pendientes = []; // imágenes achicadas que no llegaron

  const esta = (o) => orden !== null && orden.id === o.id && orden.red === o.red;
  const ruta = (que, o, mas = '') => `/api/tecnicos/${que}?red=${o.red}&orden=${encodeURIComponent(o.id)}${mas}`;
  const decir = (t, mal = false) => {
    $('aviso-trabajo').textContent = t;
    $('aviso-trabajo').className = mal ? 'aviso' : 'gris';
  };
  const ocupar = (si) => {
    ocupado = si;
    for (const b of $('trabajo').querySelectorAll('button, input')) b.disabled = si;
    for (const b of $('trabajo').querySelectorAll('.archivo')) b.classList.toggle('apagado', si);
  };

  function dibujarCargado(o, d) {
    $('notas').replaceChildren(...d.errores.map((t) => el('p', { class: 'aviso' }, t)),
      ...d.notas.map((n) => el('li', {}, el('p', { class: 'texto' }, n.texto), el('p', { class: 'gris' }, fecha(n.cuando)))));
    $('fotos').replaceChildren(...d.fotos.map((f, i) => {
      const src = ruta('foto', o, `&foto=${encodeURIComponent(f.id)}`);
      const quitar = o.abierta && el('button', { type: 'button' }, 'Quitar');
      if (quitar) quitar.addEventListener('click', () => sacar(o, src));
      return el('li', {}, el('img', { src, loading: 'lazy', alt: `Imagen ${i + 1}, de ${f.usuario}, ${fecha(f.cuando)}` }),
        el('p', { class: 'gris' }, `${f.usuario}, ${fecha(f.cuando)}`), quitar || null);
    }));
    $('nada-cargado').hidden = o.abierta || d.notas.length + d.fotos.length + d.errores.length > 0;
  }

  async function leerCargado(o) {
    try {
      const d = await pedir(ruta('orden', o));
      if (esta(o)) dibujarCargado(o, d);
    } catch (err) {
      if (esta(o)) decir(err.message, true);
    }
  }

  async function sacar(o, src) {
    if (ocupado) return;
    ocupar(true);
    try {
      await pedir(src, { method: 'DELETE' });
      decir('Imagen quitada.');
    } catch (err) {
      decir(err.message, true);
    }
    ocupar(false);
    await leerCargado(o);
  }

  async function subir(o, imagenes) {
    ocupar(true);
    const fallas = [];
    let falla = '';
    for (const [i, blob] of imagenes.entries()) {
      decir(imagenes.length > 1 ? `Subiendo ${i + 1} de ${imagenes.length}…` : 'Subiendo…');
      try {
        await pedir(ruta('foto', o), { method: 'POST', headers: { 'Content-Type': 'image/jpeg' }, body: blob });
      } catch (err) {
        fallas.push(blob);
        falla = err.message;
      }
    }
    ocupar(false);
    if (!esta(o)) return;
    pendientes = fallas;
    $('reintentar').hidden = !fallas.length;
    if (fallas.length) decir(`Quedaron ${fallas.length} sin subir. ${falla}`, true);
    else decir(imagenes.length > 1 ? 'Imágenes subidas.' : 'Imagen subida.');
    await leerCargado(o);
  }

  async function elegidas(entrada) {
    const o = orden;
    const archivos = [...entrada.files];
    entrada.value = '';
    if (!o || !archivos.length || ocupado) return;
    decir('Preparando…');
    const listas = [];
    let mala = '';
    for (const a of archivos) {
      try {
        listas.push(await achicar(a));
      } catch (err) {
        mala = err.message;
      }
    }
    if (!esta(o)) return;
    if (listas.length) await subir(o, [...pendientes, ...listas]);
    if (mala) decir(mala, true);
  }

  async function mandar(que, o, mas) {
    ocupar(true);
    decir(que === 'nota' ? 'Guardando…' : 'Cerrando…');
    try {
      const d = await pedir(`/api/tecnicos/${que}`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ red: o.red, [o.que]: o.id, texto: texto.value.trim(), tecnico: firma(o), ...mas }) });
      borrador.guardar(o.id, '');
      if (esta(o)) texto.value = '';
      return d;
    } catch (err) {
      decir(err.message, true);
      return false;
    } finally {
      ocupar(false);
    }
  }

  texto.addEventListener('input', () => { if (orden) borrador.guardar(orden.id, texto.value); });
  $('sacar').addEventListener('change', (e) => elegidas(e.target));
  $('elegir').addEventListener('change', (e) => elegidas(e.target));
  $('reintentar').addEventListener('click', () => subir(orden, pendientes));
  $('guardar').addEventListener('click', async () => {
    const o = orden;
    if (!texto.value.trim() && !$('fotos').children.length) {
      decir('Escribí qué se hizo o cargá una imagen.', true);
      return;
    }
    if (await mandar('nota', o) && esta(o)) {
      decir(o.que === 'reclamo' ? 'Nota guardada en la descripción del reclamo.' : 'Nota guardada en Wispro.');
      alAnotar();
      await leerCargado(o);
    }
  });
  const abrirCierre = (si) => {
    $('cierre').hidden = !si;
    $('pasos').hidden = si;
    for (const r of $('cierre').querySelectorAll('input')) r.checked = false;
  };
  $('cerrar').addEventListener('click', () => {
    if (pendientes.length) decir('Hay imágenes sin subir: tocá «Reintentar» antes de cerrar.', true);
    else if (!texto.value.trim()) {
      decir('Antes de cerrar, escribí qué se hizo.', true);
      texto.focus();
    } else {
      decir('');
      abrirCierre(true);
    }
  });
  $('cierre').addEventListener('change', () => decir(''));
  $('no-cerrar').addEventListener('click', () => abrirCierre(false));
  $('confirmar').addEventListener('click', async () => {
    const o = orden;
    const resultado = $('cierre').querySelector('input:checked')?.value;
    if (o.que === 'orden' && !resultado) decir('Elegí si se resolvió o no.', true);
    else if (!texto.value.trim()) decir('Antes de cerrar, escribí qué se hizo.', true);
    else {
      const d = await mandar('terminar', o, o.que === 'orden' ? { resultado } : {});
      if (d) alCerrar(o, d.avisos);
    }
  });

  // La orden que se ve (o null). Con la misma, no toca nada: puede haber algo a medio escribir.
  return function mostrar(o) {
    $('trabajo').hidden = !o;
    if (!o) {
      orden = null;
      return;
    }
    if (esta(o) && orden.abierta === o.abierta) return;
    orden = o;
    pendientes = [];
    $('reintentar').hidden = true;
    $('cargar').hidden = !o.abierta;
    const esOrden = o.que === 'orden';
    $('titulo-trabajo').textContent = !o.abierta ? 'Lo que se cargó' : esOrden ? 'Completar la orden' : 'Completar el reclamo';
    $('cerrar').textContent = esOrden ? 'Cerrar orden' : 'Cerrar reclamo';
    $('como-quedo').textContent = esOrden ? '¿Cómo quedó?' : '¿Cerrar el reclamo?';
    for (const l of $('cierre').querySelectorAll('label')) l.hidden = !esOrden;
    texto.value = o.abierta ? borrador.leer(o.id) : '';
    abrirCierre(false);
    decir('');
    $('notas').replaceChildren();
    $('fotos').replaceChildren();
    $('nada-cargado').hidden = true;
    leerCargado(o);
  };
}
