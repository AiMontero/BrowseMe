#!/usr/bin/env bash
# Pasa BrowseMe a la siguiente actualización de punto de Firefox ESR y avisa
# si algún parche deja de aplicar.
#
#   scripts/update-esr.sh               busca la última versión de la serie y la aplica
#   scripts/update-esr.sh 153.10.0esr   usa una versión concreta
#   scripts/update-esr.sh --check-only  solo informa si hay versión nueva (sale con 10 si la hay)
#
# Qué hace: lee las etiquetas de publicación del espejo oficial de Mozilla en
# GitHub, actualiza upstream.env, descarga el código nuevo y prueba cada parche.
# Códigos de salida: 0 al día o actualizado sin problemas; 2 si un parche falla
# (upstream.env queda actualizado para poder corregir el parche); 10 con
# --check-only cuando hay versión nueva.
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need git

CHECK_ONLY=0; WANT=""
for a in "$@"; do
  case "$a" in
    --check-only) CHECK_ONLY=1 ;;
    -*) die "opción desconocida: $a" ;;
    *) WANT="$a" ;;
  esac
done

# Etiquetas FIREFOX_153_9_0esr_RELEASE -> "153.9.0esr <commit>"
list_releases() {
  git ls-remote --tags "$MIRROR_GIT" "refs/tags/FIREFOX_${FIREFOX_ESR_SERIES}_*esr_RELEASE*" \
  | awk '{
      ref=$2; deref = (ref ~ /\^\{\}$/); sub(/\^\{\}$/, "", ref); sub(/^refs\/tags\//, "", ref)
      v=ref; sub(/^FIREFOX_/, "", v); sub(/esr_RELEASE$/, "", v); gsub(/_/, ".", v)
      # Una etiqueta anotada aparece dos veces; la línea ^{} trae el commit real.
      if (deref || !(ref in commit)) { commit[ref]=$1; ver[ref]=v }
    }
    END { for (r in commit) print ver[r] "esr", r, commit[r] }' \
  | sort -V
}

RELEASES="$(list_releases)"
[ -n "$RELEASES" ] || die "no se encontraron publicaciones de la serie ESR $FIREFOX_ESR_SERIES"

if [ -n "$WANT" ]; then
  LINE="$(echo "$RELEASES" | awk -v w="$WANT" '$1==w')"
  [ -n "$LINE" ] || die "no existe la publicación $WANT en la serie $FIREFOX_ESR_SERIES"
else
  LINE="$(echo "$RELEASES" | tail -1)"
fi
read -r NEW_VERSION NEW_TAG NEW_COMMIT <<<"$LINE"

if [ "$NEW_VERSION" = "$FIREFOX_VERSION" ] && [ "$NEW_COMMIT" = "$FIREFOX_COMMIT" ]; then
  log "BrowseMe ya está sobre la última publicación: Firefox $FIREFOX_VERSION"
  exit 0
fi
log "Publicación nueva: Firefox $NEW_VERSION (actual: $FIREFOX_VERSION)"
[ "$CHECK_ONLY" = 1 ] && exit 10

sed -i -e "s/^FIREFOX_VERSION=.*/FIREFOX_VERSION=$NEW_VERSION/" \
       -e "s/^FIREFOX_TAG=.*/FIREFOX_TAG=$NEW_TAG/" \
       -e "s/^FIREFOX_COMMIT=.*/FIREFOX_COMMIT=$NEW_COMMIT/" "$ROOT/upstream.env"
log "upstream.env actualizado"

"$ROOT/scripts/fetch-source.sh"
log "Comprobando parches contra Firefox $NEW_VERSION"
if "$ROOT/scripts/apply.sh" --check; then
  log "Todos los parches aplican. Falta compilar, probar y publicar."
else
  printf '\nATENCIÓN: hay parches que no aplican sobre Firefox %s.\n' "$NEW_VERSION" >&2
  printf 'Corregilos en patches/ y volvé a correr scripts/apply.sh --check.\n' >&2
  exit 2
fi
