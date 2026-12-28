#!/usr/bin/env bash
# Arma y firma el APK de la app de los técnicos, sin Gradle. Necesita el JDK (17 o más nuevo) y,
# del SDK de Android, build-tools 36 y la plataforma 36.
#   BUILD_TOOLS=…/build-tools PLATAFORMA=…/android-36 FIRMA=…/tecnicos.jks FIRMA_CLAVE=ARCHIVO \
#     android/armar.sh SALIDA.apk
# La firma no está en el repositorio. Tiene que ser siempre la misma: con otra, Android no
# actualiza la app y hay que desinstalarla. Subir VERSION_CODIGO en cada versión.
set -euo pipefail
VERSION_CODIGO=2
VERSION_NOMBRE=1.1
aqui="$(cd "$(dirname "$0")" && pwd)"
salida="$(realpath -m "${1:?falta el archivo de salida}")"
: "${BUILD_TOOLS:?}" "${PLATAFORMA:?}" "${FIRMA:?}" "${FIRMA_CLAVE:?}"
t="$(mktemp -d)"
trap 'rm -rf "$t"' EXIT
jar="$PLATAFORMA/android.jar"
mkdir -p "$t/prueba" "$t/gen" "$t/clases" "$t/dex"

javac -encoding UTF-8 -d "$t/prueba" "$aqui"/src/ar/com/alvatic/traza/tecnicos/Destinos.java "$aqui"/pruebas/*.java
java -cp "$t/prueba" PruebaDestinos

"$BUILD_TOOLS/aapt2" compile --dir "$aqui/res" -o "$t/res.zip"
"$BUILD_TOOLS/aapt2" link -I "$jar" --manifest "$aqui/AndroidManifest.xml" --java "$t/gen" \
  --min-sdk-version 24 --target-sdk-version 34 --version-code "$VERSION_CODIGO" --version-name "$VERSION_NOMBRE" \
  -o "$t/base.apk" "$t/res.zip"
find "$aqui/src" "$t/gen" -name '*.java' > "$t/fuentes"
javac -encoding UTF-8 -Xlint:all,-options -source 11 -target 11 -classpath "$jar" -d "$t/clases" @"$t/fuentes"
find "$t/clases" -name '*.class' > "$t/lista"
"$BUILD_TOOLS/d8" --release --min-api 24 --lib "$jar" --output "$t/dex" @"$t/lista"
(cd "$t/dex" && jar uf "$t/base.apk" classes.dex)
"$BUILD_TOOLS/zipalign" -f -p 4 "$t/base.apk" "$t/alineado.apk"
"$BUILD_TOOLS/apksigner" sign --ks "$FIRMA" --ks-pass "file:$FIRMA_CLAVE" --out "$salida" "$t/alineado.apk"
rm -f "$salida.idsig"
"$BUILD_TOOLS/apksigner" verify --verbose --print-certs "$salida" | grep -E '^Verif|SHA-256'
