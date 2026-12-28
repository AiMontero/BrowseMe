#!/usr/bin/env bash
# Regenera los íconos de branding/browseme a partir de branding/logo.svg.
# Requiere rsvg-convert (librsvg2-bin) e ImageMagick. Los resultados se guardan
# en el repositorio, así que compilar no necesita estas herramientas.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SVG="$ROOT/branding/logo.svg"
OUT="$ROOT/branding/browseme"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT

png() { rsvg-convert -w "$1" -h "$1" "$SVG" -o "$2"; }

for s in 16 22 24 32 48 64 128 256; do png "$s" "$OUT/default$s.png"; done
png 300 "$OUT/VisualElements_150.png"
png 142 "$OUT/VisualElements_70.png"
png 192 "$OUT/content/about-logo.png"
png 384 "$OUT/content/about-logo@2x.png"
cp "$SVG" "$OUT/content/about-logo.svg"

# about.png: 300x236 con el logo centrado sobre fondo transparente.
png 200 "$TMP/about.png"
convert -size 300x236 xc:none "$TMP/about.png" -gravity center -composite "$OUT/content/about.png"

# Íconos de Windows.
for s in 16 32 48 256; do png "$s" "$TMP/ico$s.png"; done
convert "$TMP/ico16.png" "$TMP/ico32.png" "$TMP/ico48.png" "$TMP/ico256.png" "$OUT/firefox.ico"
cp "$OUT/firefox.ico" "$OUT/firefox64.ico"
echo "Íconos regenerados en $OUT"
