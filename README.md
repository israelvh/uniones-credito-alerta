# Tendencias y alerta de morosidad en uniones de crédito

Proyecto final de Implementación de Inteligencia Artificial (MTW410).
Autor: Israel Vázquez Hernández.

Aplicación web que reúne la información pública de la CNBV sobre las uniones de
crédito (enero 2016 a septiembre 2026) para ver tendencias, decidir qué
instituciones revisar primero y consultar la ley con cita del artículo.

> Las estimaciones y notas son un apoyo para revisar. No son un dato, una
> calificación ni una opinión de la CNBV sobre ninguna institución.

## Documentación
1. [Problema, usuarios y requerimientos](docs/01_problema_y_requisitos.md)
2. [Arquitectura y contrato de la API](docs/02_arquitectura.md)
3. [Guía de uso](docs/03_guia_de_uso.md)
4. [Datos, análisis y modelo](docs/04_datos_y_modelo.md)
5. [Pruebas y casos de demostración](docs/05_pruebas.md)

## Qué usa
| Parte | Herramienta | Dónde corre |
|---|---|---|
| Pantalla | Streamlit y Plotly | La computadora |
| Servidor | FastAPI | La computadora |
| Modelo de aprendizaje | Random Forest (scikit-learn) | La computadora |
| IA local | Qwen 2.5 3B con Ollama | La computadora |
| IA en línea | `openai/gpt-oss-20b` en Groq | Internet |
| Base de datos | SQLite | La computadora |

## Instalación
Requiere Python 3.12. El repositorio ya incluye los datos procesados
(`datos/procesados/`) y los documentos de ejemplo (`documentos/`).

       python3.12 -m venv .venv
       source .venv/bin/activate
       pip install -r requirements.txt
       pytest

### IA local
Instalar [Ollama](https://ollama.com), dejarlo abierto y descargar el modelo:

       ollama pull qwen2.5:3b

### IA en línea
Crear en la raíz del proyecto un archivo `.env` (no se sube) con una clave propia:

       GROQ_API_KEY=su_clave

Como alternativa, `HF_TOKEN=su_token` usa Hugging Face (requiere crédito o plan
PRO). Si están las dos, se usa Groq.

## Ejecutar
Son dos programas, cada uno en su terminal, con el `.venv` activado:

       uvicorn app.api:api --host 127.0.0.1 --port 8000   # servidor
       streamlit run app/streamlit_app.py                 # pantalla

La pantalla abre en http://localhost:8501 y la descripción de la API en
http://127.0.0.1:8000/docs. Para detener cada uno: Ctrl+C.

Sin Ollama, sin clave o sin internet, el resto de la aplicación sigue
funcionando y la pantalla explica qué falta.

## Probar las IA sin la pantalla
       python -m app.probar_ia       # IA local, 4 preguntas
       python -m app.probar_linea    # IA en línea, una nota

## Volver a cargar los datos (opcional)
Descargar del Portafolio de Información de la CNBV la serie histórica de Uniones
de Crédito (`SH_UC.xlsm`), guardarla en `datos/` y ejecutar:

       python -m app.etl

El archivo se lee sin abrir Excel ni ejecutar macros.

## Fuentes
- CNBV, Portafolio de Información: serie histórica y boletín estadístico de
  Uniones de Crédito (del boletín se usa la hoja «Notas»).
- Ley de Uniones de Crédito (DOF, última reforma 14-nov-2025).
