"""Cálculos sobre los CSV procesados. No depende de la pantalla.

Estas funciones las usa Streamlit hoy y las reutilizará la API.
"""
from pathlib import Path

import pandas as pd

from app.etl import ARCHIVO_NOMBRES, SALIDA, tabla_sector

MESES = ["ene", "feb", "mar", "abr", "may", "jun",
         "jul", "ago", "sep", "oct", "nov", "dic"]

# columna -> (nombre en pantalla, unidad)
INDICADORES = {
    "imor": ("Índice de morosidad (IMOR)", "%"),
    "icor": ("Índice de cobertura (ICOR)", "%"),
    "icap": ("Índice de capitalización (ICAP)", "%"),
    "capital_activo": ("Capital contable / activo", "%"),
    "cartera_total": ("Cartera de crédito total", "mdp"),
    "resultado_neto": ("Resultado neto acumulado del año", "mdp"),
}


def cargar(carpeta=SALIDA):
    carpeta = Path(carpeta)
    instituciones = pd.read_csv(carpeta / "indicadores_uc.csv")
    sector = pd.read_csv(carpeta / "indicadores_sector.csv")
    return instituciones, sector


def cargar_nombres(ruta=ARCHIVO_NOMBRES):
    """Nombres por clave anónima. Sin el archivo local devuelve vacío."""
    if not Path(ruta).exists():
        return {}
    tabla = pd.read_csv(ruta)
    return dict(zip(tabla["institucion"], tabla["nombre"]))


def etiqueta(clave, nombres):
    return f"{nombres[clave]} ({clave})" if clave in nombres else clave


def nombre_periodo(periodo):
    """202609 -> 'sep-26'."""
    anio, mes = divmod(int(periodo), 100)
    return f"{MESES[mes - 1]}-{anio % 100:02d}"


def restar_meses(periodo, meses):
    anio, mes = divmod(int(periodo), 100)
    total = anio * 12 + (mes - 1) - meses
    return (total // 12) * 100 + total % 12 + 1


def a_fecha(periodos):
    return pd.to_datetime(periodos.astype(str), format="%Y%m")


def mayor_aumento_vencida(instituciones, periodo, meses=3):
    """Institución cuya cartera vencida más creció, y cuánto (mdp).

    Devuelve (None, 0.0) si ninguna aumentó o falta alguno de los dos periodos.
    """
    antes = restar_meses(periodo, meses)
    tabla = instituciones.set_index(["periodo", "institucion"])["cartera_vencida"]
    disponibles = tabla.index.get_level_values("periodo")
    if periodo not in disponibles or antes not in disponibles:
        return None, 0.0
    cambio = tabla.loc[periodo].sub(tabla.loc[antes], fill_value=0)
    if cambio.max() <= 0:
        return None, 0.0
    return cambio.idxmax(), float(cambio.max())


def concentracion_imor(instituciones, periodo, meses=3):
    """IMOR del sector con y sin la institución de mayor aumento, y la mediana."""
    excluida, aumento = mayor_aumento_vencida(instituciones, periodo, meses)
    con = tabla_sector(instituciones).set_index("periodo")["imor"]
    sin = tabla_sector(
        instituciones[instituciones["institucion"] != excluida]
    ).set_index("periodo")["imor"]
    mediana = instituciones.groupby("periodo")["imor"].median()
    series = pd.DataFrame({"con_todas": con, "sin_la_mayor": sin, "mediana": mediana})
    return excluida, aumento, series.reset_index()


def cambio_de_grupo(instituciones, inicio, fin):
    """Qué uniones reportaban al inicio y al final, y la morosidad de unas y otras.

    Para las que dejaron de aparecer se toma su último reporte antes de `fin`.
    """
    tramo = instituciones[instituciones["periodo"].between(inicio, fin)]
    al_inicio = tramo[tramo["periodo"] == inicio]
    al_final = tramo[tramo["periodo"] == fin]
    antes, despues = set(al_inicio["institucion"]), set(al_final["institucion"])
    salieron = antes - despues
    ultimo_reporte = (tramo[tramo["institucion"].isin(salieron)]
                      .sort_values("periodo").drop_duplicates("institucion", keep="last"))
    return {
        "al_inicio": len(antes),
        "al_final": len(despues),
        "siguen": len(antes & despues),
        "salieron": len(salieron),
        "nuevas": len(despues - antes),
        "imor_salieron": float(ultimo_reporte["imor"].median()),
        "imor_al_final": float(al_final["imor"].median()),
    }


# Inflación anual de INEGI por periodo. Solo se capturó el dato verificado.
INFLACION_ANUAL = {202609: 3.45}
FUENTE_INFLACION = ("https://expansion.mx/economia/2026/10/08/"
                    "inflacion-inegi-mexico-a-3-45-en-septiembre-2026")


def cartera_en_un_anio(instituciones, periodo):
    """Cambio de la cartera en 12 meses, visto de tres formas. No pronostica.

    Devuelve None si falta el periodo o el de un año antes.
    """
    antes = restar_meses(periodo, 12)
    a = instituciones[instituciones["periodo"] == antes].set_index("institucion")
    b = instituciones[instituciones["periodo"] == periodo].set_index("institucion")
    if a.empty or b.empty:
        return None
    mismas = a.index.intersection(b.index)
    am, bm = a.loc[mismas], b.loc[mismas]

    def suma(t, columna):
        return float(t[columna].sum())

    def sin_vencida(t):
        return suma(t, "cartera_total") - suma(t, "cartera_vencida")

    return {
        "antes": antes,
        "mismas": len(mismas),
        "total": (suma(a, "cartera_total"), suma(b, "cartera_total")),
        "total_mismas": (suma(am, "cartera_total"), suma(bm, "cartera_total")),
        "sin_vencida_mismas": (sin_vencida(am), sin_vencida(bm)),
        "vencida_mismas": (suma(am, "cartera_vencida"), suma(bm, "cartera_vencida")),
    }


def descontar_inflacion(cambio, inflacion):
    """Cambio real (%) a partir del cambio en pesos y la inflación, ambos en %."""
    return ((1 + cambio / 100) / (1 + inflacion / 100) - 1) * 100
