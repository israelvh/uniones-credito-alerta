import pandas as pd
import pytest

from app.analisis import (cambio_de_grupo, cargar, cartera_en_un_anio,
                          concentracion_imor, descontar_inflacion,
                          mayor_aumento_vencida, nombre_periodo, restar_meses)


def test_periodos():
    assert nombre_periodo(202609) == "sep-26"
    assert restar_meses(202609, 3) == 202606
    assert restar_meses(202601, 1) == 202512
    assert restar_meses(202609, 12) == 202509


def test_salto_de_septiembre_2026():
    instituciones, _ = cargar()
    excluida, aumento, series = concentracion_imor(instituciones, 202609)
    s = series.set_index("periodo")
    assert excluida.startswith("U")
    assert aumento == pytest.approx(1583.2, abs=0.1)
    assert s.loc[202606, "con_todas"] == pytest.approx(4.92, abs=0.01)
    assert s.loc[202609, "con_todas"] == pytest.approx(7.64, abs=0.01)
    assert s.loc[202606, "sin_la_mayor"] == pytest.approx(3.94, abs=0.01)
    assert s.loc[202609, "sin_la_mayor"] == pytest.approx(3.73, abs=0.01)
    assert s.loc[202606, "mediana"] == pytest.approx(4.85, abs=0.01)
    assert s.loc[202609, "mediana"] == pytest.approx(5.40, abs=0.01)


def test_sin_periodo_anterior_no_falla():
    tabla = pd.DataFrame([{"periodo": 202601, "institucion": "U01", "cartera_vencida": 1.0}])
    assert mayor_aumento_vencida(tabla, 202601) == (None, 0.0)


def test_cambio_de_grupo_2016_a_2026():
    instituciones, _ = cargar()
    g = cambio_de_grupo(instituciones, 201601, 202609)
    assert (g["al_inicio"], g["al_final"]) == (94, 59)
    assert (g["siguen"], g["salieron"], g["nuevas"]) == (58, 36, 1)
    assert g["imor_salieron"] == pytest.approx(31.73, abs=0.01)
    assert g["imor_al_final"] == pytest.approx(5.40, abs=0.01)


def test_cartera_en_un_anio():
    instituciones, _ = cargar()
    c = cartera_en_un_anio(instituciones, 202609)
    assert (c["antes"], c["mismas"]) == (202509, 59)
    assert c["total"] == pytest.approx((52628.1, 53783.8), abs=0.1)
    assert c["total_mismas"] == pytest.approx((51149.9, 53783.8), abs=0.1)
    assert c["sin_vencida_mismas"] == pytest.approx((49075.3, 49675.1), abs=0.1)
    assert descontar_inflacion(2.196, 3.45) == pytest.approx(-1.21, abs=0.01)
    assert cartera_en_un_anio(instituciones, 201612) is None
