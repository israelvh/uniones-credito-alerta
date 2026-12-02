"""Prueba la IA en línea con la clave real.  Uso:  python -m app.probar_linea

Redacta la nota de la unión U06 con datos a septiembre de 2026. No imprime la clave.
"""
import time

from app import ia_linea, nota
from app.analisis import cargar, cargar_nombres

if __name__ == "__main__":
    instituciones, _ = cargar()
    nombre = cargar_nombres().get("U06", "U06")
    enviado = nota.texto_para_ia(nombre, nota.ficha(instituciones, "U06", 202609))
    print("--- LO QUE SE ENVÍA\n" + enviado)
    print(f"\n--- RESPUESTA DE {ia_linea.modelo()} ({ia_linea.proveedor()['nombre']})")
    inicio = time.time()
    try:
        respuesta = ia_linea.redactar(enviado)
        print(respuesta)
        print("\nCifras que no están en los datos:",
              nota.cifras_no_vistas(respuesta, enviado) or "ninguna")
    except ia_linea.ErrorIA as error:
        print(error)
    print(f"({time.time() - inicio:.0f} s)")
