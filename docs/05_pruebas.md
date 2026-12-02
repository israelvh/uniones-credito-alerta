# Pruebas y casos de demostración

## Pruebas automáticas
Ejecución en la Mac del autor el 2-dic-2026 (Python 3.12.16):

```
collected 59 items
tests/test_analisis.py .....
tests/test_api.py .........
tests/test_documentos.py ................
tests/test_etl.py ....
tests/test_modelo.py .....
tests/test_nombres.py ..
tests/test_nota.py ........
tests/test_pantalla.py ..........
============================== 59 passed in 18.59s ==============================
```

Las pruebas usan servicios de IA simulados: no gastan la clave ni salen a
internet. Los modelos reales se probaron aparte con `app.probar_ia` y
`app.probar_linea`.

## Caso 1: alerta y nota de una institución
**Pasos:** Alerta (modelo) → Protección Patrimonial, 202609 → Consultar y
guardar → Redactar nota.

**Esperado y obtenido:**
- IMOR a sep-26 de 91.38% y estimación «Sube», con señal de 55 de 100.
- La consulta aparece en «Consultas guardadas».
- La nota describe IMOR 7.21% → 91.38%, ICOR 70.15% → 52.61% e ICAP
  10.52% → -56.07% entre sep-25 y sep-26.

**Verificación:** las cifras coinciden con la tabla «Datos enviados».

![Alerta de Protección Patrimonial](evidencias/alerta_proteccion_patrimonial.png)

En los 8 trimestres de prueba el modelo estimó siempre «No sube» para esta unión
y acertó 4. Con datos a jun-26 no anticipó el salto del IMOR de 25.57% a 91.38%.

![Nota redactada por la IA en línea](evidencias/nota_en_linea.png)

La comprobación automática solo revisa que los números existan en los datos. La
redacción debe revisarse: en una corrida llamó «variación» a lo que es una
diferencia de nivel frente a la mediana del sector.

## Caso 2: consulta a la ley (verificada contra el documento)
**Pregunta:** ¿Cuál es el capital mínimo de una unión de crédito?

**Respuesta de Qwen:** según el nivel de operaciones, el equivalente a 2,000,000
(nivel I), 3,000,000 (nivel II) y 5,000,000 (nivel III) de unidades de inversión.

**Fuente que muestra la aplicación:** Ley de Uniones de Crédito, artículo 18,
página 8 del PDF.

**Verificación:** el artículo 18, fracciones I a III, dice esas tres cantidades.

![Respuesta con artículo, página y texto usado](evidencias/documento_capital_minimo.png)

## Caso 3: consulta al boletín
**Pregunta:** ¿Cuántas uniones estaban en operación al cierre de septiembre de 2026?

**Respuesta:** 61. **Fuente:** boletín CNBV a sep-2026, hoja Notas, fila 8. El
mismo pasaje añade que 59 enviaron información, dato que la respuesta omitió.

## Entradas no válidas
| Entrada | Resultado |
|---|---|
| Institución `ZZZ` | 404, «No existe la institución…», no se guarda |
| Periodo `202608` | 422, «El modelo trabaja por trimestres…» |
| Periodo `abc` | 422, «El periodo debe ser un número…» |
| Pregunta de menos de 3 o más de 300 caracteres | 422, «Escriba una pregunta de 3 a 300 caracteres.» |
| Pregunta ajena a los documentos | Se avisa que no hay pasaje y no se llama a la IA |

En pantalla, con el periodo `2aaabbb_2`:

![Aviso por periodo no válido](evidencias/entrada_no_valida.png)

## Servidor apagado
La pantalla indica cómo encenderlo y no se cae.

![Aviso con el servidor apagado](evidencias/servidor_apagado.png)

## Limitaciones observadas
- En listas largas (artículos 97 y 103) Qwen juntó u omitió puntos y mezcló
  alguna palabra en otro idioma. La pantalla lo advierte y muestra el texto
  original, que es el válido.
- La búsqueda es por palabras: una pregunta con sinónimos puede no encontrar el
  artículo (por ejemplo, «¿Quién puede ser accionista?»).
- De artículos muy extensos solo se entrega una parte, y se avisa.
