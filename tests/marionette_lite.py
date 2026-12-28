"""Cliente mínimo del protocolo Marionette de Firefox, solo con la biblioteca
estándar de Python, y utilidades para lanzar BrowseMe con un perfil descartable.

Marionette es la interfaz de automatización que ya trae el navegador. Los
mensajes van por TCP como "<longitud>:<json>".
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time


class MarionetteError(Exception):
    def __init__(self, error, message):
        super().__init__(f"{error}: {message}")
        self.error = error
        self.message = message


class Marionette:
    def __init__(self, port, timeout=120):
        deadline = time.time() + timeout
        last = None
        while True:
            try:
                self.sock = socket.create_connection(("127.0.0.1", port), timeout=5)
                self.sock.settimeout(120)
                self._buf = b""
                hello = self._read()
                if hello.get("marionetteProtocol") != 3:
                    raise RuntimeError(f"saludo inesperado de Marionette: {hello}")
                break
            except (OSError, RuntimeError) as exc:  # todavía no escucha
                last = exc
                if time.time() > deadline:
                    raise RuntimeError(f"Marionette no respondió en {timeout}s: {last}")
                time.sleep(0.5)
        self._id = 0

    def _read(self):
        while b":" not in self._buf:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise OSError("Marionette cerró la conexión")
            self._buf += chunk
        length, _, rest = self._buf.partition(b":")
        length = int(length)
        while len(rest) < length:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise OSError("Marionette cerró la conexión")
            rest += chunk
        self._buf = rest[length:]
        return json.loads(rest[:length].decode("utf-8"))

    def send(self, command, params=None):
        self._id += 1
        payload = json.dumps([0, self._id, command, params or {}]).encode("utf-8")
        self.sock.sendall(str(len(payload)).encode() + b":" + payload)
        while True:
            msg = self._read()
            if isinstance(msg, list) and msg[0] == 1 and msg[1] == self._id:
                _, _, error, result = msg
                if error:
                    raise MarionetteError(error.get("error"), error.get("message"))
                if isinstance(result, dict) and set(result) == {"value"}:
                    return result["value"]
                return result

    def new_session(self):
        return self.send("WebDriver:NewSession", {"capabilities": {"alwaysMatch": {}}})

    def navigate(self, url):
        return self.send("WebDriver:Navigate", {"url": url})

    def set_context(self, context):
        return self.send("Marionette:SetContext", {"value": context})

    def execute(self, script, args=None):
        return self.send("WebDriver:ExecuteScript", {"script": script, "args": args or []})

    def chrome(self, script, args=None):
        """Ejecuta un script con privilegios del navegador (no de la página)."""
        self.set_context("chrome")
        try:
            return self.execute(script, args)
        finally:
            self.set_context("content")

    def quit(self):
        try:
            self.send("Marionette:Quit", {"flags": ["eForceQuit"]})
        except (OSError, MarionetteError):
            pass


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def write_prefs(profile, prefs):
    with open(os.path.join(profile, "user.js"), "w", encoding="utf-8") as f:
        for key, value in prefs.items():
            f.write(f"user_pref({json.dumps(key)}, {json.dumps(value)});\n")


class Browser:
    """Lanza el navegador sin ventana, con un perfil nuevo que se borra al salir."""

    def __init__(self, binary, prefs=None, marionette=True, extra_env=None):
        self.binary = os.path.abspath(binary)
        if not os.path.isfile(self.binary):
            sys.exit(f"no existe el ejecutable: {self.binary}")
        self.profile = tempfile.mkdtemp(prefix="browseme-test-")
        self.port = free_port() if marionette else None
        all_prefs = dict(prefs or {})
        args = [self.binary, "-headless", "-no-remote", "-profile", self.profile]
        if marionette:
            all_prefs["marionette.port"] = self.port
            args += ["-marionette", "-remote-allow-system-access"]
        write_prefs(self.profile, all_prefs)
        env = dict(os.environ)
        env.update(extra_env or {})
        self.log = open(os.path.join(self.profile, "browser.log"), "wb")
        self.proc = subprocess.Popen(args, env=env, stdout=self.log, stderr=subprocess.STDOUT)

    def connect(self):
        client = Marionette(self.port)
        client.new_session()
        return client

    def output(self):
        self.log.flush()
        with open(self.log.name, "rb") as f:
            return f.read().decode("utf-8", "replace")

    def close(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        self.log.close()
        shutil.rmtree(self.profile, ignore_errors=True)
