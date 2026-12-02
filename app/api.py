"""Servidor (API).  Uso:  uvicorn app.api:api --host 127.0.0.1 --port 8000

Aquí viven el modelo y la consulta de documentos: valida lo que llega, calcula y guarda cada consulta.
Los errores siempre responden {"detalle": "mensaje en español"}.
"""
from functools import lru_cache
from typing import Annotated

from fastapi import FastAPI, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StringConstraints
from starlette.exceptions import HTTPException

from app import base, documentos, ia_linea, ia_local, nota
from app.analisis import cargar, cargar_nombres, nombre_periodo, restar_meses
from app.modelo import (VARIABLES, acierto_prioridad, entrenar_final, evaluar,
                        predecir, preparar, prioridad)

AVISO = ("Estimación propia con datos de la CNBV. No es un dato ni una "
         "calificación de la CNBV; su acierto es limitado.")
AVISO_DOCUMENTOS = ("La respuesta la redacta una IA y puede equivocarse: "
                    "compruébela con los pasajes citados.")
SIN_PASAJES = ("No encontré en los documentos un pasaje sobre eso. Pruebe con "
               "otras palabras; solo se consulta la Ley de Uniones de Crédito y "
               "las notas del boletín.")
MENSAJES = {
    "pregunta": "Escriba una pregunta de 3 a 300 caracteres.",
    "institucion": "Indique la institución: su clave (ej. U06) o su nombre.",
    "periodo": "El periodo debe ser un número con año y mes (AAAAMM), ej. 202609.",
    "limite": "El límite debe ser un número entre 1 y 100.",
}

api = FastAPI(title="Alerta de morosidad en uniones de crédito", version="1.0")


class Consulta(BaseModel):
    institucion: str = Field(min_length=1, max_length=120)
    periodo: int


class Pregunta(BaseModel):
    pregunta: Annotated[str, StringConstraints(strip_whitespace=True,
                                               min_length=3, max_length=300)]


@api.exception_handler(RequestValidationError)
async def entrada_invalida(_, error):
    campos = {str(e["loc"][-1]) for e in error.errors()}
    detalle = " ".join(MENSAJES[c] for c in sorted(campos) if c in MENSAJES)
    return JSONResponse(status_code=422, content={
        "detalle": detalle or "La petición no tiene el formato esperado."})


@api.exception_handler(HTTPException)
async def error_controlado(_, error):
    return JSONResponse(status_code=error.status_code,
                        content={"detalle": error.detail})


@lru_cache
def servicio():
    """Datos y modelo: se preparan una sola vez, en la primera petición."""
    instituciones, _ = cargar()
    filas = preparar(instituciones)
    return {
        "instituciones": instituciones,
        "claves": set(instituciones["institucion"]),
        "nombres": cargar_nombres(),
        "filas": filas,
        "evaluacion": evaluar(filas),
        "modelo": entrenar_final(filas),
    }


def buscar_institucion(texto):
    """Acepta la clave (U06) o el nombre exacto, sin importar mayúsculas."""
    s, texto = servicio(), texto.strip()
    if texto.upper() in s["claves"]:
        return texto.upper()
    iguales = [c for c, n in s["nombres"].items() if n.casefold() == texto.casefold()]
    if len(iguales) == 1:
        return iguales[0]
    raise HTTPException(404, f"No existe la institución «{texto}». Use su clave "
                             "(ej. U06) o su nombre exacto.")


def validar_periodo(periodo):
    filas = servicio()["filas"]
    primero, ultimo = int(filas["periodo"].min()), int(filas["periodo"].max())
    if periodo % 100 not in (3, 6, 9, 12):
        raise HTTPException(422, "El modelo trabaja por trimestres: use un mes "
                                 "03, 06, 09 o 12 (ej. 202609).")
    if not primero <= periodo <= ultimo:
        raise HTTPException(422, f"Solo hay datos para el modelo de {primero} a {ultimo}.")


def con_nombre(clave):
    return servicio()["nombres"].get(clave, clave)


@api.get("/api/salud")
def salud():
    return {"estado": "ok"}


@api.post("/api/alerta")
def alerta(consulta: Consulta):
    """Estima si el IMOR subirá el trimestre siguiente y guarda la consulta."""
    clave = buscar_institucion(consulta.institucion)
    validar_periodo(consulta.periodo)
    s = servicio()
    try:
        senal, fila = predecir(s["modelo"], s["filas"], clave, consulta.periodo)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    respuesta = {
        "institucion": clave,
        "nombre": con_nombre(clave),
        "periodo": consulta.periodo,
        "imor": float(fila["imor"]),
        "senal": senal,
        "estimacion": "Sube" if senal > 0.5 else "No sube",
    }
    respuesta.update(base.guardar(respuesta))
    respuesta["periodo_estimado"] = restar_meses(consulta.periodo, -3)
    # Si ya se sabe qué pasó, ese caso formó parte del entrenamiento final.
    respuesta["usado_para_entrenar"] = bool(fila["sube"] == fila["sube"])
    respuesta["aviso"] = AVISO
    return respuesta


@api.post("/api/documentos")
def preguntar_documentos(consulta: Pregunta):
    """Busca el pasaje y pide a la IA local que responda solo con él."""
    pasajes = documentos.buscar(consulta.pregunta)
    salida = {"pregunta": consulta.pregunta, "encontrado": bool(pasajes),
              "respuesta": None, "ia_error": None, "modelo": None,
              "aviso": AVISO_DOCUMENTOS, "fuentes": []}
    if not pasajes:  # sin pasaje no se llama a la IA: evita que invente
        salida["respuesta"] = SIN_PASAJES
        return salida
    usado = None
    try:  # la IA redacta solo con el pasaje mejor puntuado por la búsqueda
        salida["respuesta"] = ia_local.responder(consulta.pregunta, pasajes[0])
        salida["modelo"] = ia_local.modelo()
        if ia_local.NO_ESTA.rstrip(".").lower() not in salida["respuesta"].lower():
            usado = 0
    except ia_local.ErrorIA as error:
        salida["ia_error"] = str(error)
    # La cita la pone el programa (es el pasaje que se entregó), no la IA.
    salida["fuentes"] = [
        {"documento": p["documento"], "lugar": p["lugar"], "pagina": p["pagina"],
         "pagina_final": p["pagina_final"], "texto": p["texto"],
         "incompleto": p["incompleto"], "lista_larga": p["lista_larga"],
         "usado": n == usado}
        for n, p in enumerate(pasajes)]
    return salida


@api.get("/api/nota/proveedor")
def proveedor_de_la_nota():
    return {"proveedor": ia_linea.proveedor()["nombre"], "modelo": ia_linea.modelo()}


@api.post("/api/nota")
def nota_de_revision(consulta: Consulta):
    """La IA en línea redacta una nota con las cifras de una unión."""
    clave = buscar_institucion(consulta.institucion)
    validar_periodo(consulta.periodo)
    filas = nota.ficha(servicio()["instituciones"], clave, consulta.periodo)
    if not filas or filas[-1]["Trimestre"] != nombre_periodo(consulta.periodo):
        raise HTTPException(422, "La institución no reportó en ese trimestre.")
    enviado = nota.texto_para_ia(con_nombre(clave), filas)
    salida = {"institucion": clave, "nombre": con_nombre(clave),
              "periodo": consulta.periodo, "filas": filas, "nota": None,
              "ia_error": None, "modelo": ia_linea.modelo(), "cifras_no_vistas": []}
    try:
        salida["nota"] = ia_linea.redactar(enviado)
        salida["cifras_no_vistas"] = nota.cifras_no_vistas(salida["nota"], enviado)
    except ia_linea.ErrorIA as error:
        salida["ia_error"] = str(error)
    return salida


@api.get("/api/consultas")
def consultas(limite: int = Query(20, ge=1, le=100)):
    return base.recientes(limite)


@api.get("/api/prioridad")
def lista_prioridad():
    s = servicio()
    periodo = int(s["filas"]["periodo"].max())
    lista = prioridad(s["modelo"], s["filas"], periodo)
    return {
        "periodo": periodo,
        "periodo_estimado": restar_meses(periodo, -3),
        "con_datos": int((s["filas"]["periodo"] == periodo).sum()),
        "lista": [{"institucion": f.institucion, "nombre": con_nombre(f.institucion),
                   "imor": float(f.imor), "senal": float(f.senal)}
                  for f in lista.itertuples()],
    }


@api.get("/api/historial/{institucion}")
def historial(institucion: str):
    """Qué estimó y qué pasó en los trimestres que no usó para entrenar."""
    clave = buscar_institucion(institucion)
    prueba = servicio()["evaluacion"]["prueba"]
    return [{"periodo": nombre_periodo(f.periodo),
             "estimo": "Sube" if f.senal > 0.5 else "No sube",
             "paso": "Sube" if f.sube == 1 else "No sube"}
            for f in prueba[prueba["institucion"] == clave].itertuples()]


@api.get("/api/modelo")
def medidas_del_modelo():
    s = servicio()
    evaluacion = s["evaluacion"]
    importancia = sorted(zip(s["modelo"].feature_importances_, VARIABLES.values()),
                         reverse=True)[:5]
    return {
        "entreno": evaluacion["entreno"],
        "prueba": len(evaluacion["prueba"]),
        "resultados": evaluacion["resultados"].round(3).to_dict("records"),
        "matriz": evaluacion["matriz"].tolist(),
        "acierto_prioridad": acierto_prioridad(evaluacion["prueba"]),
        "importancia": [{"variable": n, "peso": float(v)} for v, n in importancia],
    }
