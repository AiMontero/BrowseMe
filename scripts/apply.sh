#!/usr/bin/env bash
# Aplica BrowseMe sobre el árbol de Firefox: marca y parches.
#
#   scripts/apply.sh            aplica (deshace primero una aplicación anterior)
#   scripts/apply.sh --check    solo comprueba que cada parche aplica limpio;
#                               no modifica el árbol. Sale con 1 si alguno falla.
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need patch

CHECK=0; [ "${1:-}" = "--check" ] && CHECK=1
[ -f "$SRC/browser/config/version.txt" ] || die "no hay código en $SRC; corré scripts/fetch-source.sh"

mapfile -t PATCHES < <(find "$ROOT/patches" -maxdepth 1 -name '*.patch' | sort)
APPLIED="$SRC/.browseme-applied"

unapply() {
  [ -d "$APPLIED" ] || return 0
  log "Deshaciendo la aplicación anterior"
  local p
  while IFS= read -r p; do
    patch -d "$SRC" -p1 -R --no-backup-if-mismatch -s < "$p" \
      || die "no se pudo deshacer $(basename "$p"); volvé a descargar con fetch-source.sh --clean"
  done < <(find "$APPLIED" -name '*.patch' | sort -r)
  rm -rf "$APPLIED" "$SRC/browser/branding/browseme"
}

if [ "$CHECK" = 1 ]; then
  # Copia a un directorio temporal solo los archivos que tocan los parches y
  # los aplica ahí en orden, para no ensuciar el árbol.
  tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
  # Si el árbol ya tiene parches aplicados, se comprueba contra sus originales.
  base="$SRC"
  fail=0
  for p in "${PATCHES[@]}"; do
    while IFS= read -r f; do
      [ -e "$tmp/$f" ] && continue
      mkdir -p "$tmp/$(dirname "$f")"
      if [ -f "$base/$f" ]; then cp "$base/$f" "$tmp/$f"; fi
    done < <(sed -n 's|^--- a/||p' "$p")
  done
  if [ -d "$APPLIED" ]; then
    while IFS= read -r p; do
      patch -d "$tmp" -p1 -R --no-backup-if-mismatch -s < "$p" >/dev/null || true
    done < <(find "$APPLIED" -name '*.patch' | sort -r)
  fi
  for p in "${PATCHES[@]}"; do
    if patch -d "$tmp" -p1 -N --no-backup-if-mismatch -F0 -s < "$p" >/dev/null 2>&1; then
      echo "OK     $(basename "$p")"
    else
      echo "FALLA  $(basename "$p")"; fail=1
    fi
  done
  [ -d "$SRC/browser/branding/unofficial" ] || { echo "FALLA  falta browser/branding/unofficial (base de la marca)"; fail=1; }
  exit "$fail"
fi

unapply

log "Instalando la marca BrowseMe"
# Se parte de la marca "unofficial" de Mozilla (sin marcas registradas) y se
# pisan encima los archivos propios.
cp -r "$SRC/browser/branding/unofficial" "$SRC/browser/branding/browseme"
cp -r "$ROOT/branding/browseme/." "$SRC/browser/branding/browseme/"

mkdir -p "$APPLIED"
for p in "${PATCHES[@]}"; do
  log "Parche $(basename "$p")"
  patch -d "$SRC" -p1 -N --no-backup-if-mismatch -F0 --dry-run -s < "$p" >/dev/null \
    || die "el parche $(basename "$p") no aplica sobre Firefox $FIREFOX_VERSION"
  patch -d "$SRC" -p1 -N --no-backup-if-mismatch -F0 -s < "$p"
  cp "$p" "$APPLIED/"
done
log "BrowseMe aplicado sobre Firefox $FIREFOX_VERSION"
