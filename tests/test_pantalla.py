from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app" / "streamlit_app.py")


def abrir():
    return AppTest.from_file(APP, default_timeout=60).run()


def test_la_pantalla_carga_sin_errores():
    at = abrir()
    assert not at.exception
    assert at.metric[1].value == "7.64%"


def test_filtros_institucion_indicador_y_primer_anio():
    at = abrir()
    at.sidebar.selectbox[0].select("U01").run()
    for indicador in ("cartera_total", "resultado_neto", "icor"):
        at.main.selectbox[0].select(indicador).run()
        assert not at.exception
    at.sidebar.select_slider[0].set_range(2016, 2016).run()
    assert not at.exception


def test_pestana_del_modelo_responde_al_cambiar_institucion():
    at = abrir()
    at.selectbox(key="clave_modelo").select("U01")
    at.button[0].click().run()
    assert not at.exception
    assert any("consulta guardada" in texto.value for texto in at.markdown)


def test_entrada_invalida_muestra_mensaje_y_no_falla():
    at = abrir()
    at.text_input(key="periodo_modelo").input("abc")
    at.button[0].click().run()
    assert not at.exception
    assert any("AAAAMM" in aviso.value for aviso in at.warning)


def test_con_el_servidor_apagado_avisa_y_las_graficas_siguen(monkeypatch):
    monkeypatch.setenv("UC_API_URL", "http://127.0.0.1:9")
    at = abrir()
    assert not at.exception
    assert any("No se pudo conectar" in error.value for error in at.error)
    assert at.metric[1].value == "7.64%"


def test_sector_advierte_que_cambia_el_grupo_de_uniones():
    at = abrir()
    assert any("no es el mismo grupo" in aviso.value for aviso in at.warning)
    assert any("**94** uniones" in texto.value for texto in at.markdown)


def test_la_alerta_se_presenta_como_orden_de_revision():
    at = abrir()
    assert any("de cada 10 señaladas" in texto.value for texto in at.markdown)
    assert any("no un pronóstico" in aviso.value for aviso in at.warning)


def test_sector_muestra_la_cartera_sin_pronosticar():
    at = abrir()
    assert any("No es un pronóstico" in c.value for c in at.caption)
    assert any("son aumento de cartera vencida" in m.value for m in at.markdown)
    at.sidebar.select_slider[0].set_range(2016, 2016).run()
    assert not at.exception
    assert any("un año antes" in i.value for i in at.info)


def test_pregunta_a_los_documentos_desde_la_pantalla():
    at = abrir()
    at.text_input(key="pregunta").input("¿Por qué causas se puede revocar la autorización?")
    boton = next(b for b in at.button if b.label == "Preguntar")
    boton.click().run()
    assert not at.exception
    assert any("revocar la autorización en varios casos" in m.value for m in at.markdown)
    assert any("lista larga" in w.value for w in at.warning)
    assert any(m.value.startswith("**Fuente:**") and "Artículo 97" in m.value
               for m in at.markdown)
    assert any("Artículo 97 · páginas 34–35" in e.label for e in at.expander)


def test_redacta_la_nota_desde_la_pantalla():
    at = abrir()
    at.selectbox(key="clave_modelo").select("U06")
    next(b for b in at.button if b.label == "Consultar y guardar").click().run()
    at.button(key="redactar_nota").click().run()
    assert not at.exception
    assert any("Es un borrador" in c.value for c in at.caption)
    assert any(m.value == "**Datos enviados** (para comprobar la nota)" for m in at.markdown)
