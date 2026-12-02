"""La consulta de documentos, por HTTP y con un Ollama de mentira."""
import os

import httpx
import pytest

from app import documentos


def preguntar(texto):
    return httpx.post(os.environ["UC_API_URL"] + "/api/documentos",
                      json={"pregunta": texto}, timeout=60, trust_env=False)


def test_la_ley_se_parte_en_sus_articulos():
    articulos = [f["articulo"] for f in documentos.fragmentos_ley()]
    assert {str(n) for n in range(1, 146)} <= set(articulos)


def test_responde_y_cita_el_articulo_y_la_pagina(peticiones_ia):
    r = preguntar("¿Por qué causas se puede revocar la autorización?").json()
    assert r["encontrado"] and r["ia_error"] is None
    usada = r["fuentes"][0]
    assert usada["usado"] and usada["lugar"] == "Artículo 97"
    assert usada["pagina"] == 34 and "revocación" in usada["texto"]
    assert sum(f["usado"] for f in r["fuentes"]) == 1
    # Para redactar, la IA recibe solo el artículo elegido, no los demás.
    enviado = peticiones_ia[-1]["messages"][-1]["content"]
    assert "Artículo 97" in enviado and "causas se puede revocar" in enviado
    assert "Artículo 98 Bis.-" not in enviado


@pytest.mark.parametrize("pregunta, lugar", [
    ("¿Por qué causas se puede revocar la autorización?", "Artículo 97"),
    ("¿Cuál es el capital mínimo que debe tener una unión de crédito?", "Artículo 18"),
    ("¿Qué operaciones están prohibidas a las uniones de crédito?", "Artículo 103"),
    ("¿Cuántas uniones estaban en operación en septiembre de 2026?", "hoja Notas, fila 8"),
])
def test_la_busqueda_pone_primero_el_pasaje_correcto(pregunta, lugar):
    assert documentos.buscar(pregunta)[0]["lugar"] == lugar


def test_avisa_de_listas_largas_y_de_articulos_cortados():
    corto = preguntar("¿Qué dice el artículo 18?").json()["fuentes"][0]
    assert not corto["lista_larga"] and not corto["incompleto"]
    largo = preguntar("¿Qué operaciones están prohibidas?").json()["fuentes"][0]
    assert largo["lugar"] == "Artículo 103"
    assert largo["lista_larga"] and largo["incompleto"]


def test_si_el_texto_no_lo_dice_no_se_cita(monkeypatch):
    monkeypatch.setenv("UC_PRUEBA_RESPUESTA", "El texto no lo dice.")
    r = preguntar("¿Por qué causas se puede revocar la autorización?").json()
    assert r["fuentes"] and not any(f["usado"] for f in r["fuentes"])


def test_el_nombre_de_un_capitulo_no_se_pega_al_articulo_anterior():
    art96 = [f["texto"] for f in documentos.fragmentos_ley() if f["articulo"] == "96"]
    assert "De la revocación y liquidación" not in " ".join(art96)


def test_encuentra_el_dato_del_boletin():
    r = preguntar("¿Cuántas uniones estaban en operación en septiembre de 2026?").json()
    assert r["fuentes"][0]["lugar"] == "hoja Notas, fila 8"
    assert "61 entidades" in r["fuentes"][0]["texto"]


def test_si_no_hay_pasaje_no_llama_a_la_ia(peticiones_ia):
    antes = len(peticiones_ia)
    r = preguntar("¿Cuál es la receta de los tamales?").json()
    assert not r["encontrado"] and r["fuentes"] == []
    assert len(peticiones_ia) == antes


def test_con_ollama_apagado_entrega_los_pasajes(monkeypatch):
    monkeypatch.setenv("UC_OLLAMA_URL", "http://127.0.0.1:9")
    respuesta = preguntar("¿Qué dice el artículo 18?")
    r = respuesta.json()
    assert respuesta.status_code == 200
    assert r["respuesta"] is None and "Ollama" in r["ia_error"]
    assert r["fuentes"][0]["lugar"] == "Artículo 18"


@pytest.mark.parametrize("texto", ["", "   ", "ab", "x" * 301])
def test_rechaza_una_pregunta_vacia_o_demasiado_larga(texto):
    r = preguntar(texto)
    assert r.status_code == 422
    assert "3 a 300" in r.json()["detalle"]
