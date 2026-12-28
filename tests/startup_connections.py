#!/usr/bin/env python3
"""Registra toda conexión que BrowseMe intenta hacer al iniciar con un perfil
nuevo, y falla si aparece un destino que no está en tests/expected-connections.json.

    python3 tests/startup_connections.py --binary ruta/a/browseme [--seconds 90]

Cómo funciona: lanza el navegador sin ventana, configurado para salir solo a
través de un proxy local de este script, que anota cada destino pedido. Con
--mode tunnel (por defecto) las conexiones se dejan pasar, para ver también las
que se disparan en cadena. Con --mode block nada sale de la máquina.

Límite conocido: solo ve tráfico HTTP, HTTPS y WebSocket, que es todo lo que el
navegador hace al iniciar sin páginas abiertas. No vería UDP (WebRTC, QUIC
directo); con proxy configurado el navegador no usa HTTP/3.
"""

import argparse
import json
import os
import select
import socket
import sys
import tempfile
import threading
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from marionette_lite import Browser  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
EXPECTED = os.path.join(HERE, "expected-connections.json")

seen = {}
lock = threading.Lock()
start = time.time()


def record(host, port, kind):
    with lock:
        entry = seen.setdefault(host, {"ports": set(), "kinds": set(), "count": 0,
                                       "first_seen_s": round(time.time() - start, 1)})
        entry["ports"].add(port)
        entry["kinds"].add(kind)
        entry["count"] += 1


def parent_proxy():
    url = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if not url:
        return None
    parsed = urllib.parse.urlparse(url)
    return parsed.hostname, parsed.port or 8080


def relay(a, b):
    socks = [a, b]
    try:
        while True:
            ready, _, _ = select.select(socks, [], [], 60)
            if not ready:
                return
            for s in ready:
                data = s.recv(65536)
                if not data:
                    return
                (b if s is a else a).sendall(data)
    except OSError:
        pass


def open_upstream(host, port):
    """Devuelve un socket conectado al destino, directo o por el proxy del entorno."""
    parent = parent_proxy()
    if not parent:
        return socket.create_connection((host, port), timeout=15)
    up = socket.create_connection(parent, timeout=15)
    up.sendall(f"CONNECT {host}:{port} HTTP/1.1\r\nHost: {host}:{port}\r\n\r\n".encode())
    reply = b""
    while b"\r\n\r\n" not in reply:
        chunk = up.recv(4096)
        if not chunk:
            break
        reply += chunk
    if b" 200 " not in reply.split(b"\r\n", 1)[0]:
        up.close()
        raise OSError("el proxy del entorno rechazó la conexión")
    return up


def handle(client, mode):
    try:
        client.settimeout(30)
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = client.recv(65536)
            if not chunk:
                return
            head += chunk
        method, target, _ = head.split(b"\r\n", 1)[0].decode("latin-1").split(" ", 2)
        if method == "CONNECT":
            host, _, port = target.rpartition(":")
            port = int(port)
            record(host, port, "https")
            if mode == "block":
                client.sendall(b"HTTP/1.1 502 Bad Gateway\r\n\r\n")
                return
            try:
                up = open_upstream(host, port)
            except OSError:
                client.sendall(b"HTTP/1.1 502 Bad Gateway\r\n\r\n")
                return
            client.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
            relay(client, up)
            up.close()
        else:
            parsed = urllib.parse.urlparse(target)
            host, port = parsed.hostname, parsed.port or 80
            record(host, port, "http")
            if mode == "block" or parent_proxy():
                # HTTP sin cifrar no se reenvía por el proxy del entorno (solo acepta CONNECT).
                client.sendall(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\n\r\n")
                return
            try:
                up = socket.create_connection((host, port), timeout=15)
            except OSError:
                client.sendall(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\n\r\n")
                return
            path = parsed.path or "/"
            if parsed.query:
                path += "?" + parsed.query
            first, rest = head.split(b"\r\n", 1)
            up.sendall(f"{method} {path} HTTP/1.1\r\n".encode() + rest)
            relay(client, up)
            up.close()
    except (OSError, ValueError):
        pass
    finally:
        client.close()


def run_proxy(mode):
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 0))
    server.listen(64)

    def loop():
        while True:
            try:
                client, _ = server.accept()
            except OSError:
                return
            threading.Thread(target=handle, args=(client, mode), daemon=True).start()

    threading.Thread(target=loop, daemon=True).start()
    return server.getsockname()[1]


def main():
    global start
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--binary", required=True)
    ap.add_argument("--seconds", type=int, default=90, help="cuánto tiempo observar (por defecto 90)")
    ap.add_argument("--mode", choices=("tunnel", "block"), default="tunnel")
    ap.add_argument("--json", help="guardar lo observado en este archivo")
    args = ap.parse_args()

    port = run_proxy(args.mode)
    prefs = {
        # Lo único que se toca del perfil: mandar todo el tráfico al proxy que anota.
        "network.proxy.type": 1,
        "network.proxy.http": "127.0.0.1",
        "network.proxy.http_port": port,
        "network.proxy.ssl": "127.0.0.1",
        "network.proxy.ssl_port": port,
        "network.proxy.no_proxies_on": "",
        "network.proxy.allow_hijacking_localhost": True,
    }
    start = time.time()
    # Registro HTTP del propio navegador: permite ver la dirección completa de un
    # destino sin motivo registrado (el proxy solo ve el nombre del servidor).
    http_log = os.path.join(tempfile.mkdtemp(prefix="browseme-httplog-"), "http.log")
    browser = Browser(args.binary, prefs, marionette=False,
                      extra_env={"MOZ_LOG": "nsHttp:3", "MOZ_LOG_FILE": http_log})
    try:
        time.sleep(args.seconds)
        alive = browser.proc.poll() is None
    finally:
        browser.close()
    if not alive:
        sys.exit("el navegador se cerró antes de terminar la observación")

    with open(EXPECTED, encoding="utf-8") as f:
        expected = json.load(f)["hosts"]

    observed = {h: {"ports": sorted(e["ports"]), "kinds": sorted(e["kinds"]), "count": e["count"],
                    "first_seen_s": e["first_seen_s"]} for h, e in sorted(seen.items())}
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(observed, f, indent=2)

    print(f"Destinos contactados en {args.seconds}s con un perfil nuevo: {len(observed)}\n")
    unknown = []
    for host, entry in observed.items():
        reason = expected.get(host)
        if reason is None:
            unknown.append(host)
        print(f"  {'  ' if reason else '??'} {host}:{','.join(map(str, entry['ports']))} "
              f"({entry['count']} veces, primera a los {entry['first_seen_s']}s) — {reason or 'SIN MOTIVO REGISTRADO'}")
    quiet = sorted(set(expected) - set(observed))
    if quiet:
        print("\nEsperados que esta vez no aparecieron (no es un error):")
        for host in quiet:
            print(f"     {host}")
    if unknown:
        print("\nPedidos a los destinos sin motivo, según el registro del navegador:")
        log_dir = os.path.dirname(http_log)
        shown = set()
        for name in os.listdir(log_dir):
            with open(os.path.join(log_dir, name), encoding="utf-8", errors="replace") as f:
                for line in f:
                    if "uri=" in line and any(h in line for h in unknown):
                        uri = line.split("uri=", 1)[1].split()[0].rstrip("]")
                        if uri not in shown:
                            shown.add(uri)
                            print(f"     {uri}")
        if not shown:
            print("     (el registro no los muestra)")
        print(f"\nFALLA: {len(unknown)} destino(s) sin motivo registrado en tests/expected-connections.json")
        sys.exit(1)
    print("\nOK: todas las conexiones tienen un motivo registrado")


if __name__ == "__main__":
    main()
