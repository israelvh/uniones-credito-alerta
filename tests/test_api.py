"""Peticiones HTTP reales al servidor de prueba que enciende conftest.py."""
import os

import httpx
import pytest

from app.analisis import cargar


class Cliente:
    def get(self, ruta):
        return httpx.get(os.environ["UC_API_URL"] + ruta, timeout=60, trust_env=False)

    def post(self, ruta, json):
        return httpx.post(os.environ["UC_API_URL"] + ruta, json=json, timeout=60,
                          trust_env=False)


cliente = Cliente()


def pedir_alerta(institucion="U06", periodo=202609):
    return cliente.post("/api/alerta", json={"institucion": institucion, "periodo": periodo})


def test_consulta_valida_se_guarda_y_se_recupera():
    respuesta = pedir_alerta()
    assert respuesta.status_code == 200
    r = respuesta.json()
    assert r["institucion"] == "U06"
    assert 0 <= r["senal"] <= 1
    assert r["periodo_estimado"] == 202612
    assert r["usado_para_entrenar"] is False
    guardada = cliente.get("/api/consultas").json()[0]
    assert (guardada["id"], guardada["institucion"]) == (r["id"], "U06")


def test_acepta_el_nombre_sin_importar_mayusculas():
    assert pedir_alerta("protección patrimonial").json()["institucion"] == "U06"


@pytest.mark.parametrize("institucion, periodo, codigo, texto", [
    ("ZZZ", 202609, 404, "No existe"),
    ("", 202609, 422, "Indique la institución"),
    ("U06", "abc", 422, "AAAAMM"),
    ("U06", 202608, 422, "trimestres"),
    ("U06", 209912, 422, "Solo hay datos"),
])
def test_entradas_invalidas_se_rechazan_sin_guardar(institucion, periodo, codigo, texto):
    antes = cliente.get("/api/consultas?limite=100").json()
    respuesta = pedir_alerta(institucion, periodo)
    assert respuesta.status_code == codigo
    assert texto in respuesta.json()["detalle"]
    assert cliente.get("/api/consultas?limite=100").json() == antes


def test_institucion_sin_datos_en_ese_trimestre():
    instituciones, _ = cargar()
    activas = set(instituciones[instituciones["periodo"] == 202609]["institucion"])
    cerrada = sorted(set(instituciones["institucion"]) - activas)[0]
    respuesta = pedir_alerta(cerrada)
    assert respuesta.status_code == 422
    assert "No hay datos suficientes" in respuesta.json()["detalle"]


def test_prioridad_y_limite():
    lista = cliente.get("/api/prioridad").json()["lista"]
    assert len(lista) == 10
    assert [f["senal"] for f in lista] == sorted((f["senal"] for f in lista), reverse=True)
    assert cliente.get("/api/consultas?limite=0").status_code == 422
    assert cliente.get("/api/salud").json() == {"estado": "ok"}
