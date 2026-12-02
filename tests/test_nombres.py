import openpyxl

from app.analisis import cargar_nombres, etiqueta
from app.etl import leer_nombres, tabla_nombres


def test_lee_nombres_del_libro(tmp_path):
    libro = openpyxl.Workbook()
    hoja = libro.active
    hoja.title = "Catálogo"
    hoja.append([None, "Consecutivo", "Clave CASFIM", "Razón social", "Nombre corto"])
    hoja.append([None, 1, "000001", "EJEMPLO UNO, S.A.", "Uno "])
    ruta = tmp_path / "libro.xlsx"
    libro.save(ruta)
    assert leer_nombres(ruta) == {"000001": "Uno"}


def test_con_y_sin_archivo_de_nombres(tmp_path):
    assert cargar_nombres(tmp_path / "no_existe.csv") == {}
    ruta = tmp_path / "nombres.csv"
    tabla_nombres({"000001": "U07", "000002": "U03"}, {"000001": "Uno"}).to_csv(ruta, index=False)
    nombres = cargar_nombres(ruta)
    assert etiqueta("U07", nombres) == "Uno (U07)"
    assert etiqueta("U03", nombres) == "U03"
