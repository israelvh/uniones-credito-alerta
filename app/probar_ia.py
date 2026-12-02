"""Prueba la consulta de documentos con la IA real.  Uso:  python -m app.probar_ia

No necesita el servidor encendido; sí Ollama abierto. Imprime qué pasaje se usó
y qué contestó el modelo, para compararlo con el documento.
"""
import time

from app import documentos, ia_local

PREGUNTAS = [
    "¿Por qué causas se puede revocar la autorización de una unión de crédito?",
    "¿Cuántas uniones estaban en operación al cierre de septiembre de 2026?",
    "¿Cuál es el capital mínimo que debe tener una unión de crédito?",
    "¿Qué operaciones están prohibidas a las uniones de crédito?",
]

if __name__ == "__main__":
    for pregunta in PREGUNTAS:
        pasaje = documentos.buscar(pregunta)[0]
        print(f"\n=== {pregunta}\nPasaje usado: {pasaje['lugar']}")
        inicio = time.time()
        try:
            print(ia_local.responder(pregunta, pasaje))
        except ia_local.ErrorIA as error:
            print(error)
        print(f"({time.time() - inicio:.0f} s)")
