"""Carga de la serie histórica de Uniones de Crédito (CNBV).

Lee los datos guardados dentro de SH_UC.xlsm (caché de la tabla dinámica)
sin abrir Excel ni ejecutar macros, y genera tres CSV:

  datos/procesados/indicadores_uc.csv      una fila por periodo e institución
  datos/procesados/indicadores_sector.csv  una fila por periodo (suma del sector)
  datos/procesados/nombres_uc.csv          nombre de cada institución

Uso:  python -m app.etl
"""
import hashlib
import hmac
import secrets
import sys
import zipfile
from pathlib import Path
from xml.etree.ElementTree import iterparse

import openpyxl
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
ORIGEN = RAIZ / "datos" / "SH_UC.xlsm"
SALIDA = RAIZ / "datos" / "procesados"
ARCHIVO_SAL = RAIZ / "datos" / ".sal"  # no se sube a GitHub
ARCHIVO_NOMBRES = SALIDA / "nombres_uc.csv"

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
DEFINICION = "xl/pivotCache/pivotCacheDefinition1.xml"
REGISTROS = "xl/pivotCache/pivotCacheRecords1.xml"

# Clave de concepto CNBV -> nombre de columna (importes en pesos)
CONCEPTOS = {
    "100000000000": "activo",
    "129500000000": "cartera_total",
    "135000000000": "cartera_vencida",
    "139000000000": "estimacion_preventiva",  # la CNBV la reporta en negativo
    "230000000000": "prestamos",
    "230208000000": "prestamos_socios_cp",
    "230308000000": "prestamos_socios_lp",
    "400000000000": "capital_contable",
    "671100000000": "resultado_neto",  # acumulado en el año
    "960000000000": "capital_neto",
    "950000000000": "activos_riesgo_credito",
    "980000000000": "activos_riesgo_mercado",
}
CAMPOS = ["cve_periodo", "cve_institucion", "cve_concepto", "dat_importe"]


def leer_registros(ruta):
    """Devuelve un DataFrame con periodo, institución, concepto e importe."""
    with zipfile.ZipFile(ruta) as z:
        nombres, catalogos = [], []
        with z.open(DEFINICION) as f:
            for _, el in iterparse(f):
                if el.tag == NS + "cacheField":
                    compartidos = el.find(NS + "sharedItems")
                    nombres.append(el.get("name"))
                    catalogos.append(
                        [c.get("v") for c in compartidos]
                        if compartidos is not None else []
                    )
        if nombres != CAMPOS:
            raise ValueError(f"El archivo cambió de formato. Campos: {nombres}")

        filas = []
        with z.open(REGISTROS) as f:
            eventos = iterparse(f, events=("start", "end"))
            _, raiz = next(eventos)
            leidos = 0
            for evento, el in eventos:
                if evento != "end" or el.tag != NS + "r":
                    continue
                valores = []
                for i, celda in enumerate(el):
                    tipo = celda.tag[len(NS):]
                    if tipo == "x":      # índice a un catálogo
                        valores.append(catalogos[i][int(celda.get("v"))])
                    elif tipo == "m":    # vacío
                        valores.append(None)
                    else:                # valor directo
                        valores.append(celda.get("v"))
                if valores[2] in CONCEPTOS:
                    filas.append(valores)
                leidos += 1
                if leidos % 100_000 == 0:
                    raiz.clear()         # libera memoria
    datos = pd.DataFrame(filas, columns=CAMPOS)
    datos["dat_importe"] = pd.to_numeric(datos["dat_importe"], errors="coerce")
    return datos


def claves_anonimas(instituciones, sal):
    """Asigna U01, U02... en un orden que no se deduce sin la sal."""
    orden = sorted(
        set(instituciones),
        key=lambda c: hmac.new(sal.encode(), c.encode(), hashlib.sha256).hexdigest(),
    )
    return {clave: f"U{n:02d}" for n, clave in enumerate(orden, start=1)}


def leer_sal(ruta=ARCHIVO_SAL):
    if not ruta.exists():
        ruta.write_text(secrets.token_hex(16))
    return ruta.read_text().strip()


def leer_nombres(ruta):
    """Clave CASFIM -> nombre corto. Lee hojas del libro sin ejecutar macros."""
    libro = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    nombres = {}
    # (hoja, columna de la clave, columna del nombre); la primera tiene prioridad
    for hoja, col_clave, col_nombre in (("Catálogo", 2, 4), ("Estatus", 1, 2)):
        if hoja not in libro.sheetnames:
            continue
        for fila in libro[hoja].iter_rows(values_only=True):
            if len(fila) <= col_nombre:
                continue
            clave, nombre = fila[col_clave], fila[col_nombre]
            if isinstance(clave, str) and clave.isdigit() and isinstance(nombre, str):
                nombres.setdefault(clave, nombre.strip())
    libro.close()
    return nombres


def tabla_nombres(claves, nombres):
    filas = [(anonima, nombres[casfim]) for casfim, anonima in claves.items()
             if casfim in nombres]
    return pd.DataFrame(sorted(filas), columns=["institucion", "nombre"])


def tabla_instituciones(registros, claves):
    """Una fila por periodo e institución, en millones de pesos."""
    tabla = registros.pivot_table(
        index=["cve_periodo", "cve_institucion"],
        columns="cve_concepto",
        values="dat_importe",
        aggfunc="sum",
    ).rename(columns=CONCEPTOS)
    tabla = tabla.reindex(columns=list(CONCEPTOS.values())).fillna(0) / 1_000_000
    tabla = tabla.reset_index()
    tabla = tabla[tabla["activo"] > 0].copy()  # sin activo = no reportó
    tabla["institucion"] = tabla.pop("cve_institucion").map(claves)
    tabla = tabla.rename(columns={"cve_periodo": "periodo"})
    tabla["periodo"] = tabla["periodo"].astype(int)
    columnas = ["periodo", "institucion"] + list(CONCEPTOS.values())
    return tabla[columnas].sort_values(["periodo", "institucion"]).reset_index(drop=True)


def agregar_indicadores(tabla):
    """Indicadores en porcentaje. Sin denominador, el valor queda vacío."""
    t = tabla.copy()

    def razon(num, den):
        return 100 * num / den.where(den != 0)

    t["imor"] = razon(t["cartera_vencida"], t["cartera_total"])
    t["icor"] = razon(-t["estimacion_preventiva"], t["cartera_vencida"])
    t["icap"] = razon(
        t["capital_neto"],
        t["activos_riesgo_credito"] + t["activos_riesgo_mercado"],
    )
    t["capital_activo"] = razon(t["capital_contable"], t["activo"])
    return t


def tabla_sector(instituciones):
    """El sector es la suma de las entidades; los índices se calculan después."""
    grupo = instituciones.groupby("periodo")
    sector = grupo[list(CONCEPTOS.values())].sum()
    sector.insert(0, "num_instituciones", grupo.size())
    return agregar_indicadores(sector.reset_index())


def main(origen=ORIGEN, salida=SALIDA):
    if not Path(origen).exists():
        sys.exit(f"No encuentro {origen}. Descárgalo del portal de la CNBV.")
    print("Leyendo la serie histórica (puede tardar cerca de un minuto)...")
    registros = leer_registros(origen)
    claves = claves_anonimas(registros["cve_institucion"], leer_sal())
    instituciones = agregar_indicadores(tabla_instituciones(registros, claves))
    sector = tabla_sector(instituciones)

    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    instituciones.round(6).to_csv(salida / "indicadores_uc.csv", index=False)
    sector.round(6).to_csv(salida / "indicadores_sector.csv", index=False)

    catalogo = tabla_nombres(claves, leer_nombres(origen))
    catalogo.to_csv(salida / ARCHIVO_NOMBRES.name, index=False)
    print(f"Nombres: {len(catalogo)} de {len(claves)} instituciones "
          "(datos/procesados/nombres_uc.csv).")

    ultimo = sector.iloc[-1]
    print(f"Listo: {len(instituciones)} filas, {sector.shape[0]} meses.")
    print(
        f"Último periodo {int(ultimo.periodo)}: "
        f"{int(ultimo.num_instituciones)} uniones, "
        f"activo {ultimo.activo:,.1f} mdp, IMOR {ultimo.imor:.2f}%"
    )


if __name__ == "__main__":
    main()
