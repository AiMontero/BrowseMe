#!/usr/bin/env bash
# Descarga el código de Firefox ESR en la versión exacta fijada en upstream.env
# y verifica su autenticidad. No copia nada al repositorio.
#
#   scripts/fetch-source.sh [--source tarball|git] [--clean]
#
# tarball (por defecto): tarball oficial de archive.mozilla.org, verificado con
#          la firma OpenPGP de Mozilla contra la huella fijada en upstream.env.
# git:     espejo oficial de Mozilla en GitHub, en el commit exacto fijado en
#          upstream.env (git verifica el contenido contra ese hash).
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

METHOD="${BROWSEME_SOURCE:-tarball}"
CLEAN=0
while [ $# -gt 0 ]; do
  case "$1" in
    --source) METHOD="$2"; shift 2 ;;
    --clean)  CLEAN=1; shift ;;
    *) die "opción desconocida: $1" ;;
  esac
done

STAMP="$SRC/.browseme-source"
WANT="$FIREFOX_VERSION $FIREFOX_COMMIT"
if [ "$CLEAN" = 1 ]; then rm -rf "$SRC"; fi
if [ -f "$STAMP" ] && [ "$(head -1 "$STAMP")" = "$WANT" ]; then
  log "El código de Firefox $FIREFOX_VERSION ya está en $SRC"
  exit 0
fi
[ -e "$SRC" ] && die "$SRC existe pero no corresponde a $FIREFOX_VERSION; usá --clean"
mkdir -p "$WORK"

fetch_tarball() {
  need curl; need gpg; need tar
  local dl="$WORK/download" name="firefox-$FIREFOX_VERSION.source.tar.xz"
  mkdir -p "$dl"
  log "Descargando $name de archive.mozilla.org"
  curl -fL --retry 4 --retry-delay 5 -o "$dl/$name"     "$ARCHIVE/$FIREFOX_VERSION/source/$name"
  curl -fL --retry 4 --retry-delay 5 -o "$dl/$name.asc" "$ARCHIVE/$FIREFOX_VERSION/source/$name.asc"
  curl -fL --retry 4 --retry-delay 5 -o "$dl/KEY"       "$ARCHIVE/$FIREFOX_VERSION/KEY"

  log "Verificando la firma de Mozilla"
  local gnupg; gnupg="$(mktemp -d)"; chmod 700 "$gnupg"
  gpg --homedir "$gnupg" --batch --quiet --import "$dl/KEY"
  # VALIDSIG termina con la huella de la clave primaria que firmó. Debe ser la
  # fijada en upstream.env; no alcanza con que la firma sea de "alguna" clave
  # incluida en el archivo KEY descargado.
  local status
  status="$(gpg --homedir "$gnupg" --batch --status-fd 1 --verify "$dl/$name.asc" "$dl/$name" 2>/dev/null || true)"
  rm -rf "$gnupg"
  echo "$status" | grep -q "^\[GNUPG:\] VALIDSIG .* $MOZILLA_RELEASE_KEY_FPR\$" \
    || die "la firma del tarball no es válida o no corresponde a la clave de Mozilla $MOZILLA_RELEASE_KEY_FPR"
  log "Firma válida (clave $MOZILLA_RELEASE_KEY_FPR)"

  local tmp="$WORK/extract"; rm -rf "$tmp"; mkdir -p "$tmp"
  tar -xf "$dl/$name" -C "$tmp"
  mv "$tmp"/firefox-* "$SRC"
  rmdir "$tmp"
  printf '%s\ntarball sha256=%s\n' "$WANT" "$(sha256sum "$dl/$name" | cut -d' ' -f1)" > "$STAMP"
}

fetch_git() {
  need git
  log "Descargando el commit $FIREFOX_COMMIT del espejo oficial en GitHub"
  git init -q "$SRC"
  git -C "$SRC" remote add origin "$MIRROR_GIT"
  git -C "$SRC" fetch -q --depth 1 origin "$FIREFOX_COMMIT"
  git -C "$SRC" checkout -q FETCH_HEAD
  [ "$(git -C "$SRC" rev-parse HEAD)" = "$FIREFOX_COMMIT" ] || die "el commit descargado no coincide"
  printf '%s\ngit\n' "$WANT" > "$STAMP"
}

case "$METHOD" in
  tarball) fetch_tarball ;;
  git)     fetch_git ;;
  *) die "origen desconocido: $METHOD (tarball o git)" ;;
esac

got="$(cat "$SRC/browser/config/version_display.txt")"
[ "$got" = "$FIREFOX_VERSION" ] || die "la versión del árbol ($got) no es $FIREFOX_VERSION"
log "Firefox $FIREFOX_VERSION listo en $SRC"
