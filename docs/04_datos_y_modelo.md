# Datos, análisis y modelo

## Datos
- Fuente: CNBV, serie histórica de Uniones de Crédito, por institución y mes.
- Periodo: enero 2016 a septiembre 2026 (129 meses).
- Instituciones que reportan: 94 en ene-16 y 59 en sep-26. Según el boletín, en
  sep-26 había 61 en operación y 59 enviaron información.
- El sector se calcula sumando a las instituciones que reportan en cada mes.

## Un patrón y qué significa
**El IMOR del sector pasó de 5.59% (sep-25) a 7.64% (sep-26), y casi todo el
salto reciente viene de una sola institución.**

| IMOR | jun-26 | sep-26 |
|---|---|---|
| Sector con todas | 4.92% | 7.64% |
| Sector sin Protección Patrimonial | 3.94% | 3.73% |
| Mediana de las instituciones | 4.85% | 5.40% |

En ese trimestre la cartera vencida de Protección Patrimonial creció 1,583 mdp.
Sin ella, el IMOR del sector no sube: baja. La mediana, que no se deja arrastrar
por una institución grande, subió mucho menos que el total.

**Significado:** antes de decir que «el sector empeoró» hay que revisar de dónde
viene el cambio.

### La cartera en un año (sep-25 a sep-26)
En las mismas 59 uniones la cartera creció 5.2% en pesos, pero sin la cartera
vencida creció 1.2%, por debajo de la inflación anual de 3.45%.

## Modelo de alerta
- **Pregunta:** ¿subirá el IMOR de una institución el próximo trimestre?
- **Algoritmo:** Random Forest (300 árboles, mínimo 15 casos por hoja).
- **Variables:** IMOR, cobertura, capital/activo, resultado/activo, reservas/cartera,
  tamaño, trimestre, cambios del IMOR y crecimiento de cartera. Solo usan
  información del trimestre y anteriores.
- **Evaluación:** entrenado con 2,345 casos y probado con 491 de los 8 trimestres
  más recientes, que no participaron en el entrenamiento.

| Método | Exactitud | Exactitud balanceada | AUC |
|---|---|---|---|
| Responder siempre «no sube» | 55.4% | 50.0% | 0.50 |
| Regresión logística | 55.8% | 52.1% | 0.55 |
| Random Forest (usado) | 57.4% | 54.3% | 0.62 |

De 219 alzas reales detectó 56 y se le escaparon 163; de 272 casos sin alza dio
46 falsas alarmas.

## Para qué sirve y para qué no
Sirve para **ordenar la revisión**: de cada 10 instituciones señaladas en los
trimestres de prueba subieron 5.4; al azar serían 4.5 y eligiendo las de mayor
IMOR, 5.2. La ventaja es pequeña.

**No** sirve como pronóstico. Ejemplo: con datos a jun-26 estimó que Protección
Patrimonial **no** subiría, y su IMOR pasó de 25.57% a 91.38%. Con esa
institución acertó 4 de 8 trimestres de prueba.

Las variables que más usa son IMOR actual, cobertura y reservas/cartera. Eso
indica cuánto las usa el modelo, no que causen el cambio.

## Limitaciones de los datos
- Cambia el grupo de instituciones que reportan, así que comparar años lejanos
  no es comparar a las mismas.
- Los datos no explican las causas de los cambios.
- Los montos son pesos de cada fecha, salvo donde se indica.
