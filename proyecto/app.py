# =============================================================
#  app.py  —  Calculadora de Puente Armadura Tipo Warren
#  Interfaz web con Streamlit | Análisis Estructural
# =============================================================

import math
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from typing import Any

from warren import MATERIALES, GestorHistorial, ArmaduraWarren


# =============================================================
#  FUNCIÓN: DIAGRAMA PLOTLY (definida antes de ser llamada)
# =============================================================
def construir_diagrama(res: dict[str, Any], seguridad: dict[str, Any]) -> None:
    """Dibuja la armadura Warren con Plotly. Verde = Tensión, Rojo = Compresión."""

    L, H, n = res["L"], res["H"], res["paneles"]
    d = L / n

    nodos_sup = [(i * d, H) for i in range(n + 1)]
    nodos_inf = [(i * d, 0) for i in range(n + 1)]

    eval_dict = {e["id"]: e for e in seguridad["evaluacion_miembros"]}
    fuerza_max = max(abs(e["fuerza"]) for e in seguridad["evaluacion_miembros"]) or 1.0

    COLOR_TENSION     = "#16A34A"   # verde
    COLOR_COMPRESION  = "#DC2626"   # rojo
    COLOR_LIMITE      = "#D97706"   # ámbar
    COLOR_NODO_INF    = "#2563EB"   # azul
    COLOR_NODO_SUP    = "#F97316"   # naranja
    COLOR_APOYO       = "#475569"   # gris

    fig = go.Figure()

    def estilo_miembro(mid: str):
        e      = eval_dict.get(mid, {})
        fuerza = abs(e.get("fuerza", 0))
        color_nivel = e.get("color", "seguro")
        ancho  = max(2, int(fuerza / fuerza_max * 8) + 1)
        if color_nivel == "peligro":
            color = COLOR_COMPRESION
        elif color_nivel == "advertencia":
            color = COLOR_LIMITE
        else:
            color = COLOR_TENSION if e.get("tipo_esfuerzo") == "Tensión" else COLOR_COMPRESION
        return color, ancho, e

    def agregar_miembro(x0, y0, x1, y1, mid: str, etiqueta: str) -> None:
        color, ancho, e = estilo_miembro(mid)
        fuerza  = e.get("fuerza", 0)
        sigma   = e.get("sigma_MPa", 0)
        ratio   = e.get("ratio", 0)
        estado  = e.get("estado", "")
        tipo_e  = e.get("tipo_esfuerzo", "")
        fig.add_trace(go.Scatter(
            x=[x0, x1], y=[y0, y1],
            mode="lines",
            line=dict(color=color, width=ancho),
            name=etiqueta,
            hovertemplate=(
                f"<b>{etiqueta}</b><br>"
                f"Fuerza: {fuerza:.3f} kN<br>"
                f"Tipo: {tipo_e}<br>"
                f"σ = {sigma:.2f} MPa<br>"
                f"Ratio: {ratio:.3f}<br>"
                f"Estado: <b>{estado}</b>"
                f"<extra></extra>"
            ),
            showlegend=False,
        ))

    # ── Cordón inferior ───────────────────────────────────────
    for i in range(n):
        agregar_miembro(
            nodos_inf[i][0], 0,
            nodos_inf[i + 1][0], 0,
            f"CI{i + 1}", f"Cordón Inferior {i + 1}",
        )

    # ── Cordón superior ───────────────────────────────────────
    for i in range(n):
        agregar_miembro(
            nodos_sup[i][0], H,
            nodos_sup[i + 1][0], H,
            f"CS{i + 1}", f"Cordón Superior {i + 1}",
        )

    # ── Diagonales ────────────────────────────────────────────
    for i in range(n):
        if i % 2 == 0:
            x0, y0 = nodos_inf[i]
            x1, y1 = nodos_sup[i + 1]
        else:
            x0, y0 = nodos_sup[i]
            x1, y1 = nodos_inf[i + 1]
        agregar_miembro(x0, y0, x1, y1, f"D{i + 1}", f"Diagonal {i + 1}")

    # ── Nodos inferiores ──────────────────────────────────────
    fig.add_trace(go.Scatter(
        x=[p[0] for p in nodos_inf],
        y=[p[1] for p in nodos_inf],
        mode="markers",
        marker=dict(size=11, color=COLOR_NODO_INF, line=dict(color="white", width=2)),
        name="Nodos inferiores",
        hovertemplate="Nodo inferior — x = %{x:.2f} m<extra></extra>",
    ))

    # ── Nodos superiores ──────────────────────────────────────
    fig.add_trace(go.Scatter(
        x=[p[0] for p in nodos_sup],
        y=[p[1] for p in nodos_sup],
        mode="markers",
        marker=dict(size=11, color=COLOR_NODO_SUP, line=dict(color="white", width=2)),
        name="Nodos superiores",
        hovertemplate="Nodo superior — x = %{x:.2f} m<extra></extra>",
    ))

    # ── Apoyos triangulares ───────────────────────────────────
    base_tri = d * 0.12
    alt_tri  = H  * 0.13
    for sx in [0, L]:
        fig.add_shape(
            type="path",
            path=(
                f"M {sx},{0} "
                f"L {sx - base_tri},{-alt_tri} "
                f"L {sx + base_tri},{-alt_tri} Z"
            ),
            fillcolor=COLOR_APOYO,
            line=dict(color=COLOR_APOYO),
        )
    # Línea de rodillo bajo apoyo derecho
    fig.add_shape(
        type="line",
        x0=L - base_tri * 1.2, y0=-alt_tri * 1.1,
        x1=L + base_tri * 1.2, y1=-alt_tri * 1.1,
        line=dict(color=COLOR_APOYO, width=3),
    )

    # ── Cargas (flechas en nodos superiores interiores) ───────
    for i in range(1, n):
        xc = i * d
        fig.add_annotation(
            x=xc,  y=H,
            ax=xc, ay=H + H * 0.20,
            xref="x", yref="y", axref="x", ayref="y",
            showarrow=True,
            arrowhead=3, arrowsize=1.2,
            arrowwidth=2.5, arrowcolor="#F59E0B",
            text=f"{res['P_nodo']:.1f} kN",
            font=dict(size=8, color="#D97706"),
        )

    # ── Etiquetas de dimensiones ──────────────────────────────
    fig.add_annotation(
        x=L / 2, y=-H * 0.28,
        text=f"<b>L = {L} m</b>",
        showarrow=False,
        font=dict(size=12, color="#475569"),
    )
    fig.add_annotation(
        x=-d * 0.5, y=H / 2,
        text=f"<b>H = {H} m</b>",
        showarrow=False,
        font=dict(size=12, color="#475569"),
        textangle=-90,
    )

    # ── Trazas de leyenda ─────────────────────────────────────
    for color, etiq in [
        (COLOR_TENSION,    "Tensión"),
        (COLOR_COMPRESION, "Compresión"),
        (COLOR_LIMITE,     "Límite (>85%)"),
    ]:
        fig.add_trace(go.Scatter(
            x=[None], y=[None], mode="lines",
            line=dict(color=color, width=4),
            name=etiq, showlegend=True,
        ))

    # ── Layout final ──────────────────────────────────────────
    margen_x = d * 1.2
    margen_y = H * 0.50
    fig.update_layout(
        height=480,
        xaxis=dict(
            range=[-margen_x, L + margen_x],
            showgrid=False, zeroline=False, showticklabels=False,
        ),
        yaxis=dict(
            range=[-H * 0.40, H + margen_y],
            showgrid=False, zeroline=False, showticklabels=False,
            scaleanchor="x", scaleratio=1,
        ),
        plot_bgcolor="#F8FAFC",
        paper_bgcolor="#F8FAFC",
        legend=dict(
            orientation="h",
            yanchor="bottom", y=1.02,
            xanchor="right",  x=1,
            font=dict(size=12),
        ),
        margin=dict(l=50, r=50, t=50, b=30),
        hovermode="closest",
    )

    st.plotly_chart(fig, use_container_width=True)


# =============================================================
#  CONFIGURACIÓN DE PÁGINA
# =============================================================
st.set_page_config(
    page_title="Calculadora Warren",
    page_icon="🌉",
    layout="wide",
    initial_sidebar_state="expanded",
)

# =============================================================
#  ESTILOS GLOBALES
# =============================================================
st.markdown("""
<style>
/* Fuente general */
html, body, [class*="css"] {
    font-family: 'Segoe UI', Arial, sans-serif;
}

/* Encabezado principal */
.encabezado-principal {
    background: linear-gradient(135deg, #0F2744 0%, #1E3A5F 60%, #2563EB 100%);
    border-radius: 14px;
    padding: 30px 40px 22px 40px;
    margin-bottom: 20px;
    color: white;
}
.encabezado-principal h1 {
    margin: 0;
    font-size: 2rem;
    font-weight: 800;
    letter-spacing: 1px;
}
.encabezado-principal p {
    margin: 8px 0 0 0;
    color: #7FB3D3;
    font-size: 0.95rem;
}

/* Píldoras de especificación */
.pildora {
    background: #142D4C;
    border: 1px solid #2E5A8A;
    border-radius: 10px;
    padding: 12px 18px;
    text-align: center;
    color: white;
}
.pildora .etiq {
    font-size: 0.70rem;
    color: #7FB3D3;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}
.pildora .valor {
    font-size: 1.05rem;
    font-weight: 800;
    margin-top: 3px;
}

/* Nota informativa en sidebar */
.nota-info {
    background: rgba(37, 99, 235, 0.15);
    border-left: 4px solid #2563EB;
    border-radius: 6px;
    padding: 12px 14px;
    font-size: 0.84rem;
    color: #DBEAFE;
    margin-top: 12px;
    line-height: 1.6;
}

/* Sidebar oscuro */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #1E3A5F 0%, #0F2744 100%);
}
section[data-testid="stSidebar"] label {
    color: #7FB3D3 !important;
    font-weight: 600;
}
section[data-testid="stSidebar"] .stSelectbox > div,
section[data-testid="stSidebar"] .stNumberInput > div {
    color: white !important;
}
section[data-testid="stSidebar"] h2 {
    color: white !important;
}

/* Encabezados de secciones */
.seccion-titulo {
    font-size: 1.05rem;
    font-weight: 700;
    color: #1D4ED8;
    border-bottom: 2px solid #DBEAFE;
    padding-bottom: 6px;
    margin-bottom: 14px;
    margin-top: 6px;
}
</style>
""", unsafe_allow_html=True)


# =============================================================
#  ENCABEZADO PRINCIPAL
# =============================================================
st.markdown("""
<div class="encabezado-principal">
    <h1>🌉 PUENTE DE ARMADURA TIPO WARREN</h1>
    <p>Análisis Estructural por el Método de Secciones &nbsp;·&nbsp;
       Verificación de Esfuerzos Admisibles &nbsp;·&nbsp;
       Factor de Seguridad FS = 1.67</p>
</div>
""", unsafe_allow_html=True)

# Píldoras de especificaciones rápidas
col1, col2, col3, col4 = st.columns(4)
especificaciones = [
    ("Método de análisis", "Secciones"),
    ("Factor de seguridad", "FS = 1.67"),
    ("Materiales disponibles", "A36 · A572 · Al"),
    ("Rango de paneles", "2 — 20"),
]
for col, (etiq, val) in zip([col1, col2, col3, col4], especificaciones):
    col.markdown(
        f'<div class="pildora">'
        f'<div class="etiq">{etiq}</div>'
        f'<div class="valor">{val}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

st.markdown("<br>", unsafe_allow_html=True)


# =============================================================
#  BARRA LATERAL — PARÁMETROS DE ENTRADA
# =============================================================
with st.sidebar:
    st.markdown("## ⚙️ Parámetros de Entrada")
    st.markdown("---")

    L = st.number_input(
        "📏 Longitud total L (m)",
        min_value=1.0, max_value=500.0,
        value=20.0, step=1.0,
        help="Longitud total del puente en metros",
    )
    H = st.number_input(
        "📐 Altura H (m)",
        min_value=0.5, max_value=200.0,
        value=3.0, step=0.5,
        help="Altura de la armadura en metros",
    )
    paneles = st.number_input(
        "🔢 Número de paneles",
        min_value=2, max_value=20,
        value=6, step=1,
        help="Cantidad de paneles (recomendado: 4 a 12)",
    )
    P_total = st.number_input(
        "⬇️ Carga total P (kN)",
        min_value=1.0, max_value=10_000_000.0,
        value=500.0, step=10.0,
        help="Carga total distribuida en los nodos superiores interiores",
    )
    area_cm2 = st.number_input(
        "📦 Área de sección (cm²)",
        min_value=0.1, max_value=10_000.0,
        value=50.0, step=1.0,
        help="Área de la sección transversal de los miembros estructurales",
    )
    material = st.selectbox(
        "🔩 Material",
        options=list(MATERIALES.keys()),
        index=0,
        help="Material estructural del puente",
    )

    st.markdown("---")
    boton_calcular = st.button(
        "⚡ CALCULAR", type="primary", use_container_width=True
    )
    boton_limpiar = st.button(
        "🗑️ LIMPIAR", type="secondary", use_container_width=True
    )

    Fy_actual = MATERIALES[material]["Fy_MPa"]
    sigma_adm_actual = round(Fy_actual / 1.67, 1)
    relacion_HL = round(H / L, 3)

    st.markdown(f"""
    <div class="nota-info">
    <b>Material seleccionado:</b><br>
    Fy = {Fy_actual:.0f} MPa &nbsp;·&nbsp; σ_adm = {sigma_adm_actual} MPa<br><br>
    <b>Relación H/L actual:</b> {relacion_HL}<br>
    {"✅ Rango ideal (0.08–0.15)" if 0.08 <= relacion_HL <= 0.15 else
     "⚠️ Fuera del rango ideal (0.08–0.15)"}<br><br>
    <b>Notas de diseño:</b><br>
    • Paneles recomendados: 4–12<br>
    • Armadura Warren simétrica<br>
    • Carga distribuida en nodos sup.
    </div>
    """, unsafe_allow_html=True)


# =============================================================
#  ESTADO DE SESIÓN
# =============================================================
if "resultados"  not in st.session_state:
    st.session_state.resultados  = None
if "seguridad"   not in st.session_state:
    st.session_state.seguridad   = None
if "historial"   not in st.session_state:
    st.session_state.historial   = GestorHistorial()

# Limpiar
if boton_limpiar:
    st.session_state.resultados = None
    st.session_state.seguridad  = None
    st.rerun()


# =============================================================
#  LÓGICA DE CÁLCULO
# =============================================================
if boton_calcular:
    errores: list[str] = []
    if L <= 0:
        errores.append("La longitud L debe ser mayor que cero.")
    if H <= 0:
        errores.append("La altura H debe ser mayor que cero.")
    if P_total <= 0:
        errores.append("La carga P debe ser mayor que cero.")
    if not (2 <= paneles <= 20):
        errores.append("El número de paneles debe estar entre 2 y 20.")
    if area_cm2 <= 0:
        errores.append("El área de sección debe ser mayor que cero.")

    if errores:
        for err in errores:
            st.error(f"❌ {err}")
    else:
        with st.spinner("⏳ Calculando armadura..."):
            armadura  = ArmaduraWarren(L, H, paneles, P_total)
            seguridad = armadura.evaluar_seguridad(
                material=material,
                area_seccion_cm2=area_cm2,
            )
            res = armadura.resultados

            sigma_max = max(
                e["sigma_MPa"] for e in seguridad["evaluacion_miembros"]
            )

            # Guardar en historial
            st.session_state.historial.guardar({
                "timestamp":      res["timestamp"],
                "parametros": {
                    "L":        L,
                    "H":        H,
                    "paneles":  paneles,
                    "P":        P_total,
                    "area_cm2": area_cm2,
                    "material": material,
                },
                "veredicto":      seguridad["veredicto"],
                "nivel":          seguridad["nivel"],
                "fuerza_max":     res["fuerza_max"],
                "sigma_max_MPa":  round(sigma_max, 2),
                "criticos":       seguridad["miembros_criticos"],
                "sugerencias":    seguridad["sugerencias"],
            })

            st.session_state.resultados = res
            st.session_state.seguridad  = seguridad
            st.success("✅ Cálculo completado exitosamente.")


# =============================================================
#  PESTAÑAS PRINCIPALES
# =============================================================
tab_resumen, tab_miembros, tab_historial, tab_diagrama = st.tabs([
    "📊  Resumen",
    "📋  Tabla de Miembros",
    "📂  Historial",
    "🖼️  Diagrama",
])


# ─────────────────────────────────────────────────────────────
#  PESTAÑA 1 — RESUMEN
# ─────────────────────────────────────────────────────────────
with tab_resumen:
    res       = st.session_state.resultados
    seguridad = st.session_state.seguridad

    if res is None or seguridad is None:
        st.info(
            "ℹ️ Configure los parámetros en el panel lateral izquierdo "
            "y presione **⚡ CALCULAR** para iniciar el análisis."
        )
    else:
        nivel     = seguridad["nivel"]
        veredicto = seguridad["veredicto"]

        # ── Bandera de estado ─────────────────────────────────
        if nivel == "seguro":
            st.success(
                f"✅  **ESTADO: {veredicto}** — "
                f"Todos los miembros se encuentran dentro del rango admisible."
            )
        elif nivel == "advertencia":
            st.warning(
                f"⚠️  **ESTADO: {veredicto}** — "
                f"Algunos miembros están cercanos al límite admisible."
            )
        else:
            st.error(
                f"❌  **ESTADO: {veredicto}** — "
                f"Se detectaron miembros en condición de FALLA."
            )

        st.markdown(
            f"**Material:** {seguridad['material']} &nbsp;·&nbsp; "
            f"**σ_adm =** {seguridad['sigma_adm_MPa']} MPa &nbsp;·&nbsp; "
            f"**Área =** {seguridad['area_seccion_cm2']} cm²"
        )
        st.divider()

        # ── Métricas principales ──────────────────────────────
        st.markdown('<div class="seccion-titulo">📌 Métricas Principales</div>',
                    unsafe_allow_html=True)
        sigma_max = max(e["sigma_MPa"] for e in seguridad["evaluacion_miembros"])
        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Reacción Ra = Rb",   f"{res['Ra']} kN")
        m2.metric("Fuerza Máxima",      f"{res['fuerza_max']} kN")
        m3.metric("Tensión Máxima",     f"{sigma_max:.1f} MPa")
        m4.metric("Total de Miembros",  str(res["n_miembros"]))
        m5.metric("Ángulo Diagonal",    f"{res['angulo_deg']}°")

        st.divider()

        # ── Geometría y reacciones ────────────────────────────
        st.markdown('<div class="seccion-titulo">📐 Geometría y Reacciones</div>',
                    unsafe_allow_html=True)
        g1, g2, g3, g4 = st.columns(4)
        g1.metric("Longitud total L", f"{res['L']} m")
        g2.metric("Altura H",         f"{res['H']} m")
        g3.metric("Long. de panel d", f"{res['d']} m")
        g4.metric("Long. diagonal",   f"{res['long_diag']} m")

        g5, g6, g7, g8 = st.columns(4)
        g5.metric("Carga total P",    f"{res['P_total']} kN")
        g6.metric("Carga por nodo",   f"{res['P_nodo']} kN")
        g7.metric("Relación H/L",     f"{res['H'] / res['L']:.3f}")
        g8.metric("Número de paneles", str(res["paneles"]))

        st.divider()

        # ── Semáforo de seguridad ─────────────────────────────
        st.markdown('<div class="seccion-titulo">🛡️ Semáforo de Seguridad</div>',
                    unsafe_allow_html=True)
        n_seg  = sum(1 for e in seguridad["evaluacion_miembros"] if e["color"] == "seguro")
        n_adv  = sum(1 for e in seguridad["evaluacion_miembros"] if e["color"] == "advertencia")
        n_pel  = sum(1 for e in seguridad["evaluacion_miembros"] if e["color"] == "peligro")

        cs, ca, cp = st.columns(3)
        cs.metric("✅ Miembros Seguros",  n_seg)
        ca.metric("⚠️ En Límite",         n_adv)
        cp.metric("❌ En Falla",          n_pel)

        if seguridad["miembros_criticos"]:
            st.error(
                f"Miembros en falla: **{', '.join(seguridad['miembros_criticos'])}**"
            )
        if seguridad["miembros_advertencia"]:
            st.warning(
                f"Miembros en límite: **{', '.join(seguridad['miembros_advertencia'])}**"
            )

        st.divider()

        # ── Sugerencias de diseño ─────────────────────────────
        st.markdown('<div class="seccion-titulo">💡 Sugerencias de Diseño</div>',
                    unsafe_allow_html=True)
        for sug in seguridad["sugerencias"]:
            if nivel == "seguro":
                st.success(f"✅ {sug}")
            elif nivel == "advertencia":
                st.warning(f"⚠️ {sug}")
            else:
                st.error(f"❌ {sug}")


# ─────────────────────────────────────────────────────────────
#  PESTAÑA 2 — TABLA DE MIEMBROS
# ─────────────────────────────────────────────────────────────
with tab_miembros:
    res       = st.session_state.resultados
    seguridad = st.session_state.seguridad

    if res is None or seguridad is None:
        st.info("ℹ️ Realice un cálculo primero para ver la tabla de miembros.")
    else:
        st.markdown('<div class="seccion-titulo">📋 Fuerzas Internas en Miembros</div>',
                    unsafe_allow_html=True)

        # Construir DataFrame
        filas = []
        for e in seguridad["evaluacion_miembros"]:
            filas.append({
                "ID":             e["id"],
                "Nombre":         e["nombre"],
                "Tipo":           e["tipo_esfuerzo"],
                "Fuerza (kN)":    e["fuerza"],
                "Long. (m)":      e["longitud"],
                "σ (MPa)":        e["sigma_MPa"],
                "σ_adm (MPa)":    e["sigma_adm_MPa"],
                "Ratio":          e["ratio"],
                "Estado":         e["estado"],
            })

        df = pd.DataFrame(filas)

        def colorear_fila(fila):
            estado = fila["Estado"]
            if estado == "FALLA":
                return ["background-color:#FEE2E2; color:#DC2626; font-weight:bold"] * len(fila)
            elif estado == "LÍMITE":
                return ["background-color:#FEF3C7; color:#D97706; font-weight:bold"] * len(fila)
            else:
                return ["background-color:#DCFCE7; color:#16A34A"] * len(fila)

        df_estilado = df.style.apply(colorear_fila, axis=1).format({
            "Fuerza (kN)": "{:.3f}",
            "Long. (m)":   "{:.3f}",
            "σ (MPa)":     "{:.2f}",
            "σ_adm (MPa)": "{:.1f}",
            "Ratio":       "{:.3f}",
        })

        st.dataframe(df_estilado, use_container_width=True, height=520)

        st.markdown("---")
        st.caption(
            f"**Total de miembros:** {res['n_miembros']} &nbsp;·&nbsp; "
            f"**Ra = Rb =** {res['Ra']} kN &nbsp;·&nbsp; "
            f"**Ángulo diagonal =** {res['angulo_deg']}°"
        )

        # ── Filtro rápido ─────────────────────────────────────
        with st.expander("🔍 Filtrar tabla por tipo de miembro"):
            tipo_sel = st.selectbox(
                "Mostrar",
                ["Todos los miembros", "Cordón Superior", "Cordón Inferior", "Diagonal"],
            )
            if tipo_sel != "Todos los miembros":
                df_filtrado = df[df["Nombre"].str.contains(tipo_sel, case=False)]
                st.dataframe(df_filtrado, use_container_width=True)

        # ── Descarga del DataFrame ────────────────────────────
        csv = df.to_csv(index=False, encoding="utf-8")
        st.download_button(
            label="⬇️ Descargar tabla como CSV",
            data=csv,
            file_name=f"miembros_warren_{res['timestamp'].replace(':', '-').replace(' ', '_')}.csv",
            mime="text/csv",
        )


# ─────────────────────────────────────────────────────────────
#  PESTAÑA 3 — HISTORIAL
# ─────────────────────────────────────────────────────────────
with tab_historial:
    st.markdown('<div class="seccion-titulo">📂 Historial de Cálculos</div>',
                unsafe_allow_html=True)

    gestor_hist = st.session_state.historial
    registros   = gestor_hist.obtener_todos()

    col_info, col_borrar = st.columns([4, 1])
    with col_info:
        st.caption(f"Total de registros almacenados: **{len(registros)}**")
    with col_borrar:
        if st.button("🗑️ Borrar historial", type="secondary", use_container_width=True):
            gestor_hist.limpiar()
            st.rerun()

    if not registros:
        st.info(
            "ℹ️ No hay registros guardados. "
            "Cada vez que calcule, el resultado se almacenará aquí automáticamente."
        )
    else:
        filas_hist = []
        for r in registros:
            p = r.get("parametros", {})
            filas_hist.append({
                "Fecha":         r.get("timestamp", ""),
                "L (m)":         p.get("L", ""),
                "H (m)":         p.get("H", ""),
                "Paneles":       p.get("paneles", ""),
                "P (kN)":        p.get("P", ""),
                "Área (cm²)":    p.get("area_cm2", ""),
                "Material":      p.get("material", ""),
                "Estado":        r.get("veredicto", ""),
                "Fmax (kN)":     r.get("fuerza_max", ""),
                "σmax (MPa)":    r.get("sigma_max_MPa", ""),
            })

        df_hist = pd.DataFrame(filas_hist)

        def colorear_veredicto(val):
            if val == "PELIGROSO":
                return "background-color:#FEE2E2; color:#DC2626; font-weight:bold"
            elif val == "PRECAUCIÓN":
                return "background-color:#FEF3C7; color:#D97706; font-weight:bold"
            elif val == "SEGURO":
                return "background-color:#DCFCE7; color:#16A34A; font-weight:bold"
            return ""

        df_hist_estilado = df_hist.style.applymap(
            colorear_veredicto, subset=["Estado"]
        )
        st.dataframe(df_hist_estilado, use_container_width=True, height=420)

        # Descarga del historial
        csv_hist = df_hist.to_csv(index=False, encoding="utf-8")
        st.download_button(
            label="⬇️ Descargar historial como CSV",
            data=csv_hist,
            file_name="historial_warren.csv",
            mime="text/csv",
        )

        # Detalle del último cálculo
        with st.expander("📄 Ver sugerencias del último cálculo"):
            ultimo = registros[0]
            st.markdown(f"**Fecha:** {ultimo.get('timestamp', '')}")
            st.markdown(f"**Veredicto:** {ultimo.get('veredicto', '')}")
            for sug in ultimo.get("sugerencias", []):
                nivel_ult = ultimo.get("nivel", "seguro")
                if nivel_ult == "seguro":
                    st.success(f"✅ {sug}")
                elif nivel_ult == "advertencia":
                    st.warning(f"⚠️ {sug}")
                else:
                    st.error(f"❌ {sug}")


# ─────────────────────────────────────────────────────────────
#  PESTAÑA 4 — DIAGRAMA
# ─────────────────────────────────────────────────────────────
with tab_diagrama:
    res       = st.session_state.resultados
    seguridad = st.session_state.seguridad

    if res is None or seguridad is None:
        st.info(
            "ℹ️ Realice un cálculo primero para visualizar el diagrama de la armadura."
        )
    else:
        st.markdown('<div class="seccion-titulo">🖼️ Diagrama de la Armadura Warren</div>',
                    unsafe_allow_html=True)
        st.caption(
            "🟢 **Verde** = Tensión &nbsp;·&nbsp; "
            "🔴 **Rojo** = Compresión &nbsp;·&nbsp; "
            "🟡 **Ámbar** = Miembro en límite (>85%) &nbsp;·&nbsp; "
            "Grosor de línea proporcional a la magnitud de la fuerza"
        )

        construir_diagrama(res, seguridad)

        # Estadísticas rápidas del diagrama
        st.divider()
        st.markdown("**Resumen de miembros en el diagrama:**")
        d1, d2, d3, d4, d5 = st.columns(5)
        d1.metric("Cordones superiores", str(res["paneles"]))
        d2.metric("Cordones inferiores", str(res["paneles"]))
        d3.metric("Diagonales",          str(res["paneles"]))
        d4.metric("Nodos totales",       str(2 * (res["paneles"] + 1)))
        d5.metric("Long. diagonal",      f"{res['long_diag']} m")
