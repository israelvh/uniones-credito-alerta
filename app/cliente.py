"""Lo que usa la pantalla para pedirle datos al servidor."""
import os

import httpx

URL = "http://127.0.0.1:8000"


class ErrorServidor(Exception):
    """No hubo respuesta útil del servidor."""


class ErrorEntrada(ErrorServidor):
    """El servidor rechazó lo que se le envió; el mensaje es para el usuario."""


def pedir(metodo, ruta, **opciones):
    base = os.environ.get("UC_API_URL", URL)
    try:
        respuesta = httpx.request(metodo, base + ruta, timeout=120,
                                  trust_env=False, **opciones)
    except httpx.HTTPError:
        raise ErrorServidor(
            f"No se pudo conectar con el servidor ({base}). Enciéndelo en otra "
            "terminal con: uvicorn app.api:api --port 8000") from None
    if respuesta.status_code in (404, 422):
        raise ErrorEntrada(respuesta.json().get("detalle", "Entrada no válida."))
    if respuesta.status_code >= 400:
        raise ErrorServidor(f"El servidor respondió con error {respuesta.status_code}.")
    return respuesta.json()
