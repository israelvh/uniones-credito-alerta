"""Pantalla (cliente).  Uso:  streamlit run app/streamlit_app.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import plotly.graph_objects as go
import streamlit as st

from app.analisis import (FUENTE_INFLACION, INDICADORES, INFLACION_ANUAL,
                          a_fecha, cambio_de_grupo, cargar, cargar_nombres,
                          cartera_en_un_anio, concentracion_imor,
                          descontar_inflacion, etiqueta, nombre_periodo,
                          restar_meses)
from app.cliente import ErrorEntrada, ErrorServidor, pedir

AZUL, NARANJA = "#257de0", "#f47230"  # par validado para daltonismo

st.set_page_config(page_title="Uniones de crédito: tendencias", layout="wide")


@st.cache_data
def datos():
    return cargar()


def grafica(series, unidad, formato=",.2f"):
    """series: lista de (nombre, DataFrame con periodo y valor, color)."""
    fig = go.Figure()
    for nombre, df, color in series:
        fig.add_trace(go.Scatter(
            x=a_fecha(df["periodo"]), y=df["valor"], name=nombre, mode="lines",
            line=dict(color=color, width=2), connectgaps=False,
            customdata=[nombre_periodo(p) for p in df["periodo"]],
            hovertemplate="%{customdata}: %{y:" + formato + "}",
        ))
    fig.update_layout(
        height=380, margin=dict(l=10, r=10, t=10, b=10), hovermode="x unified",
        showlegend=len(series) > 1, yaxis_title=unidad,
        legend=dict(orientation="h", y=1.08, x=0),
    )
    fig.update_xaxes(tickformat="%m/%Y", hoverformat="%m/%Y")
    return fig


def serie(df, columna, periodos):
    """Valores alineados a los periodos mostrados; los faltantes quedan huecos."""
    valores = df.set_index("periodo")[columna].reindex(periodos)
    return valores.rename("valor").rename_axis("periodo").reset_index()


def texto_cambio(sector, columna, ultimo):
    nombre, unidad = INDICADORES[columna]
    hace_un_anio = restar_meses(ultimo, 12)
    tabla = sector.set_index("periodo")[columna]
    if hace_un_anio not in tabla.index:
        return ""
    ahora, antes = tabla[ultimo], tabla[hace_un_anio]
    verbo = "subió" if ahora > antes else "bajó" if ahora < antes else "no cambió"
    if unidad == "%":
        valores = f"de {antes:.2f}% a {ahora:.2f}% ({ahora - antes:+.2f} puntos)"
    else:
        valores = f"de {antes:,.1f} a {ahora:,.1f} millones de pesos"
    return (f"**{nombre}:** {verbo} {valores} entre "
            f"{nombre_periodo(hace_un_anio)} y {nombre_periodo(ultimo)}.")


def bloque_cartera(instituciones, sector, ultimo):
    """Qué pasó con la cartera en el último año. Es análisis, no pronóstico."""
    st.subheader("¿La cartera sube o baja?")
    st.caption("Describe lo que ya pasó. No es un pronóstico.")
    c = cartera_en_un_anio(instituciones, ultimo)
    if c is None:
        st.info("No hay datos de un año antes para comparar.")
        return
    antes, ahora = nombre_periodo(c["antes"]), nombre_periodo(ultimo)
    miradas = [("total", "Cartera total del sector"),
               ("total_mismas", f"Las mismas {c['mismas']} uniones"),
               ("sin_vencida_mismas", f"Las mismas {c['mismas']}, sin cartera vencida")]
    cambios = [100 * (c[k][1] / c[k][0] - 1) for k, _ in miradas]
    tabla = {
        "Cómo se mira": [texto for _, texto in miradas],
        f"{antes} (mdp)": [f"{c[k][0]:,.0f}" for k, _ in miradas],
        f"{ahora} (mdp)": [f"{c[k][1]:,.0f}" for k, _ in miradas],
        "Cambio en pesos": [f"{v:+.1f}%" for v in cambios],
    }
    inflacion = INFLACION_ANUAL.get(ultimo)
    if inflacion is not None:
        tabla["Descontando inflación"] = [
            f"{descontar_inflacion(v, inflacion):+.1f}%" for v in cambios]
    st.table(tabla)

    creció = c["total_mismas"][1] - c["total_mismas"][0]
    vencida = c["vencida_mismas"][1] - c["vencida_mismas"][0]
    if 0 < vencida <= creció:
        st.markdown(
            f"En las mismas {c['mismas']} uniones la cartera creció {creció:,.0f} mdp, "
            f"y **{vencida:,.0f} mdp son aumento de cartera vencida**. Crecer en cartera "
            "no significa, por sí solo, prestar mucho más.")
    else:
        st.markdown(
            f"En las mismas {c['mismas']} uniones la cartera cambió {creció:+,.0f} mdp "
            f"y la cartera vencida {vencida:+,.0f} mdp.")

    doce = sector[sector["periodo"].between(restar_meses(ultimo, 11), ultimo)]
    alto = doce.loc[doce["cartera_total"].idxmax()]
    bajo = doce.loc[doce["cartera_total"].idxmin()]
    st.markdown(
        f"En los últimos {len(doce)} meses el saldo más alto fue en "
        f"{nombre_periodo(alto['periodo'])} ({alto['cartera_total']:,.0f} mdp) y el "
        f"más bajo en {nombre_periodo(bajo['periodo'])} "
        f"({bajo['cartera_total']:,.0f} mdp).")
    if inflacion is not None:
        st.caption(f"Inflación anual a {ahora}: {inflacion}% (INEGI, según "
                   f"[Expansión]({FUENTE_INFLACION})). El cambio descontando "
                   "inflación es cálculo propio.")


def panel_nota(consulta):
    """Nota de revisión redactada por la IA en línea, a petición."""
    st.markdown("#### Nota de revisión (IA en línea)")
    proveedor = pedir("GET", "/api/nota/proveedor")["proveedor"]
    st.caption(f"Se envían a {proveedor}, por internet, el nombre de la unión y sus "
               "cifras públicas de un año. No hay datos de personas.")
    quien = (consulta["institucion"], consulta["periodo"])
    if st.button("Redactar nota", key="redactar_nota"):
        st.session_state.pop("nota", None)
        try:
            with st.spinner("Redactando con la IA en línea…"):
                st.session_state["nota"] = pedir("POST", "/api/nota", json={
                    "institucion": quien[0], "periodo": quien[1]})
        except ErrorEntrada as error:
            st.warning(str(error))
    n = st.session_state.get("nota")
    if not n or (n["institucion"], n["periodo"]) != quien:
        return
    if n["ia_error"]:
        st.error(n["ia_error"])
    else:
        with st.container(border=True):
            st.markdown(n["nota"])
        st.caption(f"Redactada por {n['modelo']}. Es un borrador: revíselo antes de usarlo.")
        if n["cifras_no_vistas"]:
            st.warning("Cifras de la nota que NO están en los datos enviados: "
                       + ", ".join(n["cifras_no_vistas"]))
        else:
            st.success("Todas las cifras de la nota están en los datos enviados. "
                       "Esto no comprueba que estén bien interpretadas.")
    st.markdown("**Datos enviados** (para comprobar la nota)")
    st.dataframe(n["filas"], hide_index=True)


def panel_alerta(claves, mostrar):
    """El modelo corre en el servidor; aquí solo se pide y se muestra."""
    lista = pedir("GET", "/api/prioridad")
    medidas = pedir("GET", "/api/modelo")
    trimestre = lista["periodo"]

    st.markdown(f"Las {len(lista['lista'])} uniones con más señal de que su IMOR suba a "
                f"{nombre_periodo(lista['periodo_estimado'])}, entre {lista['con_datos']} "
                f"con datos suficientes a {nombre_periodo(trimestre)}.")
    st.dataframe(
        {"Prioridad": list(range(1, len(lista["lista"]) + 1)),
         "Institución": [mostrar(f["institucion"]) for f in lista["lista"]],
         "IMOR actual %": [round(f["imor"], 2) for f in lista["lista"]],
         "Señal (de 100)": [round(100 * f["senal"]) for f in lista["lista"]]},
        hide_index=True)
    acierto = medidas["acierto_prioridad"]
    st.markdown(
        f"**En los trimestres de prueba, de cada 10 señaladas subieron "
        f"{acierto['modelo']:.1f}.** Eligiendo al azar serían {acierto['azar']:.1f}; "
        f"eligiendo las de mayor IMOR, {acierto['mayor_imor']:.1f}.")
    st.warning(
        "Es un orden de revisión, no un pronóstico ni una lista de las peores: una "
        "unión con IMOR muy alto puede no aparecer. Estar en la lista no significa "
        "que la institución tenga problemas.")

    st.markdown("#### Consultar una institución")
    with st.form("consulta"):
        institucion = st.selectbox(
            "Institución (elige una o escribe su clave o nombre)", claves,
            format_func=mostrar, key="clave_modelo", accept_new_options=True)
        periodo = st.text_input("Datos al trimestre (AAAAMM)", value=str(trimestre),
                                key="periodo_modelo")
        enviar = st.form_submit_button("Consultar y guardar")
    if enviar:
        try:
            st.session_state["resultado"] = pedir("POST", "/api/alerta", json={
                "institucion": str(institucion or ""), "periodo": periodo.strip()})
        except ErrorEntrada as error:
            st.session_state["resultado"] = {"error": str(error)}

    r = st.session_state.get("resultado")
    if r and "error" in r:
        st.warning(r["error"])
    elif r:
        st.markdown(f"**{mostrar(r['institucion'])}** · consulta guardada con el número {r['id']}")
        c1, c2, c3 = st.columns(3)
        c1.metric(f"IMOR a {nombre_periodo(r['periodo'])}", f"{r['imor']:.2f}%")
        c2.metric(f"Estimación para {nombre_periodo(r['periodo_estimado'])}", r["estimacion"])
        c3.metric("Señal de alza del modelo", f"{100 * r['senal']:.0f} de 100")
        if r["usado_para_entrenar"]:
            st.info("De ese trimestre ya se sabe qué pasó y el modelo lo usó para "
                    "entrenar: esta estimación no sirve para medir su acierto.")
        historial = pedir("GET", f"/api/historial/{r['institucion']}")
        if historial:
            aciertos = sum(f["estimo"] == f["paso"] for f in historial)
            st.markdown(f"**En trimestres que no usó para entrenar** acertó {aciertos} "
                        f"de {len(historial)} con esta institución.")
            st.table({"Con datos a": [f["periodo"] for f in historial],
                      "Estimó": [f["estimo"] for f in historial],
                      "Pasó": [f["paso"] for f in historial]})

    if r and "error" not in r:
        panel_nota(r)

    st.markdown("#### Consultas guardadas")
    guardadas = pedir("GET", "/api/consultas")
    if not guardadas:
        st.caption("Todavía no hay consultas guardadas.")
    else:
        st.dataframe(
            {"Núm.": [g["id"] for g in guardadas],
             "Fecha": [g["fecha"] for g in guardadas],
             "Institución": [mostrar(g["institucion"]) for g in guardadas],
             "Datos a": [nombre_periodo(g["periodo"]) for g in guardadas],
             "IMOR %": [round(g["imor"], 2) for g in guardadas],
             "Estimación": [g["estimacion"] for g in guardadas],
             "Señal": [round(100 * g["senal"]) for g in guardadas]},
            hide_index=True)

    st.markdown("#### ¿Qué tan bueno es?")
    st.markdown(f"Entrenado con {medidas['entreno']:,} casos y probado con "
                f"{medidas['prueba']} casos de los 8 trimestres más recientes.")
    st.dataframe(medidas["resultados"], hide_index=True)
    (vn, fp), (fn, vp) = medidas["matriz"]
    st.markdown(f"De {vp + fn} alzas reales detectó **{vp}** y se le escaparon **{fn}**. "
                f"De {vn + fp} casos sin alza, dio **{fp}** falsas alarmas.")
    with st.expander("Variables que más usa el modelo"):
        st.table({"Variable": [v["variable"] for v in medidas["importancia"]],
                  "Peso relativo": [f"{100 * v['peso']:.0f}%" for v in medidas["importancia"]]})
        st.caption("El peso indica cuánto usa la variable, no que cause el cambio.")


instituciones, sector = datos()
nombres = cargar_nombres()


def cita(f):
    texto = f"{f['documento']} · {f['lugar']}"
    if f["pagina"]:
        fin = f["pagina_final"]
        texto += (f" · páginas {f['pagina']}–{fin} del PDF" if fin != f["pagina"]
                  else f" · página {f['pagina']} del PDF")
    return texto


def panel_documentos():
    with st.form("documentos"):
        pregunta = st.text_input(
            "Su pregunta", key="pregunta",
            placeholder="¿Por qué causas se puede revocar la autorización?")
        enviar = st.form_submit_button("Preguntar")
    if enviar:
        st.session_state.pop("respuesta_doc", None)
        try:
            with st.spinner("Buscando el pasaje y preguntando a la IA local…"):
                st.session_state["respuesta_doc"] = pedir(
                    "POST", "/api/documentos", json={"pregunta": pregunta})
        except ErrorEntrada as error:
            st.warning(str(error))
        except ErrorServidor as error:
            st.error(str(error))
    r = st.session_state.get("respuesta_doc")
    if not r:
        return
    st.markdown(f"**Pregunta:** {r['pregunta']}")
    if not r["encontrado"]:
        st.info(r["respuesta"])
        return
    usada = next((f for f in r["fuentes"] if f["usado"]), None)
    if r["ia_error"]:
        st.error(r["ia_error"] + " Abajo están los pasajes encontrados.")
    else:
        with st.container(border=True):
            st.markdown(r["respuesta"])
            if usada:
                st.markdown(f"**Fuente:** {cita(usada)}")
        st.caption(f"Redactada por {r['modelo']} en esta computadora. {r['aviso']}")
    if usada:
        if usada["lista_larga"]:
            st.warning("Este artículo trae una lista larga. La IA puede juntar u "
                       "omitir puntos: la lista válida es la del texto original.")
        st.markdown("**Texto exacto que se usó** (así se comprueba la respuesta)")
        if usada["incompleto"]:
            st.caption("Es solo una parte del artículo: el resto está en el PDF y "
                       "la IA no lo leyó.")
        with st.expander(cita(usada), expanded=True):
            st.text(usada["texto"])
    otros = [f for f in r["fuentes"] if not f["usado"]]
    if otros:
        st.markdown("**Otros pasajes encontrados** (no se usaron para responder)"
                    if usada else "**Pasajes encontrados**")
        for f in otros:
            with st.expander(cita(f)):
                st.text(f["texto"])


def mostrar(clave):
    return etiqueta(clave, nombres)


anios = sorted({p // 100 for p in sector["periodo"]})

st.title("Tendencias de las uniones de crédito")
st.caption("Fuente: CNBV, Portafolio de Información. "
           + ("" if nombres else "Instituciones con clave anónima. ")
           + "Cifras en millones de pesos (mdp) o porcentaje.")

with st.sidebar:
    st.header("Filtros")
    desde, hasta = st.select_slider("Años", options=anios, value=(anios[0], anios[-1]))
    elegida = st.selectbox("Comparar con una institución",
                           ["Ninguna"] + sorted(instituciones["institucion"].unique(),
                                                key=mostrar),
                           format_func=mostrar)

visibles = sector[sector["periodo"].between(desde * 100 + 1, hasta * 100 + 12)]
periodos = list(visibles["periodo"])
ultimo = periodos[-1]
fila = sector.set_index("periodo").loc[ultimo]
previo = sector.set_index("periodo").reindex([restar_meses(ultimo, 12)]).iloc[0]

pestana_sector, pestana_salto, pestana_inst, pestana_modelo, pestana_datos, pestana_docs = st.tabs(
    ["Sector", "¿Qué mueve la morosidad?", "Instituciones", "Alerta (modelo)",
     "Datos", "Documentos"])

with pestana_sector:
    st.subheader(f"Sector a {nombre_periodo(ultimo)}")
    columnas = st.columns(4)
    tarjetas = [("Cartera total (mdp)", "cartera_total", "{:,.0f}", "normal"),
                ("IMOR", "imor", "{:.2f}%", "inverse"),
                ("ICOR", "icor", "{:.2f}%", "normal"),
                ("ICAP", "icap", "{:.2f}%", "normal")]
    for col, (titulo, campo, formato, color) in zip(columnas, tarjetas):
        cambio = fila[campo] - previo[campo]
        col.metric(titulo, formato.format(fila[campo]),
                   None if cambio != cambio else f"{cambio:+,.2f} vs. un año antes",
                   delta_color=color)

    indicador = st.selectbox("Indicador", list(INDICADORES),
                             format_func=lambda c: INDICADORES[c][0])
    nombre, unidad = INDICADORES[indicador]
    lineas = [("Sector", serie(sector, indicador, periodos), AZUL)]
    propia = instituciones[instituciones["institucion"] == elegida]
    comparable = elegida != "Ninguna" and unidad == "%"
    if comparable:
        lineas.append((mostrar(elegida), serie(propia, indicador, periodos), NARANJA))
    st.plotly_chart(grafica(lineas, unidad), key="principal")

    if elegida != "Ninguna" and not comparable:
        # Distinta escala que el sector: gráfica aparte, nunca doble eje.
        st.markdown(f"**{mostrar(elegida)}**")
        st.plotly_chart(
            grafica([(mostrar(elegida), serie(propia, indicador, periodos), NARANJA)], unidad),
            key="institucion")
    if elegida != "Ninguna" and not propia["periodo"].isin(periodos).any():
        st.info(f"{mostrar(elegida)} no reportó en los años seleccionados.")

    st.markdown(texto_cambio(sector, indicador, ultimo))
    if indicador == "resultado_neto":
        st.caption("El resultado se acumula de enero a diciembre y se reinicia cada año.")

    bloque_cartera(instituciones, sector, ultimo)

    st.subheader("¿Cuántas uniones forman el sector?")
    conteo = grafica([("Uniones", serie(sector, "num_instituciones", periodos), AZUL)],
                     "Uniones que reportan", formato=",.0f")
    conteo.update_yaxes(rangemode="tozero")
    st.plotly_chart(conteo, key="conteo")

    primero = periodos[0]
    grupo = cambio_de_grupo(instituciones, primero, ultimo)
    st.markdown(
        f"**{grupo['al_inicio']}** uniones en {nombre_periodo(primero)} y "
        f"**{grupo['al_final']}** en {nombre_periodo(ultimo)}. De las primeras, "
        f"siguen {grupo['siguen']} y dejaron de aparecer {grupo['salieron']}. "
        f"Actuales que no estaban al inicio: {grupo['nuevas']}.")
    if grupo["salieron"]:
        detalle = ""
        if grupo["imor_salieron"] == grupo["imor_salieron"]:  # no es NaN
            detalle = (f" La morosidad típica (mediana) de las que salieron, en su "
                       f"último reporte, era {grupo['imor_salieron']:.2f}%; la de las "
                       f"que reportan en {nombre_periodo(ultimo)} es "
                       f"{grupo['imor_al_final']:.2f}%.")
        st.warning(
            "**Cuidado al comparar fechas: no es el mismo grupo.** Cada mes el sector "
            "suma solo a las que reportan; si sale una con mucha morosidad, su cartera "
            "vencida deja de contar." + detalle + " Estos datos no dicen por qué "
            "dejaron de aparecer. Los montos son pesos de cada fecha, sin descontar "
            "inflación.")

with pestana_salto:
    st.subheader("¿El cambio es de todo el sector o de una sola institución?")
    corte = st.selectbox("Periodo a analizar", periodos[::-1], format_func=nombre_periodo)
    excluida, aumento, imor = concentracion_imor(instituciones, corte)
    antes = restar_meses(corte, 3)
    tabla = imor.set_index("periodo")

    if excluida is None or antes not in tabla.index:
        st.info("No hay trimestre anterior con aumento de cartera vencida para comparar.")
    else:
        ventana = [p for p in tabla.index if restar_meses(corte, 24) <= p <= corte]
        st.plotly_chart(grafica([
            ("Con todas las uniones", serie(imor, "con_todas", ventana), AZUL),
            (f"Sin {mostrar(excluida)}", serie(imor, "sin_la_mayor", ventana), NARANJA),
        ], "IMOR %"), key="concentracion")
        a, b = tabla.loc[antes], tabla.loc[corte]
        st.markdown(
            f"**{mostrar(excluida)}** tuvo el mayor aumento de cartera vencida entre "
            f"{nombre_periodo(antes)} y {nombre_periodo(corte)}: "
            f"**{aumento:,.1f} mdp**.")
        st.table({
            "IMOR": ["Con todas las uniones", f"Sin {mostrar(excluida)}",
                     "Mediana de las instituciones"],
            nombre_periodo(antes): [f"{a[c]:.2f}%" for c in
                                    ("con_todas", "sin_la_mayor", "mediana")],
            nombre_periodo(corte): [f"{b[c]:.2f}%" for c in
                                    ("con_todas", "sin_la_mayor", "mediana")],
        })
        st.caption("La mediana es el IMOR de la institución de en medio: no la "
                   "arrastra una sola institución grande.")

with pestana_datos:
    st.dataframe(
        visibles.sort_values("periodo", ascending=False)
        [["periodo", "num_instituciones"] + list(INDICADORES)],
        hide_index=True)

with pestana_inst:
    st.subheader("Comparativo por institución")
    mes = st.selectbox("Mes", periodos[::-1], format_func=nombre_periodo, key="mes_comparativo")
    tabla_mes = instituciones[instituciones["periodo"] == mes].copy()
    tabla_mes.insert(0, "nombre", tabla_mes["institucion"].map(mostrar))
    columnas_mes = {
        "nombre": "Institución", "cartera_total": "Cartera (mdp)", "imor": "IMOR %",
        "icor": "ICOR %", "icap": "ICAP %", "capital_activo": "Capital/activo %",
        "resultado_neto": "Resultado del año (mdp)",
    }
    st.dataframe(
        tabla_mes.sort_values("cartera_total", ascending=False)[list(columnas_mes)]
        .rename(columns=columnas_mes).round(2),
        hide_index=True, height=500)
    st.caption(f"{len(tabla_mes)} instituciones. Clic en un encabezado para ordenar. "
               "ICOR «None»: no tiene cartera vencida.")

with pestana_modelo:
    st.subheader("¿Cuáles revisar primero?")
    st.caption("Estimación propia a partir de datos de la CNBV. No es un dato ni una "
               "calificación de la CNBV. Su acierto es limitado: sirve para decidir "
               "qué revisar primero, no para concluir.")
    try:
        panel_alerta(sorted(instituciones["institucion"].unique(), key=mostrar), mostrar)
    except ErrorServidor as error:
        st.error(str(error))

with pestana_docs:
    st.subheader("Pregunte a los documentos")
    st.caption("Responde solo con la Ley de Uniones de Crédito y las notas del "
               "boletín de la CNBV, usando una IA instalada en esta computadora: "
               "la pregunta no sale a internet.")
    panel_documentos()
