# Arquitectura

## Diagrama de componentes
```mermaid
flowchart LR
    U([Usuario]) --> P
    subgraph Cliente
        P["Pantalla Streamlit<br/>puerto 8501"]
    end
    subgraph Servidor["Servidor FastAPI, puerto 8000"]
        A["API y validación"]
        M["Modelo Random Forest"]
        D["Búsqueda en documentos"]
        N["Datos de la nota y revisión de cifras"]
    end
    CNBV[/"SH_UC.xlsm (CNBV)"/] -- "app/etl.py" --> CSV[("CSV procesados")]
    CSV --> P
    CSV --> M
    CSV --> N
    DOC[/"Ley y boletín"/] --> D
    P -- "HTTP / JSON" --> A
    A --> M
    A --> D
    A --> N
    A <--> DB[("SQLite")]
    A --> O["Ollama: qwen2.5:3b<br/>en la computadora"]
    A -- "internet" --> G["Groq: openai/gpt-oss-20b"]
```

## Quién hace qué
| Cliente (`app/streamlit_app.py`) | Servidor (`app/api.py`) |
|---|---|
| Filtros y formularios | Validación de entradas |
| Gráficas y tablas, a partir de los CSV | Entrenamiento y uso del modelo |
| Envía peticiones y muestra respuestas | Búsqueda en documentos y llamada a las dos IA |
| Muestra los mensajes de error | Guardado y consulta en SQLite |

## Recorrido de una petición
```mermaid
sequenceDiagram
    actor U as Usuario
    participant P as Pantalla
    participant A as API
    participant M as Modelo
    participant B as SQLite
    U->>P: Elige institución y trimestre
    P->>A: POST /api/alerta
    A->>A: Valida institución y periodo
    alt Entrada válida
        A->>M: Calcula la señal
        A->>B: Guarda la consulta
        A-->>P: 200 con el resultado
        P-->>U: IMOR, estimación y señal
    else Entrada no válida
        A-->>P: 404 o 422 con "detalle"
        P-->>U: Muestra el aviso, no se guarda
    end
```

## Contrato de una operación: `POST /api/alerta`

**Entrada** (JSON)

| Campo | Tipo | Regla |
|---|---|---|
| `institucion` | texto, 1 a 120 caracteres | Clave (`U06`) o nombre exacto, sin importar mayúsculas |
| `periodo` | entero AAAAMM | Mes 03, 06, 09 o 12, dentro de los datos del modelo |

```json
{"institucion": "U06", "periodo": 202609}
```

**Respuesta 200**
```json
{
  "id": 1,
  "fecha": "2026-12-02 00:59:00",
  "institucion": "U06",
  "nombre": "Protección Patrimonial",
  "periodo": 202609,
  "periodo_estimado": 202612,
  "imor": 91.379665,
  "senal": 0.550,
  "estimacion": "Sube",
  "usado_para_entrenar": false,
  "aviso": "Estimación propia con datos de la CNBV. No es un dato ni una calificación de la CNBV; su acierto es limitado."
}
```
`senal` va de 0 a 1; con más de 0.5 la estimación es «Sube». `id` y `fecha`
cambian en cada consulta.

**Errores**, siempre con la forma `{"detalle": "mensaje"}`:

| Código | Cuándo | Ejemplo de mensaje |
|---|---|---|
| 404 | La institución no existe | No existe la institución «ZZZ». Use su clave (ej. U06) o su nombre exacto. |
| 422 | Mes que no cierra trimestre | El modelo trabaja por trimestres: use un mes 03, 06, 09 o 12 (ej. 202609). |
| 422 | Periodo que no es número | El periodo debe ser un número con año y mes (AAAAMM), ej. 202609. |
| 422 | Sin historia suficiente | No hay datos suficientes: se necesita que la institución haya reportado… |

Una consulta rechazada no se guarda.

## Todas las operaciones
| Método y ruta | Para qué |
|---|---|
| `GET /api/salud` | Saber si el servidor responde |
| `POST /api/alerta` | Estimar y guardar una consulta |
| `GET /api/consultas` | Recuperar las consultas guardadas |
| `GET /api/prioridad` | Las 10 instituciones a revisar primero |
| `GET /api/historial/{institucion}` | Qué estimó y qué pasó en trimestres de prueba |
| `GET /api/modelo` | Medidas de calidad del modelo |
| `POST /api/documentos` | Pregunta a la ley y al boletín (IA local) |
| `GET /api/nota/proveedor` | Servicio en línea configurado |
| `POST /api/nota` | Borrador de nota (IA en línea) |

La descripción interactiva está en http://127.0.0.1:8000/docs.

## Base de datos
SQLite, archivo `datos/consultas.db` (se crea solo y no se sube). Tabla
`consultas`: `id`, `fecha`, `institucion`, `nombre`, `periodo`, `imor`, `senal`,
`estimacion`. La aplicación guarda con `POST /api/alerta` y recupera con
`GET /api/consultas`.

## Cómo responde la consulta de documentos
1. La ley se divide por artículo; del boletín se usa la hoja «Notas».
2. Se buscan los 4 pasajes que más palabras comparten con la pregunta (TF-IDF).
   Cuenta más lo que coincide con la primera oración del artículo.
3. Si ninguno se parece, se avisa y **no** se llama a la IA.
4. Qwen redacta usando **solo el mejor pasaje**, para no mezclar artículos.
5. La cita la pone el programa, no la IA.

## Cómo se arma la nota en línea
El servidor reúne hasta cinco trimestres de la institución, resta los cambios del
año y envía solo eso. Al recibir la respuesta, señala los números que no estén
en lo enviado. No comprueba que estén bien interpretados.
