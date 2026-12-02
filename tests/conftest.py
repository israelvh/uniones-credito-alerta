"""Enciende un servidor de prueba (base temporal) y unas IA de mentira.

Las IA de mentira (Ollama y la de internet) permiten probar sin modelo ni token: guarda lo que recibe y
contesta siempre lo mismo.
"""
import json
import os
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
import uvicorn

from app.api import api

RESPUESTA_IA = "La Comisión puede revocar la autorización en varios casos."


@pytest.fixture(scope="session")
def peticiones_ia():
    return []


@pytest.fixture(scope="session", autouse=True)
def ollama_de_mentira(peticiones_ia):
    class Contesta(BaseHTTPRequestHandler):
        def do_POST(self):
            largo = int(self.headers["Content-Length"])
            peticion = json.loads(self.rfile.read(largo))
            peticion["ruta"] = self.path
            peticion["autorizacion"] = self.headers.get("Authorization")
            peticiones_ia.append(peticion)
            texto = os.environ.get("UC_PRUEBA_RESPUESTA", RESPUESTA_IA)
            mensaje = {"message": {"content": texto}}
            if self.path.startswith("/v1/"):  # formato de Groq y Hugging Face
                mensaje = {"choices": [mensaje]}
            cuerpo = json.dumps(mensaje).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def log_message(self, *_):
            pass

    falso = ThreadingHTTPServer(("127.0.0.1", 0), Contesta)
    threading.Thread(target=falso.serve_forever, daemon=True).start()
    os.environ["UC_OLLAMA_URL"] = f"http://127.0.0.1:{falso.server_address[1]}"
    # Nunca se usa el token real ni se sale a internet durante las pruebas.
    os.environ["UC_HF_URL"] = f"http://127.0.0.1:{falso.server_address[1]}/v1"
    os.environ["UC_GROQ_URL"] = os.environ["UC_HF_URL"]
    os.environ["HF_TOKEN"] = "token-de-prueba"
    os.environ.pop("GROQ_API_KEY", None)
    os.environ["UC_ENV"] = "no-hay-archivo-env-en-las-pruebas"
    yield
    falso.shutdown()


@pytest.fixture(scope="session", autouse=True)
def servidor(tmp_path_factory):
    os.environ["UC_DB"] = str(tmp_path_factory.mktemp("db") / "consultas.db")
    with socket.socket() as libre:
        libre.bind(("127.0.0.1", 0))
        puerto = libre.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(api, host="127.0.0.1", port=puerto,
                                           log_level="warning"))
    hilo = threading.Thread(target=server.run, daemon=True)
    hilo.start()
    limite = time.time() + 15
    while not server.started:
        assert time.time() < limite, "el servidor de prueba no encendió"
        time.sleep(0.05)
    os.environ["UC_API_URL"] = f"http://127.0.0.1:{puerto}"
    yield
    server.should_exit = True
    hilo.join(5)
