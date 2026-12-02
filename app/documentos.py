"""Búsqueda en los documentos: parte la ley por artículo y encuentra el pasaje.

No usa IA generativa: puntúa cada fragmento por las palabras que comparte con la
pregunta (TF-IDF). El texto encontrado se entrega después al modelo local.
"""
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import openpyxl
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer

CARPETA = Path(__file__).resolve().parent.parent / "documentos"
LEY = CARPETA / "Ley de Uniones de Crédito.pdf"
BOLETIN = CARPETA / "BE_UC_202609.xlsx"
NOMBRE_LEY = "Ley de Uniones de Crédito"
NOMBRE_BOLETIN = "Boletín CNBV de Uniones de Crédito, sep-2026"
MAXIMO = 1200  # caracteres por fragmento
MAXIMO_PASAJE = 3600  # caracteres de un artículo que se entregan a la IA
MINIMO_PUNTAJE = 0.07
PESO_ENTRADA = 2  # la primera oración de un artículo dice de qué trata

ENCABEZADO = re.compile(r"^\s*Art[íi]culo\s+(\d+(?:\s+Bis(?:\s+\d+)?)?)\s*\.\s*-")
TITULO = re.compile(r"(?:cap[ií]tulo|t[ií]tulo)\s+\S+", re.IGNORECASE)
RUIDO = re.compile(r"^\s*(\d{1,3}|LEY DE UNIONES DE CR[EÉ]DITO)?\s*$")
VACIAS = set("""a al algo como con cual cuales cuando cuanto cuantas cuantos de del
donde el en entre es esta este estas estos estaban fue ha hay la las le les lo los
mas me no o para pero por porque que quien se segun ser si sin sobre son su sus un
una uno unas unos y ya puede pueden debe deben tiene tienen""".split())
# Palabras que están en casi todo el documento: no ayudan a distinguir.
COMUNES = set("union uniones credito creditos ley articulo".split())


def sin_acentos(texto):
    plano = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in plano if not unicodedata.combining(c))


def raiz(palabra):
    """Quita plural y recorta: «causas»/«causa», «revocar»/«revocación»."""
    if len(palabra) > 4 and palabra.endswith("s"):
        palabra = palabra[:-1]
    if len(palabra) > 4 and palabra.endswith("e"):
        palabra = palabra[:-1]
    return palabra[:6]


def terminos(texto):
    palabras = re.findall(r"[a-z0-9]+", sin_acentos(texto))
    return [raiz(p) for p in palabras if p not in VACIAS and p not in COMUNES]


def unir(lineas):
    """Vuelve a formar los párrafos que el PDF corta en cada renglón."""
    parrafos = []
    for linea in lineas:
        nuevo = (not parrafos or parrafos[-1].endswith((".", ":", ";"))
                 or re.match(r"([IVXL]+\.|[a-z]\)) ", linea))
        if nuevo:
            parrafos.append(linea)
        else:
            parrafos[-1] += " " + linea
    return "\n".join(parrafos).strip()


def _fragmento(documento, lugar, pagina, lineas, articulo=None):
    return {"documento": documento, "lugar": lugar, "pagina": pagina,
            "articulo": articulo, "texto": unir(lineas)}


def fragmentos_ley(ruta=LEY):
    salida, lineas = [], []
    articulo, pagina_inicio = None, None

    def cerrar():
        if articulo and lineas:
            salida.append(_fragmento(NOMBRE_LEY, f"Artículo {articulo}",
                                     pagina_inicio, lineas, articulo))
        lineas.clear()

    for pagina, hoja in enumerate(PdfReader(ruta).pages, 1):
        for linea in (hoja.extract_text() or "").splitlines():
            # Se quitan las marcas (1), (2)… que señalan reformas.
            linea = re.sub(r"^\(\d\)\s*", "", " ".join(linea.split()))
            if articulo and re.match(r"^(ART[IÍ]CULOS )?TRANSITORIOS?\b", linea):
                cerrar()
                return salida  # después vienen los transitorios de las reformas
            if TITULO.fullmatch(linea):  # lo que sigue es el nombre del capítulo
                cerrar()
                articulo = None
                continue
            encontrado = ENCABEZADO.match(linea)
            if encontrado:
                cerrar()
                articulo, pagina_inicio = encontrado.group(1), pagina
            if not articulo or RUIDO.match(linea):
                continue
            if sum(map(len, lineas)) + len(linea) > MAXIMO:
                cerrar()
                pagina_inicio = pagina
            if not lineas:
                pagina_inicio = pagina
            lineas.append(linea)
    cerrar()
    return salida


def fragmentos_boletin(ruta=BOLETIN):
    libro = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    salida = []
    for fila, valores in enumerate(libro["Notas"].iter_rows(values_only=True), 1):
        for v in valores:
            if isinstance(v, str) and len(v.strip()) > 80:
                salida.append(_fragmento(NOMBRE_BOLETIN, f"hoja Notas, fila {fila}",
                                         None, [v.strip()]))
    libro.close()
    return salida


def entrada(texto):
    """Primera oración, sin el «Artículo N.-»."""
    texto = re.sub(r"^Art[íi]culo[^-]*-\s*", "", texto)
    return re.split(r"(?<=[.:;])\s", texto, maxsplit=1)[0]


@lru_cache
def indice():
    partes = fragmentos_ley() + fragmentos_boletin()
    vector = TfidfVectorizer(analyzer=terminos, sublinear_tf=True)
    matriz = vector.fit_transform([p["texto"] for p in partes])
    primeras = {}
    for p in partes:
        primeras.setdefault((p["documento"], p["lugar"]),  # las notas, completas
                            entrada(p["texto"]) if p["articulo"] else p["texto"])
    entradas = vector.transform([primeras[p["documento"], p["lugar"]] for p in partes])
    return partes, vector, matriz, entradas


def _pasaje(partes, del_grupo, mejor):
    """Junta los fragmentos de un mismo artículo, incluyendo el mejor puntuado."""
    inicio = 0
    if sum(len(partes[i]["texto"]) for i in del_grupo if i <= mejor) > MAXIMO_PASAJE:
        inicio = max(del_grupo.index(mejor) - 1, 0)
    usados, largo = [], 0
    for i in del_grupo[inicio:]:
        if usados and largo + len(partes[i]["texto"]) > MAXIMO_PASAJE:
            break
        usados.append(partes[i])
        largo += len(partes[i]["texto"])
    paginas = [u["pagina"] for u in usados if u["pagina"]]
    return dict(usados[0], texto="\n".join(u["texto"] for u in usados),
                pagina=paginas[0] if paginas else None,
                incompleto=len(usados) < len(del_grupo),
                lista_larga=len(re.findall(r"(?m)^[IVXL]+\. ", "\n".join(
                    partes[i]["texto"] for i in del_grupo))) > 5,
                pagina_final=paginas[-1] if paginas else None)


def buscar(pregunta, n=4):
    """Los n pasajes más parecidos, el mejor primero; vacía si nada se parece."""
    partes, vector, matriz, entradas = indice()
    consulta = vector.transform([pregunta]).T
    puntajes = ((matriz + PESO_ENTRADA * entradas) @ consulta).toarray().ravel()
    pedido = re.search(r"art[ií]culo\s+(\d+)", pregunta.lower())
    if pedido:  # si nombran un artículo, ese va primero
        for i, parte in enumerate(partes):
            if parte["articulo"] == pedido.group(1):
                puntajes[i] += 10
    grupos = {}
    for i, parte in enumerate(partes):
        grupos.setdefault((parte["documento"], parte["lugar"]), []).append(i)
    ordenados = sorted(grupos.values(), key=lambda g: -max(puntajes[i] for i in g))
    buscadas = set(terminos(pregunta))
    minimo_comunes = min(2, len(buscadas))
    salida = []
    for del_grupo in ordenados:
        mejor = max(del_grupo, key=lambda i: puntajes[i])
        if puntajes[mejor] < MINIMO_PUNTAJE or len(salida) == n:
            break
        pasaje = _pasaje(partes, del_grupo, mejor)
        nombrado = pedido and pasaje["articulo"] == pedido.group(1)
        # Una sola palabra en común suele ser coincidencia, no una respuesta.
        if nombrado or len(buscadas & set(terminos(pasaje["texto"]))) >= minimo_comunes:
            salida.append(dict(pasaje, puntaje=round(float(puntajes[mejor]), 3)))
    return salida
