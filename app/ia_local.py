"""IA local: Qwen servido por Ollama en esta misma computadora.
"""
import os

import httpx

NO_ESTA = "El texto no lo dice."
RESPONDER = (
    "Responde en español usando ÚNICAMENTE el texto que se te da, en 2 a 5 "
    "oraciones. No agregues casos, cifras ni condiciones que no estén escritos. "
    "No juntes dos puntos distintos en uno. Si el texto tiene una lista de más "
    "de cinco puntos, menciona solo algunos como ejemplos y di que la lista "
    f"completa está en el texto. Si el texto no contesta la pregunta, di: {NO_ESTA}")


class ErrorIA(Exception):
    """Ollama no respondió; el mensaje es para el usuario."""


def modelo():
    return os.environ.get("UC_OLLAMA_MODELO", "qwen2.5:3b")


def responder(pregunta, pasaje):
    """Redacta usando un solo pasaje, así no puede mezclar artículos."""
    cuerpo = {
        "model": modelo(),
        "stream": False,
        "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 400},
        "messages": [
            {"role": "system", "content": RESPONDER},
            {"role": "user", "content":
                f"Texto ({pasaje['documento']}, {pasaje['lugar']}):\n"
                f"{pasaje['texto']}\n\nPregunta: {pregunta}"},
        ],
    }
    url = os.environ.get("UC_OLLAMA_URL", "http://127.0.0.1:11434")
    try:
        r = httpx.post(url + "/api/chat", json=cuerpo, timeout=100, trust_env=False)
        r.raise_for_status()
        texto = r.json()["message"]["content"].strip()
    except (httpx.HTTPError, KeyError, ValueError):
        raise ErrorIA(
            f"La IA local no respondió. Revisa que Ollama esté abierto y que "
            f"exista el modelo {modelo()} (ollama list).") from None
    if not texto:
        raise ErrorIA("La IA local devolvió una respuesta vacía. Intenta de nuevo.")
    return texto
