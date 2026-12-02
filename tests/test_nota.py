"""La nota de revisión (IA en línea), con un servicio de mentira."""
import os

import httpx

from app import ia_linea, nota


def pedir_nota(institucion="U06", periodo=202609):
    return httpx.post(os.environ["UC_API_URL"] + "/api/nota",
                      json={"institucion": institucion, "periodo": periodo},
                      timeout=60, trust_env=False)


def test_envia_cifras_publicas_con_el_token(peticiones_ia):
    r = pedir_nota().json()
    assert r["ia_error"] is None and r["nota"]
    assert [f["Trimestre"] for f in r["filas"]][::4] == ["sep-25", "sep-26"]
    assert r["filas"][-1]["IMOR %"] == "91.38"
    enviada = peticiones_ia[-1]
    assert enviada["ruta"] == "/v1/chat/completions"
    assert enviada["autorizacion"] == "Bearer token-de-prueba"
    texto = enviada["messages"][-1]["content"]
    assert "91.38" in texto and "Cambio de IMOR" in texto
    assert "token-de-prueba" not in str(r)


def test_senala_las_cifras_que_no_estan_en_los_datos(monkeypatch):
    monkeypatch.setenv("UC_PRUEBA_RESPUESTA", "El IMOR es 91,4% y bajará a 12.34%.")
    assert pedir_nota().json()["cifras_no_vistas"] == ["12.34"]


def test_comprobacion_de_cifras():
    enviado = "IMOR %: 7.64; Cartera mdp: 53,783.8; Trimestre: sep-26"
    bien = "1. IMOR de 7.64% (7,6) a sep-26 y cartera de 53,783.8 mdp."
    assert nota.cifras_no_vistas(bien, enviado) == []
    assert nota.cifras_no_vistas("Subió 2.05 puntos.", enviado) == ["2.05"]


def test_sin_token_avisa_y_entrega_los_datos(monkeypatch):
    monkeypatch.delenv("HF_TOKEN")
    respuesta = pedir_nota()
    assert respuesta.status_code == 200
    r = respuesta.json()
    assert r["nota"] is None and "Falta la clave" in r["ia_error"] and r["filas"]


def test_lee_la_clave_del_archivo_env(tmp_path, monkeypatch):
    monkeypatch.delenv("HF_TOKEN")
    archivo = tmp_path / ".env"
    archivo.write_text('OTRA=1\nHF_TOKEN="hf_ejemplo"\n')
    assert ia_linea.leer("HF_TOKEN", archivo) == "hf_ejemplo"
    assert ia_linea.leer("HF_TOKEN", tmp_path / "no_existe") == ""


def test_con_clave_de_groq_se_usa_groq(monkeypatch, peticiones_ia):
    assert pedir_nota().json()["modelo"].startswith("meta-llama")
    monkeypatch.setenv("GROQ_API_KEY", "clave-groq-de-prueba")
    monkeypatch.setenv("UC_PRUEBA_RESPUESTA", "ICAP de \u221256.07 en sep\u201126.")
    r = pedir_nota().json()
    assert r["modelo"] == "openai/gpt-oss-20b"
    assert r["nota"] == "ICAP de -56.07 en sep-26."
    enviada = peticiones_ia[-1]
    assert enviada["autorizacion"] == "Bearer clave-groq-de-prueba"
    assert enviada["reasoning_effort"] == "low" and "max_tokens" not in enviada
    assert "clave-groq-de-prueba" not in str(r)


def test_no_marca_las_cifras_con_espacio_de_millares(monkeypatch):
    monkeypatch.setenv("UC_PRUEBA_RESPUESTA",
                       "Cartera de 2\u202f244.5 a 2 400.8 mdp en sep-26.")
    r = pedir_nota().json()
    assert r["nota"] == "Cartera de 2,244.5 a 2,400.8 mdp en sep-26."
    assert r["cifras_no_vistas"] == []


def test_rechaza_institucion_o_periodo_no_validos():
    assert pedir_nota("ZZZ").status_code == 404
    assert pedir_nota(periodo=202608).status_code == 422
