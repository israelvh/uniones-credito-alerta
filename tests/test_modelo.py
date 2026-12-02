import pandas as pd
import pytest

from app.analisis import cargar
from app.modelo import COLUMNAS, entrenar_final, evaluar, predecir, preparar


@pytest.fixture(scope="module")
def datos():
    instituciones, _ = cargar()
    return preparar(instituciones)


def test_variables_completas_y_ultimo_trimestre_sin_resultado(datos):
    assert not datos[COLUMNAS].isna().any().any()
    assert datos[datos.periodo == datos.periodo.max()]["sube"].isna().all()


def test_la_prueba_usa_trimestres_posteriores_al_entrenamiento(datos):
    ev = evaluar(datos)
    conocidos = datos.dropna(subset=["sube"])
    antes = conocidos[conocidos.n < ev["prueba"].n.min()]
    assert len(antes) == ev["entreno"]
    assert ev["prueba"].n.nunique() == 8
    assert ev["matriz"].sum() == len(ev["prueba"])
    assert ev["resultados"]["Exactitud"].between(0, 1).all()


def test_prediccion_y_entrada_invalida(datos):
    modelo = entrenar_final(datos)
    ultimo = datos.periodo.max()
    clave = datos[datos.periodo == ultimo].institucion.iloc[0]
    senal, _ = predecir(modelo, datos, clave, ultimo)
    assert 0 <= senal <= 1
    with pytest.raises(ValueError):
        predecir(modelo, datos, "NO-EXISTE", ultimo)


def test_el_resultado_exige_trimestre_siguiente_consecutivo():
    base = {"activo": 100, "cartera_total": 50, "resultado_neto": 1,
            "estimacion_preventiva": -2, "icor": 100, "capital_activo": 20}
    periodos = [202403, 202406, 202409, 202412, 202503, 202509]  # falta 202506
    tabla = pd.DataFrame([dict(base, periodo=p, institucion="U01", imor=i)
                          for i, p in enumerate(periodos, start=1)])
    filas = preparar(tabla)
    assert list(filas.periodo) == [202503]  # única con un año seguido
    assert pd.isna(filas.sube.iloc[0])


def test_lista_de_prioridad_ordenada_y_comparada():
    from app.analisis import cargar
    from app.modelo import (acierto_prioridad, entrenar_final, evaluar,
                            preparar, prioridad)
    filas = preparar(cargar()[0])
    lista = prioridad(entrenar_final(filas), filas, int(filas["periodo"].max()))
    assert len(lista) == 10
    assert lista["senal"].is_monotonic_decreasing
    acierto = acierto_prioridad(evaluar(filas)["prueba"])
    assert all(0 <= v <= 10 for v in acierto.values())
    assert acierto["modelo"] > acierto["azar"]
