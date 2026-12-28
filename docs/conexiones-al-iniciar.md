# Conexiones al iniciar

Lista de todo destino que el navegador contacta al abrirse con un perfil nuevo
y sin páginas abiertas, con su motivo. Se obtiene con:

```sh
python3 tests/startup_connections.py --binary ruta/a/browseme
```

La prueba falla si aparece un destino que no está en
[`tests/expected-connections.json`](../tests/expected-connections.json). Así,
cualquier conexión nueva que traiga una actualización de Firefox se detecta
antes de publicar.

## Estado en la etapa 1

La etapa 1 no cambia el comportamiento de red de Firefox ESR, salvo lo que se
quita al compilar: telemetría, informe de salud, estudios remotos (Normandy),
envío de fallos y actualizador. No hay ningún destino propio de BrowseMe.

Medición de referencia: Firefox ESR 153.9.0 oficial, 100 segundos, perfil nuevo.

| Destino | Motivo | Plan para la etapa 2 |
| --- | --- | --- |
| `detectportal.firefox.com` (HTTP) | Detecta portales cautivos y si hay conexión | Decidir: apagar o dejar opcional |
| `firefox.settings.services.mozilla.com` | Remote Settings: revocación de certificados, extensiones maliciosas bloqueadas, listas contra rastreo | Se mantiene: es parte de la seguridad |
| `firefox-settings.mozilla-backup.org` | Respaldo de Remote Settings | Se mantiene |
| `firefox-settings-attachments.cdn.mozilla.net` | Adjuntos de Remote Settings | Se mantiene |
| `content-signature-2.cdn.mozilla.net` | Verificación de firma de Remote Settings | Se mantiene |
| `safebrowsing.googleapis.com` | Listas contra phishing y malware | Se mantiene; confirmar qué clave de Google corresponde a un navegador derivado |
| `services.addons.mozilla.org` | Actualizaciones y metadatos de extensiones | Se mantiene |
| `aus5.mozilla.org` | Versiones de complementos multimedia | Revisar junto con Widevine |
| `ciscobinary.openh264.org` | Códec OpenH264 para videollamadas | Se mantiene |
| `update.googleapis.com`, `edgedl.me.gvt1.com`, `dl.google.com`, `www.google.com` | Módulo Widevine de Google para video protegido | Decidir: descargar solo cuando un sitio lo pida |
| `location.services.mozilla.com` | País por IP para valores regionales | Apagar: el buscador lo elige el usuario |
| `push.services.mozilla.com` | Notificaciones push | Decidir: conectar solo si un sitio tiene permiso |
| `accounts.firefox.com` | Configuración de cuentas de Mozilla | Apagar mientras no haya sincronización |

En el Firefox oficial aparece además `normandy.cdn.mozilla.net` (estudios
remotos). BrowseMe no compila ese componente, y la prueba falla si aparece.

## Límites de la medición

- Ve tráfico HTTP, HTTPS y WebSocket, que es lo que el navegador usa al
  iniciar. No vería tráfico UDP.
- Observa los primeros 90 segundos. Algunas tareas de fondo corren más tarde
  (por ejemplo, actualizaciones diarias de listas); usan los mismos destinos.
- No incluye las consultas DNS del sistema operativo, que en la etapa 1 siguen
  yendo al DNS configurado en el equipo.
