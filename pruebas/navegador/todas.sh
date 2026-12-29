#!/usr/bin/env bash
# Corre todas las pruebas en navegador (escritorio, teléfono y aspecto claro) y dice cuáles fallaron.
cd "$(dirname "$0")" || exit 1
fallas=0
for t in "humo.mjs" "barra.mjs" "barra.mjs movil" "olt.mjs" "olt.mjs movil" "olt.mjs movil claro" "olt-historia.mjs" "olt-historia.mjs movil" "regresion.mjs" "regresion.mjs movil" \
    "equipos.mjs" "equipos.mjs movil" "equipos.mjs movil claro" "placas.mjs" "placas.mjs movil" "placas.mjs movil claro" \
    "filtros.mjs" "filtros.mjs movil" "filtros.mjs movil claro" \
    "corte.mjs" "corte.mjs movil" "corte.mjs movil claro" \
    "pon-nap.mjs" "pon-nap.mjs movil" "pon-nap.mjs movil claro" \
    "etiquetas.mjs" "etiquetas.mjs movil" "etiquetas.mjs movil claro"; do
  a=$(date +%s)
  # shellcheck disable=SC2086
  salida="$(node $t 2>&1)"; rc=$?
  printf '%-26s %s (%s s)\n' "$t" "$([[ $rc == 0 ]] && echo bien || echo FALLA)" "$(( $(date +%s) - a ))"
  if [[ $rc != 0 ]]; then fallas=$((fallas + 1)); printf '%s\n' "$salida" | grep -v "^  ok" | head -14; fi
done
echo "fallas: $fallas"
[[ $fallas == 0 ]]
