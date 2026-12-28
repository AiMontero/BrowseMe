<img src="branding/logo.svg" alt="Logo de BrowseMe: una B acostada que forma dos ojos cerrados con pestañas" width="96">

# BrowseMe

**Más pestañas, menos mirones.**

Navegador libre y comunitario centrado en la privacidad, para Windows y Linux.
Se construye sobre Firefox ESR con marca, configuración y parches propios.

> **Estado: etapa 1 de 5, en desarrollo.** Todavía no hay versiones para usar.
> BrowseMe no se va a publicar para otras personas hasta que las
> actualizaciones automáticas y firmadas funcionen (etapa 4).

## Qué hay en este repositorio

Este repositorio **no contiene el código de Firefox**. Guarda solo lo que hace
falta para reconstruir BrowseMe de forma repetible:

| Ruta | Contenido |
| --- | --- |
| `upstream.env` | Versión exacta de Firefox ESR, commit y huella de la clave de Mozilla |
| `patches/` | Parches propios sobre Firefox, numerados y con su motivo |
| `branding/` | Marca: logo, nombre, íconos y textos |
| `mozconfigs/` | Opciones de compilación comunes y por plataforma |
| `scripts/` | Descargar, aplicar, compilar y actualizar |
| `tests/` | Prueba de humo y auditoría de conexiones al iniciar |
| `.github/workflows/` | Compilación de Linux y Windows y vigilancia de actualizaciones |

## Compilar

Un solo comando, desde Linux, para cualquiera de las dos plataformas:

```sh
scripts/build.sh linux     # dist/browseme-<versión>.en-US.linux-x86_64.tar.xz
scripts/build.sh windows   # dist/browseme-<versión>.en-US.win64.zip e instalador .exe
```

Requisitos, tiempos y opciones: [docs/compilar.md](docs/compilar.md).

## Probar un paquete

```sh
python3 tests/smoke.py --binary ruta/a/browseme            # abre, HTTPS válido, certificado inválido
python3 tests/startup_connections.py --binary ruta/a/browseme   # qué conexiones hace al iniciar
```

La lista de conexiones al iniciar y el motivo de cada una está en
[docs/conexiones-al-iniciar.md](docs/conexiones-al-iniciar.md).

## Actualizar a la siguiente publicación de Firefox ESR

```sh
scripts/update-esr.sh
```

Busca la última publicación de la serie, actualiza `upstream.env`, descarga el
código y prueba cada parche. Avisa con código de salida 2 si alguno no aplica.
Un flujo diario en GitHub Actions hace esta comprobación y abre un aviso.

## Reglas del proyecto

- No se modifican el aislamiento de procesos, la criptografía ni la validación
  de certificados de Firefox.
- Los parches al motor se mantienen en el mínimo posible.
- Sin telemetría ni envío de fallos, desactivados al compilar.
- Ninguna clave ni certificado se guarda en el repositorio.
- No se usa el nombre ni el logo de Firefox. BrowseMe no está afiliado a
  Mozilla ni cuenta con su respaldo.

## Licencia

[Mozilla Public License 2.0](LICENSE), la misma que Firefox.
