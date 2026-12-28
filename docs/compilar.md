# Compilar BrowseMe

## Qué hace `scripts/build.sh`

1. **Descarga** Firefox ESR en la versión fijada en `upstream.env` y verifica su
   autenticidad (`scripts/fetch-source.sh`).
2. **Aplica** la marca y los parches (`scripts/apply.sh`).
3. **Compila y empaqueta** con el sistema de compilación de Mozilla (`mach`).
4. Deja los paquetes y sus sumas SHA-256 en `dist/`.

Las dos plataformas se compilan desde Linux. Windows se compila de forma
cruzada, igual que las versiones oficiales de Firefox.

## Requisitos

- Linux x86_64 (probado en Ubuntu 24.04), 16 GB de RAM y unos 40 GB libres.
- `git`, `curl`, `gpg`, `patch`, `python3`, `tar`, `xz` y [rustup](https://rustup.rs). Para Windows, además `msitools`.
- Acceso a internet. El sistema de compilación descarga de servidores de Mozilla
  el compilador y las bibliotecas en las versiones que fija el propio árbol; para
  Windows descarga además el SDK de Microsoft.

Tiempo orientativo: entre 2 y 4 horas por plataforma en una máquina de 4 núcleos.

## De dónde sale el código y cómo se verifica

| Origen | Cuándo | Verificación |
| --- | --- | --- |
| `tarball` (por defecto) | Compilaciones para publicar | Firma OpenPGP de Mozilla sobre el tarball oficial, contra la huella fijada en `upstream.env` |
| `git` | Desarrollo o redes sin acceso a `archive.mozilla.org` | Commit exacto del [espejo oficial de Mozilla en GitHub](https://github.com/mozilla-firefox/firefox); git comprueba el contenido contra ese hash |

Se elige con `BROWSEME_SOURCE=git scripts/build.sh linux`.

## Compilar sin acceso a los servidores de Mozilla

Para desarrollo se puede compilar Linux con las herramientas del sistema:

```sh
sudo apt-get install clang-19 lld-19 llvm-19 libclang-19-dev nasm nodejs \
  libgtk-3-dev libdbus-glib-1-dev libpulse-dev libasound2-dev libx11-xcb-dev \
  libxt-dev libxtst-dev libdrm-dev libpango1.0-dev libxrandr-dev \
  libxcomposite-dev libxcursor-dev libxdamage-dev libxfixes-dev libxi-dev
cargo install cbindgen --version 0.29.4 --locked

PATH=/usr/lib/llvm-19/bin:$PATH BROWSEME_SOURCE=git \
BROWSEME_MOZCONFIG_EXTRA=mozconfigs/sin-bootstrap.mozconfig scripts/build.sh linux
```

Ese paquete **no sirve para publicar**: desactiva el aislamiento RLBox de
bibliotecas de terceros, que necesita herramientas que solo distribuye Mozilla.

## Compilación en GitHub Actions

`.github/workflows/build.yml` compila las dos plataformas desde cero y después
prueba cada paquete en una máquina limpia de Linux y otra de Windows
(`test.yml`). Corre:

- a mano, desde la pestaña **Actions** → **Compilar BrowseMe** → **Run workflow**;
- al publicar una etiqueta `v*`;
- en un pull request que tenga la etiqueta `compilar`.

## Decisiones de la etapa 1

- **Herramienta propia en lugar de surfer.** Se evaluó
  [surfer](https://www.npmjs.com/package/@zen-browser/surfer), la herramienta de
  Zen Browser (versión 1.14.9). Hace más de lo que BrowseMe necesita, no verifica
  la firma del código que descarga y agrega 22 dependencias de npm, una de ellas
  instalada directo desde un repositorio de GitHub. Para un navegador de
  privacidad pesa más poder auditar la cadena de compilación: los scripts de
  `scripts/` son unas 300 líneas de bash sin dependencias.
- **Marca.** Se parte de la marca `unofficial` que trae Firefox, pensada para
  compilaciones de terceros y sin marcas registradas, y se reemplazan nombre,
  íconos y textos. `scripts/gen-branding-icons.sh` regenera los íconos desde
  `branding/logo.svg` y `branding/logo-chico.svg` (hasta 32 píxeles).
- **Perfil separado.** El proveedor de la aplicación pasa a ser `BrowseMe`, así
  que no comparte perfil con un Firefox instalado.
- **Extensiones firmadas.** En las ESR, Firefox permite desactivar la exigencia
  de firma de extensiones. BrowseMe la deja siempre activa.
- **Sin actualizador.** El de Mozilla no sirve para un navegador derivado. Hasta
  la etapa 4 no hay actualizaciones automáticas, y por eso no hay publicación.

## Lo que la etapa 1 no cambia

Fuera de la marca, BrowseMe se comporta como Firefox ESR. Todavía aparecen
textos que dicen "Firefox" o "Mozilla" en algunas pantallas (cuenta, ayuda,
páginas de soporte) y el navegador sigue usando servicios de Mozilla como las
listas de bloqueo. Eso se revisa en las etapas 2 y 3.
