"""Datos de una unión para la nota de revisión y comprobación de sus cifras."""
import re

import pandas as pd

from app.analisis import nombre_periodo, restar_meses

# columna -> (nombre, formato)
COLUMNAS = {
    "imor": ("IMOR %", "{:.2f}"),
    "imor_mediana": ("IMOR mediano del sector %", "{:.2f}"),
    "icor": ("ICOR %", "{:.2f}"),
    "icap": ("ICAP %", "{:.2f}"),
    "cartera_total": ("Cartera mdp", "{:,.1f}"),
    "resultado_neto": ("Resultado del año mdp", "{:,.1f}"),
}


def _valor(columna, valor):
    return "sin dato" if pd.isna(valor) else COLUMNAS[columna][1].format(valor)


def ficha(instituciones, clave, periodo):
    """Hasta cinco cierres de trimestre (un año) terminando en el periodo."""
    filas = []
    for p in [restar_meses(periodo, m) for m in (12, 9, 6, 3, 0)]:
        del_mes = instituciones[instituciones["periodo"] == p]
        propia = del_mes[del_mes["institucion"] == clave]
        if propia.empty:
            continue
        valores = propia.iloc[0].to_dict()
        valores["imor_mediana"] = del_mes["imor"].median()
        filas.append({"Trimestre": nombre_periodo(p),
                      **{n: _valor(c, valores[c]) for c, (n, _) in COLUMNAS.items()}})
    return filas


def texto_para_ia(nombre, filas):
    """Lo único que sale a internet: cifras públicas, con los cambios ya restados."""
    lineas = [f"Unión de crédito: {nombre}"]
    for f in filas:
        lineas.append("; ".join(f"{k}: {v}" for k, v in f.items()))
    antes, ahora = filas[0], filas[-1]
    for columna in ("IMOR %", "ICOR %", "ICAP %"):
        if len(filas) > 1 and "sin dato" not in (antes[columna], ahora[columna]):
            cambio = float(ahora[columna]) - float(antes[columna])
            lineas.append(
                f"Cambio de {columna[:-2]} entre {antes['Trimestre']} y "
                f"{ahora['Trimestre']}: de {antes[columna]} a {ahora[columna]} "
                f"({cambio:+.2f} puntos)")
    return "\n".join(lineas)


def _numeros(texto):
    for crudo in re.findall(r"\d+(?:[.,]\d+)*", texto):
        if re.fullmatch(r"\d+,\d{1,2}", crudo):  # coma usada como decimal
            limpio = crudo.replace(",", ".")
        else:
            limpio = crudo.replace(",", "")
        try:
            yield crudo, float(limpio), len(limpio.partition(".")[2])
        except ValueError:
            continue


def cifras_no_vistas(respuesta, enviado):
    """Números de la respuesta que no están en lo enviado (ni redondeándolo)."""
    dados = [n for _, n, _ in _numeros(enviado)]
    sin_vinetas = re.sub(r"(?m)^\s*\d+[.)]\s", "", respuesta)
    return [crudo for crudo, n, decimales in _numeros(sin_vinetas)
            if not any(abs(round(d, decimales) - n) < 1e-9 for d in dados)]
