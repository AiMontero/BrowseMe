#!/usr/bin/env bash
# Funciones y rutas compartidas por los scripts de BrowseMe.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=../upstream.env
source "$ROOT/upstream.env"

WORK="${BROWSEME_WORK:-$ROOT/.work}"
SRC="${BROWSEME_SRC:-$WORK/firefox-$FIREFOX_VERSION}"
DIST="${BROWSEME_DIST:-$ROOT/dist}"

MIRROR_GIT="https://github.com/mozilla-firefox/firefox"
ARCHIVE="https://archive.mozilla.org/pub/firefox/releases"

log()  { printf '\033[1m==> %s\033[0m\n' "$*" >&2; }
die()  { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || die "falta la herramienta '$1'"; }
