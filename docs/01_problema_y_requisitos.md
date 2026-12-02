# Problema, usuarios y requerimientos

## Problema
La CNBV publica cada mes la información financiera de las uniones de crédito,
pero en archivos extensos. Para saber si la morosidad sube, si el cambio es de
todo el sector o de una sola institución, y cuál conviene revisar primero, hay
que armar tablas a mano. Además, las dudas normativas obligan a buscar en la ley.

## Objetivo
Reunir en una aplicación web las tendencias del sector, una señal de qué
instituciones revisar primero, un borrador de nota de revisión y la consulta de
la ley con cita del artículo y la página.

## Usuarios
- **Analista o consultor** de uniones de crédito: compara instituciones y prepara
  revisiones.
- **Dirección o consejo** de una unión: ubica a su institución frente al sector.
- **Estudiante o auditor**: consulta la ley y verifica la respuesta.

## Requerimientos funcionales
| Núm. | La aplicación… |
|---|---|
| RF1 | Muestra IMOR, ICOR, ICAP, capital/activo, cartera y resultado del sector, con filtro de años. |
| RF2 | Compara una institución contra el sector. |
| RF3 | Muestra cuánto pesa en el IMOR la institución cuya cartera vencida más creció. |
| RF4 | Lista las instituciones de un mes con sus indicadores. |
| RF5 | Describe el cambio de la cartera en un año (no pronostica). |
| RF6 | Estima si el IMOR de una institución subirá el siguiente trimestre. |
| RF7 | Guarda cada consulta en base de datos y muestra las guardadas. |
| RF8 | Muestra la calidad del modelo frente a métodos simples. |
| RF9 | Redacta con IA en línea una nota de revisión y señala cifras que no estén en los datos. |
| RF10 | Responde preguntas sobre los documentos con IA local, citando artículo y página. |
| RF11 | Rechaza entradas no válidas con un mensaje en español. |

## Requerimientos no funcionales
| Núm. | Condición |
|---|---|
| RNF1 | Corre en una computadora personal con Python 3.12 (probada en MacBook Air M4, 16 GB). |
| RNF2 | Las preguntas sobre documentos no salen a internet. |
| RNF3 | Al servicio en línea solo se envían el nombre de la institución y cifras públicas. |
| RNF4 | Las claves se guardan en `.env`, que no se sube al repositorio. |
| RNF5 | Si falla el servidor, Ollama o internet, se muestra un mensaje y no se cae la pantalla. |
| RNF6 | Respuestas verificables: se muestra el texto fuente o los datos enviados. |
| RNF7 | Resultados repetibles: versiones fijadas y semilla fija en el modelo. |
| RNF8 | Tiempos observados: IA local de 3 a 23 segundos; IA en línea cerca de 1 segundo. |

## Historias de usuario
| Núm. | Como… | quiero… | para… |
|---|---|---|---|
| HU1 | analista | ver la evolución de la morosidad del sector | detectar cambios importantes |
| HU2 | analista | saber si un cambio viene de una sola institución | no atribuirlo a todo el sector |
| HU3 | consultor | una lista de qué revisar primero | repartir mi tiempo |
| HU4 | dirección | comparar mi unión con el sector | saber dónde estoy |
| HU5 | analista | un borrador de nota con las cifras | empezar el informe más rápido |
| HU6 | auditor | preguntar por la ley y ver el artículo | comprobar la respuesta |
| HU7 | analista | recuperar mis consultas anteriores | dar seguimiento |

## Casos de uso

### CU1. Revisar la tendencia del sector
1. Abrir la pestaña **Sector** y elegir el rango de años.
2. Elegir un indicador y, si se desea, una institución para comparar.
- **Resultado:** gráfica y texto con el cambio contra un año antes.

### CU2. Ubicar el origen de un salto de morosidad
1. Abrir **¿Qué mueve la morosidad?** y elegir el periodo.
- **Resultado:** IMOR del sector con y sin la institución de mayor aumento, y la mediana.

### CU3. Consultar la alerta de una institución
1. Abrir **Alerta (modelo)**, elegir institución y trimestre.
2. Pulsar **Consultar y guardar**.
- **Resultado:** IMOR actual, estimación, señal, aciertos anteriores y consulta guardada.
- **Alterno:** institución o periodo no válidos: mensaje y nada se guarda.

### CU4. Redactar una nota de revisión
1. Después de CU3, pulsar **Redactar nota**.
- **Resultado:** borrador, comprobación de cifras y tabla de los datos enviados.
- **Alterno:** sin clave o sin internet: mensaje; los datos se muestran igual.

### CU5. Preguntar a los documentos
1. Abrir **Documentos**, escribir la pregunta y pulsar **Preguntar**.
- **Resultado:** respuesta, fuente (artículo y página) y texto exacto usado.
- **Alternos:** si ningún pasaje se parece, se avisa y no se llama a la IA; si
  Ollama está apagado, se muestran los pasajes sin respuesta redactada.
