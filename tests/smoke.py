#!/usr/bin/env python3
"""Prueba de humo de BrowseMe: abre, carga una página HTTPS y rechaza un
certificado inválido. También comprueba la identidad y que los servicios que
envían datos no estén compilados.

    python3 tests/smoke.py --binary ruta/a/browseme [--online]

Sin --online la prueba no necesita internet: levanta dos servidores HTTPS
locales, uno con certificado de una autoridad de prueba (que se instala solo en
el perfil descartable) y otro autofirmado, que el navegador debe rechazar.
Con --online agrega un sitio real y certificados inválidos reales.
Requiere Python 3.8+ y el comando openssl. No guarda ninguna clave.
"""

import argparse
import http.server
import os
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from marionette_lite import Browser, MarionetteError  # noqa: E402

PAGE_TITLE = "BrowseMe prueba HTTPS"

PREFS = {
    # Evita diálogos de primer inicio que no son parte de la prueba.
    "browser.shell.checkDefaultBrowser": False,
    "browser.aboutwelcome.enabled": False,
    "browser.startup.homepage_override.mstone": "ignore",
    "toolkit.startup.max_resumed_crashes": -1,
}

results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'OK   ' if ok else 'FALLA'} {name}{(' — ' + str(detail)) if detail else ''}")


def openssl(*args, cwd):
    subprocess.run(["openssl", *args], cwd=cwd, check=True, capture_output=True)


def make_certs(tmp):
    """Crea una autoridad de prueba, un certificado firmado por ella y uno autofirmado."""
    san = "subjectAltName=DNS:localhost,IP:127.0.0.1"
    openssl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=BrowseMe Test CA",
            "-addext", "basicConstraints=critical,CA:TRUE", "-addext", "keyUsage=critical,keyCertSign",
            "-keyout", "ca.key", "-out", "ca.pem", cwd=tmp)
    openssl("req", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=localhost", "-keyout", "good.key",
            "-out", "good.csr", cwd=tmp)
    with open(os.path.join(tmp, "ext.cnf"), "w") as f:
        f.write(san + "\nbasicConstraints=CA:FALSE\nextendedKeyUsage=serverAuth\n")
    openssl("x509", "-req", "-in", "good.csr", "-CA", "ca.pem", "-CAkey", "ca.key", "-CAcreateserial",
            "-days", "2", "-extfile", "ext.cnf", "-out", "good.pem", cwd=tmp)
    openssl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=localhost",
            "-addext", san, "-keyout", "bad.key", "-out", "bad.pem", cwd=tmp)


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = f"<!doctype html><title>{PAGE_TITLE}</title><p>ok</p>".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def serve(cert, key):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert, key)
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server.server_address[1]


def pem_body(path):
    with open(path) as f:
        return "".join(line.strip() for line in f if "-----" not in line)


def expect_rejected(client, url, name):
    try:
        client.navigate(url)
    except MarionetteError as exc:
        check(name, exc.error == "insecure certificate", exc.error)
        return
    check(name, False, "la página cargó sin error")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--binary", required=True, help="ejecutable de BrowseMe")
    ap.add_argument("--online", action="store_true", help="probar también contra sitios reales")
    ap.add_argument("--trust-ca", help="PEM de una autoridad extra a confiar (p. ej. un proxy corporativo)")
    args = ap.parse_args()

    if not shutil.which("openssl"):
        sys.exit("falta el comando openssl")
    tmp = tempfile.mkdtemp(prefix="browseme-certs-")
    browser = None
    try:
        make_certs(tmp)
        good = serve(os.path.join(tmp, "good.pem"), os.path.join(tmp, "good.key"))
        bad = serve(os.path.join(tmp, "bad.pem"), os.path.join(tmp, "bad.key"))

        browser = Browser(args.binary, PREFS)
        client = browser.connect()
        check("el navegador abre y acepta automatización", True)

        info = client.chrome("""
            const { AppConstants } = ChromeUtils.importESModule("resource://gre/modules/AppConstants.sys.mjs");
            const brand = Services.strings.createBundle("chrome://branding/locale/brand.properties");
            return {
              name: Services.appinfo.name,
              vendor: Services.appinfo.vendor,
              version: Services.appinfo.version,
              brand: brand.GetStringFromName("brandShortName"),
              fission: Services.appinfo.fissionAutostart,
              sandboxLevel: Services.prefs.getIntPref("security.sandbox.content.level", -1),
              flags: {
                MOZ_TELEMETRY_REPORTING: AppConstants.MOZ_TELEMETRY_REPORTING,
                MOZ_DATA_REPORTING: AppConstants.MOZ_DATA_REPORTING,
                MOZ_CRASHREPORTER: AppConstants.MOZ_CRASHREPORTER,
                MOZ_NORMANDY: AppConstants.MOZ_NORMANDY,
                MOZ_SERVICES_HEALTHREPORT: AppConstants.MOZ_SERVICES_HEALTHREPORT,
                MOZ_UPDATER: AppConstants.MOZ_UPDATER,
                MOZ_REQUIRE_SIGNING: AppConstants.MOZ_REQUIRE_SIGNING,
                MOZILLA_OFFICIAL: AppConstants.MOZILLA_OFFICIAL,
              },
            };
        """)
        print(f"      versión {info['version']}, marca {info['brand']!r}, proveedor {info['vendor']!r}")
        check("se identifica como BrowseMe", info["name"] == "BrowseMe" and info["brand"] == "BrowseMe"
              and info["vendor"] == "BrowseMe", f"{info['name']}/{info['brand']}/{info['vendor']}")
        for flag in ("MOZ_TELEMETRY_REPORTING", "MOZ_DATA_REPORTING", "MOZ_CRASHREPORTER", "MOZ_NORMANDY",
                     "MOZ_SERVICES_HEALTHREPORT", "MOZ_UPDATER"):
            check(f"{flag} no está compilado", not info["flags"].get(flag), info["flags"].get(flag))
        check("las extensiones deben estar firmadas", info["flags"].get("MOZ_REQUIRE_SIGNING") is True)
        check("aislamiento de sitios (Fission) activo", info["fission"] is True)
        check("sandbox de contenido activo", info["sandboxLevel"] > 0, f"nivel {info['sandboxLevel']}")

        # La autoridad de prueba se confía solo en este perfil descartable.
        for path in filter(None, [os.path.join(tmp, "ca.pem"), args.trust_ca]):
            client.chrome("""
                Cc["@mozilla.org/security/x509certdb;1"].getService(Ci.nsIX509CertDB)
                  .addCertFromBase64(arguments[0], "CT,,");
            """, [pem_body(path)])

        try:
            client.navigate(f"https://localhost:{good}/")
            state = client.execute("return [document.title, location.protocol, window.isSecureContext];")
            check("carga una página HTTPS con certificado válido",
                  state == [PAGE_TITLE, "https:", True], state)
        except MarionetteError as exc:
            check("carga una página HTTPS con certificado válido", False, exc)

        expect_rejected(client, f"https://localhost:{bad}/", "rechaza un certificado autofirmado")

        if args.online:
            try:
                client.navigate("https://example.com/")
                state = client.execute("return [location.protocol, document.readyState];")
                check("carga https://example.com", state == ["https:", "complete"], state)
            except MarionetteError as exc:
                check("carga https://example.com", False, exc)
            for host, what in (("expired", "vencido"), ("wrong.host", "de otro sitio"),
                               ("untrusted-root", "de autoridad desconocida")):
                expect_rejected(client, f"https://{host}.badssl.com/", f"rechaza un certificado {what} (badssl.com)")

        client.quit()
    except Exception as exc:  # noqa: BLE001
        check("la prueba terminó sin errores inesperados", False, repr(exc))
        if browser:
            print(browser.output()[-3000:])
    finally:
        if browser:
            browser.close()
        shutil.rmtree(tmp, ignore_errors=True)

    failed = results.count(False)
    print(f"\n{len(results) - failed} de {len(results)} comprobaciones pasaron")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
