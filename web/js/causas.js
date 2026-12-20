// Las ONT caídas, separadas por su causa: sin luz (fibra: LOS, LOF…), sin energía
// (dying gasp) y sin causa (la OLT no dice o dice otra cosa). La causa la manda la
// API en `motivo`; acá solo se agrupa, sin tocar el DOM, para poder probarlo.

export const MOTIVOS_CAIDA = [['fibra', 'Sin luz'], ['energia', 'Sin energía'], ['otra', 'Sin causa']];

const TEXTO = { fibra: 'sin luz', energia: 'sin energía', otra: 'sin causa' };

export function motivoDe(o) {
  return o?.motivo === 'fibra' || o?.motivo === 'energia' ? o.motivo : 'otra';
}

export function pasaMotivo(o, motivo) {
  if (!motivo) return true;
  return o.nivel === 'caida' && motivoDe(o) === motivo;
}

export function contarMotivos(onts) {
  const n = { fibra: 0, energia: 0, otra: 0 };
  for (const o of onts) if (o.nivel === 'caida') n[motivoDe(o)] += 1;
  return n;
}

export function textoMotivo(motivo) {
  return TEXTO[motivo] ?? TEXTO.otra;
}
