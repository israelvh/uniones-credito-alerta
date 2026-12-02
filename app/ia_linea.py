"""IA en línea: un modelo servido por internet (Groq o Hugging Face).

Si hay GROQ_API_KEY se usa Groq; si no, Hugging Face con HF_TOKEN. Las claves se
leen de variables de entorno o del archivo .env del proyecto, que no se sube a
GitHub. Solo se envían cifras públicas de la CNBV.
"""
import os
import re
from pathlib import Path

import httpx

ENV = Path(__file__).resolve().parent.parent / ".env"
# Los dos aceptan el mismo formato de petición (chat/completions).
GROQ = {
    "nombre": "Groq", "variable": "GROQ_API_KEY",
    "url": "https://api.groq.com/openai/v1", "env_url": "UC_GROQ_URL",
    "modelo": "openai/gpt-oss-20b", "env_modelo": "UC_GROQ_MODELO",
    # El modelo razona antes de responder: poco razonamiento y espacio suficiente.
    "opciones": {"max_completion_tokens": 2000, "reasoning_effort": "low",
                 "include_reasoning": False},
}
HUGGING_FACE = {
    "nombre": "Hugging Face", "variable": "HF_TOKEN",
    "url": "https://router.huggingface.co/v1", "env_url": "UC_HF_URL",
    "modelo": "meta-llama/Llama-3.1-8B-Instruct:cheapest", "env_modelo": "UC_HF_MODELO",
    "opciones": {"max_tokens": 450},
}
# «2 244.5» (espacio de millares) se deja como en los datos: «2,244.5».
MILLARES = re.compile(r"(?<=\d)(?:[\u00a0\u202f\u2009](?=\d{3}(?!\d))| (?=\d{3}\.\d))")
# Tipografía que algunos modelos usan y que confunde la revisión de cifras.
SIGNOS = str.maketrans({"\u2010": "-", "\u2011": "-", "\u2212": "-",
                        "\u00a0": " ", "\u202f": " ", "\u2009": " "})
INSTRUCCIONES = (
    "Eres analista de uniones de crédito. Escribe en español una nota de "
    "revisión de máximo 150 palabras con tres apartados: «Qué cambió», «Qué "
    "revisar» y «Qué no dicen estos datos» (una o dos frases sobre lo que no "
    "puede saberse solo con estas cifras, como las causas). IMOR es morosidad (más alto es peor); ICOR es "
    "cobertura de la cartera vencida y ICAP es capitalización: capital frente "
    "a los activos con riesgo, no frente a la cartera vencida (en ambos, más "
    "alto es mejor). Usa solo las cifras que se te dan, sin hacer cálculos. No "
    "inventes causas, umbrales ni mínimos regulatorios, y no recomiendes "
    "decisiones sobre la institución.")


class ErrorIA(Exception):
    """No hubo respuesta; el mensaje es para el usuario."""


def leer(variable, ruta=None):
    """Valor de la variable de entorno o, si no está, del archivo .env."""
    if os.environ.get(variable):
        return os.environ[variable].strip()
    ruta = Path(ruta or os.environ.get("UC_ENV") or ENV)
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8-sig").splitlines():
            nombre, _, valor = linea.partition("=")
            if nombre.replace("export ", "").strip() == variable:
                return valor.strip().strip("\"'")
    return ""


def proveedor():
    return GROQ if leer("GROQ_API_KEY") else HUGGING_FACE


def modelo():
    p = proveedor()
    return os.environ.get(p["env_modelo"], p["modelo"])


def motivo(nombre, codigo):
    return {
        401: f"{nombre} rechazó la clave. Revise el archivo .env.",
        402: f"No hay crédito disponible en {nombre}.",
        403: f"La clave no tiene permiso para usar el modelo en {nombre}.",
        404: f"{nombre} no encontró el modelo configurado.",
        429: f"{nombre} pide esperar: se alcanzó el límite de peticiones.",
    }.get(codigo, f"{nombre} respondió con error {codigo}.")


def redactar(texto):
    p = proveedor()
    clave = leer(p["variable"])
    if not clave:
        raise ErrorIA("Falta la clave: guarde GROQ_API_KEY (o HF_TOKEN) en el "
                      "archivo .env del proyecto.")
    cuerpo = {"model": modelo(), "temperature": 0.1, **p["opciones"],
              "messages": [{"role": "system", "content": INSTRUCCIONES},
                           {"role": "user", "content": texto}]}
    try:
        r = httpx.post(os.environ.get(p["env_url"], p["url"]) + "/chat/completions",
                       json=cuerpo, headers={"Authorization": f"Bearer {clave}"},
                       timeout=60, trust_env=False)
        if r.status_code >= 400:
            raise ErrorIA(motivo(p["nombre"], r.status_code))
        contenido = r.json()["choices"][0]["message"]["content"].strip()
    except (httpx.HTTPError, KeyError, IndexError, ValueError, AttributeError):
        raise ErrorIA("No hubo respuesta de la IA en línea. Revise su conexión "
                      "a internet e intente de nuevo.") from None
    if not contenido:
        raise ErrorIA("La IA en línea devolvió una respuesta vacía.")
    return MILLARES.sub(",", contenido).translate(SIGNOS)
