from pathlib import Path

import pandas as pd
import pytest

from app.etl import agregar_indicadores, claves_anonimas

SECTOR = Path(__file__).resolve().parent.parent / "datos" / "procesados" / "indicadores_sector.csv"


def test_indicadores_con_cifras_conocidas():
    fila = pd.DataFrame([{
        "activo": 200, "cartera_total": 100, "cartera_vencida": 5,
        "estimacion_preventiva": -4, "capital_contable": 40, "capital_neto": 30,
        "activos_riesgo_credito": 100, "activos_riesgo_mercado": 50,
    }])
    r = agregar_indicadores(fila).iloc[0]
    assert r.imor == pytest.approx(5)
    assert r.icor == pytest.approx(80)
    assert r.icap == pytest.approx(20)
    assert r.capital_activo == pytest.approx(20)


def test_sin_cartera_vencida_la_cobertura_queda_vacia():
    fila = pd.DataFrame([{
        "activo": 10, "cartera_total": 8, "cartera_vencida": 0,
        "estimacion_preventiva": -1, "capital_contable": 2, "capital_neto": 2,
        "activos_riesgo_credito": 8, "activos_riesgo_mercado": 0,
    }])
    assert pd.isna(agregar_indicadores(fila).iloc[0].icor)


def test_claves_anonimas_unicas_y_repetibles():
    claves = ["000001", "000002", "000003"]
    uno = claves_anonimas(claves, "sal-de-prueba")
    assert uno == claves_anonimas(reversed(claves), "sal-de-prueba")
    assert sorted(uno.values()) == ["U01", "U02", "U03"]


def test_sector_coincide_con_boletin_septiembre_2026():
    """Cifras publicadas por la CNBV (BE_UC_202609), en millones de pesos."""
    assert SECTOR.exists(), "Primero ejecuta: python -m app.etl"
    sector = pd.read_csv(SECTOR).set_index("periodo")
    r = sector.loc[202609]
    assert r.num_instituciones == 59
    assert r.activo == pytest.approx(71071.054, abs=0.01)
    assert r.cartera_total == pytest.approx(53783.805, abs=0.01)
    assert r.capital_contable == pytest.approx(14264.883, abs=0.01)
    assert r.resultado_neto == pytest.approx(87.513, abs=0.01)
    assert r.imor == pytest.approx(7.639, abs=0.001)
    assert r.icor == pytest.approx(69.40, abs=0.01)
    assert r.icap == pytest.approx(24.441, abs=0.001)
