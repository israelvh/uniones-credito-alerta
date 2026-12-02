"""Base de datos SQLite: guarda y recupera las consultas hechas al modelo."""
import os
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

RUTA = Path(__file__).resolve().parent.parent / "datos" / "consultas.db"
CAMPOS = ["institucion", "nombre", "periodo", "imor", "senal", "estimacion"]

TABLA = """CREATE TABLE IF NOT EXISTS consultas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL,
    institucion TEXT NOT NULL,
    nombre TEXT NOT NULL,
    periodo INTEGER NOT NULL,
    imor REAL NOT NULL,
    senal REAL NOT NULL,
    estimacion TEXT NOT NULL
)"""


def _conectar():
    ruta = Path(os.environ.get("UC_DB", RUTA))
    ruta.parent.mkdir(parents=True, exist_ok=True)
    conexion = sqlite3.connect(ruta)
    conexion.row_factory = sqlite3.Row
    conexion.execute(TABLA)
    return conexion


def guardar(consulta):
    """Inserta una consulta y devuelve su identificador y fecha."""
    fecha = datetime.now().isoformat(sep=" ", timespec="seconds")
    columnas = ["fecha"] + CAMPOS
    valores = [fecha] + [consulta[c] for c in CAMPOS]
    with closing(_conectar()) as conexion, conexion:
        cursor = conexion.execute(
            f"INSERT INTO consultas ({', '.join(columnas)}) "
            f"VALUES ({', '.join('?' * len(columnas))})", valores)
    return {"id": cursor.lastrowid, "fecha": fecha}


def recientes(limite=20):
    """Últimas consultas guardadas, la más nueva primero."""
    with closing(_conectar()) as conexion:
        filas = conexion.execute(
            "SELECT * FROM consultas ORDER BY id DESC LIMIT ?", (limite,))
        return [dict(fila) for fila in filas]
