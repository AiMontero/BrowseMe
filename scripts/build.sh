#!/usr/bin/env bash
# Compila y empaqueta BrowseMe desde cero con un solo comando.
#
#   scripts/build.sh linux      paquete .tar.xz para Linux x86_64
#   scripts/build.sh windows    .zip e instalador .exe para Windows x86_64
#                               (compilación cruzada desde Linux)
#
# Variables opcionales:
#   BROWSEME_SOURCE=tarball|git      origen del código (ver fetch-source.sh)
#   BROWSEME_MOZCONFIG_EXTRA=ruta    mozconfig adicional que se agrega al final
#   BROWSEME_WORK / BROWSEME_SRC / BROWSEME_DIST   carpetas de trabajo
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

TARGET="${1:-}"
case "$TARGET" in linux|windows) ;; *) die "uso: scripts/build.sh linux|windows" ;; esac
[ "$(uname -s)" = Linux ] || die "las dos plataformas se compilan desde Linux"

"$ROOT/scripts/fetch-source.sh"
"$ROOT/scripts/apply.sh"

log "Generando mozconfig para $TARGET"
OBJ="obj-browseme-$TARGET"
{
  echo "# Generado por scripts/build.sh. No editar."
  cat "$ROOT/mozconfigs/common.mozconfig" "$ROOT/mozconfigs/$TARGET.mozconfig"
  if [ -n "${BROWSEME_MOZCONFIG_EXTRA:-}" ]; then cat "$BROWSEME_MOZCONFIG_EXTRA"; fi
  echo "mk_add_options MOZ_OBJDIR=@TOPSRCDIR@/$OBJ"
} > "$SRC/mozconfig"

export MOZCONFIG="$SRC/mozconfig"
export MOZBUILD_STATE_PATH="${MOZBUILD_STATE_PATH:-$WORK/mozbuild}"
export MACH_NO_TERMINAL_FOOTER=1
mkdir -p "$MOZBUILD_STATE_PATH"

# Rust en la misma versión que usó Mozilla para esta serie.
if command -v rustup >/dev/null 2>&1; then
  rustup toolchain install "$RUST_VERSION" --profile minimal >/dev/null
  [ "$TARGET" = windows ] && rustup target add x86_64-pc-windows-msvc --toolchain "$RUST_VERSION" >/dev/null
  export RUSTUP_TOOLCHAIN="$RUST_VERSION"
fi

cd "$SRC"
log "Compilando (puede tardar varias horas)"
./mach --no-interactive build
log "Empaquetando"
./mach --no-interactive package

log "Copiando paquetes a $DIST"
mkdir -p "$DIST"
shopt -s nullglob
found=0
for f in "$OBJ"/dist/browseme-*.tar.xz "$OBJ"/dist/browseme-*.zip "$OBJ"/dist/install/sea/*.exe; do
  case "$f" in *.common.tests.*|*crashreporter-symbols*|*.xpt_artifacts.*|*.langpack.*) continue ;; esac
  cp "$f" "$DIST/"; found=1
done
[ "$found" = 1 ] || die "no se encontró ningún paquete en $SRC/$OBJ/dist"
( cd "$DIST" && sha256sum browseme-* > "SHA256SUMS-$TARGET.txt" && cat "SHA256SUMS-$TARGET.txt" )
log "Listo"
