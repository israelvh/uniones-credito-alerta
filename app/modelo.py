"""Modelo de alerta: ¿subirá el IMOR de una institución el próximo trimestre?

Solo usa información del trimestre actual y de trimestres anteriores.
Se evalúa en los trimestres más recientes, que no participan en el
entrenamiento. Es una señal de apoyo, no un pronóstico confiable.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, balanced_accuracy_score,
                             confusion_matrix, roc_auc_score)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# columna -> descripción para la pantalla
VARIABLES = {
    "imor": "IMOR actual",
    "icor": "Cobertura (ICOR)",
    "capital_activo": "Capital / activo",
    "resultado_activo": "Resultado del año / activo",
    "reservas_cartera": "Reservas / cartera",
    "tamano": "Tamaño (activo)",
    "trimestre": "Trimestre del año",
    "cambio_imor_1": "Cambio del IMOR en 1 trimestre",
    "cambio_imor_4": "Cambio del IMOR en 1 año",
    "crec_cartera_1": "Crecimiento de cartera en 1 trimestre",
    "crec_cartera_4": "Crecimiento de cartera en 1 año",
}
COLUMNAS = list(VARIABLES)


def preparar(instituciones):
    """Una fila por institución y trimestre con variables y resultado real.

    `sube` queda vacío cuando todavía no existe el trimestre siguiente.
    """
    t = instituciones[(instituciones["periodo"] % 100).isin([3, 6, 9, 12])
                      & (instituciones["cartera_total"] > 0)].copy()
    t["n"] = (t["periodo"] // 100) * 4 + (t["periodo"] % 100) // 3
    t = t.sort_values(["institucion", "n"]).reset_index(drop=True)

    t["icor"] = t["icor"].clip(0, 1000).fillna(1000)  # sin cartera vencida
    t["resultado_activo"] = 100 * t["resultado_neto"] / t["activo"]
    t["reservas_cartera"] = 100 * -t["estimacion_preventiva"] / t["cartera_total"]
    t["tamano"] = np.log(t["activo"])
    t["trimestre"] = (t["periodo"] % 100) // 3

    grupo = t.groupby("institucion")
    for k in (1, 4):
        antes = grupo[["imor", "cartera_total", "n"]].shift(k)
        seguido = antes["n"] == t["n"] - k  # sin huecos en medio
        t[f"cambio_imor_{k}"] = (t["imor"] - antes["imor"]).where(seguido)
        crecimiento = t["cartera_total"] / antes["cartera_total"] - 1
        t[f"crec_cartera_{k}"] = crecimiento.where(seguido).clip(-1, 3)

    despues = grupo[["imor", "n"]].shift(-1)
    conocido = despues["n"] == t["n"] + 1
    t["sube"] = (despues["imor"] > t["imor"]).astype(float).where(conocido)
    return t.dropna(subset=COLUMNAS).reset_index(drop=True)


def _bosque():
    return RandomForestClassifier(n_estimators=300, min_samples_leaf=15,
                                  random_state=42)


def evaluar(datos, trimestres_prueba=8):
    """Entrena con el pasado y prueba en los últimos trimestres conocidos."""
    conocidos = datos.dropna(subset=["sube"])
    corte = conocidos["n"].max() - trimestres_prueba + 1
    entreno = conocidos[conocidos["n"] < corte]
    prueba = conocidos[conocidos["n"] >= corte].copy()
    y = prueba["sube"].astype(int)
    mayoria = int(entreno["sube"].mean() > 0.5)

    resultados = [{
        "Método": "Responder siempre " + ('"sube"' if mayoria else '"no sube"'),
        "Exactitud": accuracy_score(y, np.full(len(y), mayoria)),
        "Exactitud balanceada": 0.5, "AUC": 0.5,
    }]
    modelos = {
        "Regresión logística": make_pipeline(StandardScaler(),
                                             LogisticRegression(max_iter=2000)),
        "Random Forest (usado)": _bosque(),
    }
    for nombre, modelo in modelos.items():
        modelo.fit(entreno[COLUMNAS], entreno["sube"].astype(int))
        senal = modelo.predict_proba(prueba[COLUMNAS])[:, 1]
        estimado = (senal > 0.5).astype(int)
        resultados.append({
            "Método": nombre,
            "Exactitud": accuracy_score(y, estimado),
            "Exactitud balanceada": balanced_accuracy_score(y, estimado),
            "AUC": roc_auc_score(y, senal),
        })
    prueba["senal"] = senal  # del último modelo: Random Forest
    return {
        "resultados": pd.DataFrame(resultados),
        "prueba": prueba,
        "matriz": confusion_matrix(y, estimado, labels=[0, 1]),
        "entreno": len(entreno),
    }


def entrenar_final(datos):
    """Para estimar hacia adelante se usa todo lo que ya tiene resultado."""
    conocidos = datos.dropna(subset=["sube"])
    return _bosque().fit(conocidos[COLUMNAS], conocidos["sube"].astype(int))


def predecir(modelo, datos, institucion, periodo):
    """Señal (0 a 1) de que el IMOR suba en el trimestre siguiente."""
    fila = datos[(datos["institucion"] == institucion) & (datos["periodo"] == periodo)]
    if fila.empty:
        raise ValueError(
            "No hay datos suficientes: se necesita que la institución haya "
            "reportado en ese trimestre y tenga un año de historia seguida.")
    return float(modelo.predict_proba(fila[COLUMNAS])[0, 1]), fila.iloc[0]


def prioridad(modelo, datos, periodo, n=10):
    """Las n instituciones con mayor señal de alza en ese trimestre."""
    filas = datos[datos["periodo"] == periodo].copy()
    filas["senal"] = modelo.predict_proba(filas[COLUMNAS])[:, 1]
    return filas.sort_values("senal", ascending=False).head(n)


def acierto_prioridad(prueba, n=10):
    """De cada 10 señaladas en los trimestres de prueba, cuántas sí subieron.

    Se compara con elegir al azar y con elegir las de mayor IMOR.
    """
    def de_cada_diez(columna):
        elegidas = (prueba.sort_values(columna, ascending=False)
                    .groupby("n").head(n))
        return float(10 * elegidas["sube"].mean())

    return {"modelo": de_cada_diez("senal"), "mayor_imor": de_cada_diez("imor"),
            "azar": float(10 * prueba["sube"].mean())}
