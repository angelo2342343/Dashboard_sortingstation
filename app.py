import os
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()

st.set_page_config(
    page_title="Panel de Producción & OEE | Sorting Station",
    page_icon="🏭",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -----------------------------------------------------------------------------
# ESTILO MINIMALISTA EN MODO CLARO CON ESPACIADO GENEROSO
# -----------------------------------------------------------------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@500;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', sans-serif;
        color: #0F172A;
    }

    [data-testid="stAppViewContainer"] {
        background-color: #F4F6F9;
    }

    [data-testid="stSidebar"] {
        background-color: #FFFFFF;
        border-right: 1px solid #E2E8F0;
    }

    /* Amplio margen general para que los elementos respiren */
    .block-container {
        padding-top: 2.5rem;
        padding-bottom: 4rem;
        padding-left: 3rem;
        padding-right: 3rem;
        max-width: 1440px;
    }

    /* Encabezado principal */
    .header-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 14px;
        padding: 1.6rem 2rem;
        margin-bottom: 2rem;
        display: flex;
        justify-content: space-between;
        align-items: center;
        box-shadow: 0 2px 10px rgba(15, 23, 42, 0.03);
    }
    .header-title {
        font-size: 1.65rem;
        font-weight: 700;
        color: #0F172A;
        letter-spacing: -0.02em;
        margin: 0;
    }
    .header-sub {
        font-size: 0.92rem;
        color: #64748B;
        margin: 0.35rem 0 0 0;
    }

    /* Píldora de estado de línea */
    .status-pill {
        display: inline-flex;
        align-items: center;
        gap: 10px;
        padding: 10px 18px;
        border-radius: 999px;
        font-size: 0.85rem;
        font-weight: 700;
        letter-spacing: 0.04em;
    }
    .status-run {
        background: #ECFDF5;
        color: #047857;
        border: 1px solid #A7F3D0;
    }
    .status-stop {
        background: #FEF2F2;
        color: #B91C1C;
        border: 1px solid #FECACA;
    }
    .dot-run {
        height: 10px; width: 10px; border-radius: 50%;
        background-color: #10B981;
        box-shadow: 0 0 0 4px rgba(16, 185, 129, 0.2);
    }
    .dot-stop {
        height: 10px; width: 10px; border-radius: 50%;
        background-color: #EF4444;
    }

    /* Títulos de sección con amplio margen superior */
    .section-header {
        margin-top: 2.4rem;
        margin-bottom: 1.1rem;
    }
    .section-kicker {
        font-size: 0.78rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.09em;
        color: #1D4ED8;
        margin-bottom: 0.25rem;
    }
    .section-title {
        font-size: 1.25rem;
        font-weight: 700;
        color: #0F172A;
        margin: 0;
    }
    .section-desc {
        font-size: 0.92rem;
        color: #475569;
        margin-top: 0.3rem;
        line-height: 1.5;
    }

    /* Tarjetas de contadores en tiempo real */
    .kpi-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 14px;
        padding: 1.4rem 1.6rem;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
        height: 100%;
    }
    .kpi-label {
        font-size: 0.82rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #64748B;
        margin-bottom: 0.55rem;
    }
    .kpi-value {
        font-family: 'JetBrains Mono', monospace;
        font-size: 2.4rem;
        font-weight: 700;
        color: #0F172A;
        line-height: 1.15;
    }
    .kpi-foot {
        font-size: 0.84rem;
        color: #475569;
        margin-top: 0.65rem;
        line-height: 1.4;
    }

    /* Tarjetas OEE (st.metric estilizado en blanco) */
    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        padding: 1.25rem 1.4rem;
        border-radius: 14px;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
    }
    div[data-testid="stMetricLabel"] {
        font-size: 0.88rem !important;
        font-weight: 600 !important;
        color: #475569 !important;
        margin-bottom: 0.35rem !important;
    }
    div[data-testid="stMetricValue"] {
        font-family: 'JetBrains Mono', monospace;
        font-size: 1.85rem !important;
        color: #0F172A !important;
    }

    /* Caja explicativa debajo de cada gráfico */
    .chart-guide {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-left: 4px solid #1D4ED8;
        border-radius: 10px;
        padding: 1.1rem 1.35rem;
        margin-top: 0.6rem;
        margin-bottom: 2rem;
        font-size: 0.9rem;
        line-height: 1.6;
        color: #334155;
    }
    .chart-guide strong {
        color: #0F172A;
    }
    .chart-insight {
        display: inline-block;
        margin-top: 0.45rem;
        padding: 4px 10px;
        background: #EFF6FF;
        color: #1E40AF;
        border-radius: 6px;
        font-weight: 600;
        font-size: 0.84rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Nueva paleta de colores profesional y armónica para modo claro
PALETA_ZONAS = {
    "Rampa 1 (Azules)": "#2563EB",   # Azul Cobalto
    "Rampa 2 (Verdes)": "#059669",   # Verde Esmeralda
    "Rampa 3 (Rechazo)": "#D97706",  # Ámbar Terracota
}


@st.cache_resource
def init_supabase() -> Client:
    """Conecta con Supabase leyendo .env (local) o st.secrets (nube)."""
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url or not key:
        url = st.secrets["SUPABASE_URL"]
        key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)


def cargar_datos(supabase: Client):
    """Consulta las tablas clasificacion, estado_linea y produccion."""
    res_clas = supabase.table("clasificacion").select("*").order("id", desc=True).limit(1000).execute()
    res_est = supabase.table("estado_linea").select("*").order("id", desc=True).limit(1000).execute()
    res_prod = supabase.table("produccion").select("*").order("id", desc=True).execute()

    df_clas = pd.DataFrame(res_clas.data) if res_clas.data else pd.DataFrame(
        columns=["id", "created_at", "fecha", "turno", "zona", "cantidad", "es_defectuosa"]
    )
    df_est = pd.DataFrame(res_est.data) if res_est.data else pd.DataFrame(
        columns=["id", "created_at", "fecha", "turno", "estado", "causa_parada", "duracion_min"]
    )
    df_prod = pd.DataFrame(res_prod.data) if res_prod.data else pd.DataFrame(
        columns=[
            "id", "fecha", "turno", "cantidad_programada", "cantidad_producida",
            "cantidad_defectuosa", "tiempo_programado_min", "tiempo_parada_min",
            "capacidad_nominal_ppm", "estado_turno",
        ]
    )
    return df_clas, df_est, df_prod


def obtener_contadores_y_estado(df_clas: pd.DataFrame, df_est: pd.DataFrame) -> dict:
    """Obtiene los contadores acumulados por rampa y el estado actual de la línea."""
    r1 = int(df_clas[df_clas["zona"] == "Rampa 1 (Azules)"]["cantidad"].sum()) if not df_clas.empty else 0
    r2 = int(df_clas[df_clas["zona"] == "Rampa 2 (Verdes)"]["cantidad"].sum()) if not df_clas.empty else 0
    r3 = int(df_clas[df_clas["zona"] == "Rampa 3 (Rechazo)"]["cantidad"].sum()) if not df_clas.empty else 0
    total = r1 + r2 + r3

    en_marcha = False
    if not df_est.empty:
        ultimo = df_est.iloc[0]
        if "PLC" in str(ultimo.get("causa_parada", "")) or ultimo.get("causa_parada") == "Operación normal":
            en_marcha = ultimo["estado"] == "STOP"
        else:
            en_marcha = ultimo["estado"] == "RUN"

    return {"total": total, "r1": r1, "r2": r2, "r3": r3, "en_marcha": en_marcha}


def calcular_indicadores_oee(df_clas: pd.DataFrame, df_est: pd.DataFrame, df_prod: pd.DataFrame) -> dict:
    """Calcula Eficiencia, Tasa de defectos, Disponibilidad, Rendimiento, Calidad y OEE sin división entre cero."""
    cant_prog = float(df_prod["cantidad_programada"].sum()) if not df_prod.empty else 0.0
    cant_prod_tabla = float(df_prod["cantidad_producida"].sum()) if not df_prod.empty else 0.0
    cant_def_tabla = float(df_prod["cantidad_defectuosa"].sum()) if not df_prod.empty else 0.0

    cant_prod_vivo = float(df_clas["cantidad"].sum()) if not df_clas.empty else 0.0
    cant_def_vivo = float(df_clas[df_clas["es_defectuosa"] == True]["cantidad"].sum()) if not df_clas.empty else 0.0

    cant_prod = max(cant_prod_tabla, cant_prod_vivo)
    cant_def = max(cant_def_tabla, cant_def_vivo)

    tiempo_prog = float(df_prod["tiempo_programado_min"].sum()) if not df_prod.empty else 0.0
    parada_tabla = float(df_prod["tiempo_parada_min"].sum()) if not df_prod.empty else 0.0
    parada_vivo = float(df_est[df_est["estado"] == "STOP"]["duracion_min"].sum()) if not df_est.empty else 0.0
    tiempo_parada = max(parada_tabla, parada_vivo)

    cap_nominal = float(df_prod["capacidad_nominal_ppm"].mean()) if not df_prod.empty else 0.0
    tiempo_operativo = max(tiempo_prog - tiempo_parada, 0.0)

    eficiencia = (cant_prod / cant_prog * 100.0) if cant_prog > 0 else 0.0
    tasa_defectos = (cant_def / cant_prod * 100.0) if cant_prod > 0 else 0.0
    disponibilidad = ((tiempo_prog - tiempo_parada) / tiempo_prog * 100.0) if tiempo_prog > 0 else 0.0
    rendimiento = (cant_prod / (cap_nominal * tiempo_operativo) * 100.0) if (cap_nominal * tiempo_operativo) > 0 else 0.0
    calidad = ((cant_prod - cant_def) / cant_prod * 100.0) if cant_prod > 0 else 0.0
    oee = (disponibilidad / 100.0) * (rendimiento / 100.0) * (calidad / 100.0) * 100.0

    return {
        "eficiencia": round(eficiencia, 1),
        "tasa_defectos": round(tasa_defectos, 1),
        "disponibilidad": round(disponibilidad, 1),
        "rendimiento": round(rendimiento, 1),
        "calidad": round(calidad, 1),
        "oee": round(oee, 1),
        "meta": int(cant_prog),
        "defectuosas": int(cant_def),
    }


def estilizar_figura_clara(fig, titulo: str):
    """Aplica fondo blanco limpio y separa título de leyenda para evitar superposiciones."""
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        height=410,
        title=dict(
            text=f"<b>{titulo}</b>",
            font=dict(size=16, color="#0F172A", family="Plus Jakarta Sans, sans-serif"),
            x=0.02,
            y=0.95,
        ),
        margin=dict(l=30, r=30, t=95, b=50),
        font=dict(family="Plus Jakarta Sans, sans-serif", size=13, color="#334155"),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.04,
            xanchor="left",
            x=0.02,
            title=None,
            bgcolor="rgba(255,255,255,0.8)",
        ),
    )
    fig.update_xaxes(showgrid=False, linecolor="#CBD5E1", tickfont=dict(color="#475569"))
    fig.update_yaxes(gridcolor="#F1F5F9", linecolor="#CBD5E1", zeroline=False, tickfont=dict(color="#475569"))
    return fig


def render_vista_monitoreo(df_clas: pd.DataFrame, df_est: pd.DataFrame, df_prod: pd.DataFrame):
    """Renderiza el dashboard completo con amplio espaciado y explicaciones en cada gráfico."""
    contadores = obtener_contadores_y_estado(df_clas, df_est)
    kpis = calcular_indicadores_oee(df_clas, df_est, df_prod)

    # 1. ENCABEZADO Y ESTADO EN VIVO
    estado_html = (
        '<div class="status-pill status-run"><span class="dot-run"></span>LÍNEA EN OPERACIÓN (RUN)</div>'
        if contadores["en_marcha"]
        else '<div class="status-pill status-stop"><span class="dot-stop"></span>LÍNEA DETENIDA (STOP)</div>'
    )
    st.markdown(
        f"""
        <div class="header-card">
            <div>
                <h1 class="header-title">Estación de Clasificación · Panel de Producción y OEE</h1>
                <p class="header-sub">Integración en tiempo real: CODESYS Control Win V3 · Factory I/O · Supabase</p>
            </div>
            {estado_html}
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 2. SECCIÓN DE CONTADORES EN TIEMPO REAL
    st.markdown(
        """
        <div class="section-header">
            <div class="section-kicker">Telemetría del PLC</div>
            <h2 class="section-title">Contadores de producción en tiempo real</h2>
            <p class="section-desc">Lectura directa de las piezas clasificadas por los sensores ópticos y capacitivos hacia cada rampa.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4, gap="large")
    tarjetas = [
        (c1, "Total Clasificado", contadores["total"], f"Meta programada: {kpis['meta']} unidades", "#1E293B"),
        (c2, "Rampa 1 · Azules", contadores["r1"], "Piezas conformes · Línea A", "#2563EB"),
        (c3, "Rampa 2 · Verdes", contadores["r2"], "Piezas conformes · Línea B", "#059669"),
        (c4, "Rampa 3 · Metálicas", contadores["r3"], "Piezas desviadas / rechazo", "#D97706"),
    ]
    for col, titulo, valor, pie, color in tarjetas:
        col.markdown(
            f"""
            <div class="kpi-card" style="border-top: 4px solid {color};">
                <div class="kpi-label">{titulo}</div>
                <div class="kpi-value">{valor}</div>
                <div class="kpi-foot">{pie}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # 3. GRÁFICOS DE PRODUCCIÓN (CON AMPLIO ESPACIO Y EXPLICACIÓN INTUITIVA)
    st.markdown(
        """
        <div class="section-header">
            <div class="section-kicker">¿Cuánto producimos?</div>
            <h2 class="section-title">Distribución por rampa y ritmo de producción por hora</h2>
        </div>
        """,
        unsafe_allow_html=True,
    )

    g_izq, g_der = st.columns(2, gap="large")

    with g_izq:
        resumen_zona = pd.DataFrame({
            "Zona": ["Rampa 1 (Azules)", "Rampa 2 (Verdes)", "Rampa 3 (Rechazo)"],
            "Piezas": [contadores["r1"], contadores["r2"], contadores["r3"]],
        })
        fig_bar = px.bar(
            resumen_zona,
            x="Zona",
            y="Piezas",
            color="Zona",
            color_discrete_map=PALETA_ZONAS,
            text_auto=True,
            labels={"Zona": "Zona de descarga", "Piezas": "Unidades acumuladas"},
        )
        fig_bar.update_traces(textposition="outside", cliponaxis=False)
        fig_bar.update_layout(showlegend=False)
        st.plotly_chart(estilizar_figura_clara(fig_bar, "Distribución acumulada por zona"), use_container_width=True)

        zona_lider = resumen_zona.sort_values("Piezas", ascending=False).iloc[0]["Zona"] if contadores["total"] > 0 else "Sin datos aún"
        st.markdown(
            f"""
            <div class="chart-guide">
                <strong>¿Cómo leer este gráfico?</strong> Compara el volumen total acumulado en cada rampa de salida. 
                Las barras azul y verde representan producción válida; la barra ámbar (Rampa 3) concentra las piezas metálicas desviadas.<br>
                <span class="chart-insight">Lectura actual: Mayor flujo en {zona_lider} ({contadores['total']} piezas totales).</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with g_der:
        if not df_clas.empty and "created_at" in df_clas.columns:
            df_hora = df_clas.copy()
            df_hora["hora"] = pd.to_datetime(df_hora["created_at"]).dt.floor("h")
            serie_hora = df_hora.groupby(["hora", "zona"], as_index=False)["cantidad"].sum()
            fig_line = px.line(
                serie_hora,
                x="hora",
                y="cantidad",
                color="zona",
                markers=True,
                color_discrete_map=PALETA_ZONAS,
                labels={"hora": "Franja horaria", "cantidad": "Piezas clasificadas", "zona": "Rampa"},
            )
            fig_line.update_traces(line=dict(width=3), marker=dict(size=8))
            st.plotly_chart(estilizar_figura_clara(fig_line, "Evolución de producción por hora"), use_container_width=True)
        else:
            st.info("Esperando marcas horarias desde el PLC para trazar la curva...")

        st.markdown(
            """
            <div class="chart-guide">
                <strong>¿Cómo leer este gráfico?</strong> Muestra la cadencia de salida de piezas en cada franja horaria. 
                Una pendiente ascendente sostenida indica flujo estable en la faja; una caída o línea plana señala detenciones o baja alimentación.<br>
                <span class="chart-insight">Utilidad: Permite detectar en qué hora del turno bajó la velocidad de la línea.</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # 4. INDICADORES OEE (FASE 5)
    st.markdown(
        """
        <div class="section-header">
            <div class="section-kicker">Indicadores Clave de Desempeño</div>
            <h2 class="section-title">Eficiencia Global de Equipos (OEE) y Calidad</h2>
            <p class="section-desc">Responde de un vistazo: ¿cuánto producimos frente a la meta?, ¿con qué calidad? y ¿cuánto tiempo estuvo disponible la máquina?</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    o1, o2, o3 = st.columns(3, gap="large")
    o1.metric("OEE Global (Disponibilidad × Rendimiento × Calidad)", f"{kpis['oee']}%")
    o2.metric("Eficiencia de Producción (vs. Meta del Turno)", f"{kpis['eficiencia']}%")
    o3.metric("Disponibilidad Operativa (Tiempo Útil)", f"{kpis['disponibilidad']}%")

    st.markdown("<div style='height: 0.9rem;'></div>", unsafe_allow_html=True)

    o4, o5, o6 = st.columns(3, gap="large")
    o4.metric("Rendimiento (Velocidad Real vs. Nominal)", f"{kpis['rendimiento']}%")
    o5.metric("Calidad (Piezas Conformes)", f"{kpis['calidad']}%")
    o6.metric("Tasa de Defectos (Rechazo Rampa 3)", f"{kpis['tasa_defectos']}%")

    # 5. DIAGNÓSTICO DE PARADAS (PARETO + LÍNEA DE TIEMPO)
    st.markdown(
        """
        <div class="section-header">
            <div class="section-kicker">¿Por qué paramos?</div>
            <h2 class="section-title">Análisis de causas de parada y continuidad de marcha</h2>
        </div>
        """,
        unsafe_allow_html=True,
    )

    p_izq, p_der = st.columns(2, gap="large")

    with p_izq:
        df_paradas = df_est[df_est["estado"] == "STOP"] if not df_est.empty else pd.DataFrame()
        if not df_paradas.empty:
            pareto = (
                df_paradas.groupby("causa_parada", as_index=False)["duracion_min"]
                .sum()
                .sort_values("duracion_min", ascending=False)
            )
            total_min = pareto["duracion_min"].sum()
            pareto["acumulado"] = (pareto["duracion_min"].cumsum() / total_min * 100.0) if total_min > 0 else 0.0

            fig_pareto = make_subplots(specs=[[{"secondary_y": True}]])
            fig_pareto.add_trace(
                go.Bar(
                    x=pareto["causa_parada"],
                    y=pareto["duracion_min"],
                    name="Minutos detenidos",
                    marker_color="#2563EB",
                ),
                secondary_y=False,
            )
            fig_pareto.add_trace(
                go.Scatter(
                    x=pareto["causa_parada"],
                    y=pareto["acumulado"],
                    name="% Acumulado",
                    mode="lines+markers",
                    line=dict(color="#D97706", width=3),
                    marker=dict(size=8),
                ),
                secondary_y=True,
            )
            fig_pareto = estilizar_figura_clara(fig_pareto, "Diagrama de Pareto de causas de parada")
            fig_pareto.update_yaxes(title_text="Minutos perdidos", secondary_y=False)
            fig_pareto.update_yaxes(title_text="% Acumulado", range=[0, 108], secondary_y=True, showgrid=False)
            st.plotly_chart(fig_pareto, use_container_width=True)

            causa_principal = pareto.iloc[0]["causa_parada"]
            min_principal = round(pareto.iloc[0]["duracion_min"], 1)
        else:
            st.info("No se registran paradas en el filtro actual.")
            causa_principal, min_principal = "Ninguna", 0

        st.markdown(
            f"""
            <div class="chart-guide">
                <strong>¿Cómo leer el Diagrama de Pareto?</strong> Ordena las fallas de mayor a menor impacto en minutos (barras azules). 
                La línea ámbar muestra el porcentaje acumulado: las causas ubicadas antes de llegar al <strong>80%</strong> son las prioridades críticas de mantenimiento.<br>
                <span class="chart-insight">Foco prioritario: "{causa_principal}" ({min_principal} min acumulados).</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with p_der:
        if not df_est.empty and "created_at" in df_est.columns:
            df_tl = df_est.sort_values("created_at")
            fig_tl = px.scatter(
                df_tl,
                x="created_at",
                y="estado",
                color="estado",
                size="duracion_min",
                hover_data=["causa_parada", "duracion_min"],
                color_discrete_map={"RUN": "#059669", "STOP": "#DC2626"},
                labels={"created_at": "Hora del evento", "estado": "Estado de línea"},
            )
            fig_tl.update_traces(mode="lines+markers")
            st.plotly_chart(estilizar_figura_clara(fig_tl, "Línea de tiempo de estados (RUN / STOP)"), use_container_width=True)
        else:
            st.info("Sin historial de estados disponible.")

        st.markdown(
            """
            <div class="chart-guide">
                <strong>¿Cómo leer la línea de tiempo?</strong> Rastrea cada transición entre marcha (<strong>RUN</strong>, verde) y detención (<strong>STOP</strong>, rojo) a lo largo del turno. 
                El tamaño de cada círculo refleja la duración del evento: círculos rojos grandes alertan sobre paradas prolongadas.<br>
                <span class="chart-insight">Utilidad: Permite distinguir entre micro-paradas frecuentes y fallas largas.</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # 6. TABLA DE REGISTROS Y DESCARGA CSV
    st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)
    with st.expander("📋 Ver tabla detallada de registros y descargar reporte CSV", expanded=False):
        st.dataframe(df_clas, use_container_width=True, hide_index=True)
        csv_bytes = df_clas.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="📥 Descargar registros en formato CSV",
            data=csv_bytes,
            file_name="reporte_clasificacion_oee.csv",
            mime="text/csv",
        )


def render_crud_produccion(supabase: Client, df_prod: pd.DataFrame, contadores_vivos: dict):
    """Módulo CRUD para programar metas por turno, sincronizar conteos y cerrar turnos."""
    st.markdown(
        """
        <div class="section-header" style="margin-top: 0.5rem;">
            <div class="section-kicker">Administración de Planta</div>
            <h2 class="section-title">Gestión de Turnos, Metas y Cierre (CRUD)</h2>
            <p class="section-desc">Programa la meta de producción, sincroniza los conteos en vivo del PLC o cierra el turno actual.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("➕ Programar nuevo turno / meta de producción", expanded=False):
        with st.form("form_nuevo_turno"):
            c1, c2, c3 = st.columns(3, gap="large")
            f_fecha = c1.date_input("Fecha")
            f_turno = c2.selectbox("Turno", ["Mañana", "Tarde", "Noche"])
            f_meta = c3.number_input("Cantidad programada (unid)", min_value=1, value=120)

            c4, c5 = st.columns(2, gap="large")
            f_tiempo = c4.number_input("Tiempo programado (min)", min_value=1.0, value=60.0)
            f_cap = c5.number_input("Capacidad nominal (piezas/min)", min_value=0.1, value=6.0)

            if st.form_submit_button("Guardar nueva programación"):
                supabase.table("produccion").insert({
                    "fecha": str(f_fecha),
                    "turno": f_turno,
                    "cantidad_programada": int(f_meta),
                    "cantidad_producida": 0,
                    "cantidad_defectuosa": 0,
                    "tiempo_programado_min": float(f_tiempo),
                    "tiempo_parada_min": 0.0,
                    "capacidad_nominal_ppm": float(f_cap),
                    "estado_turno": "Abierto",
                }).execute()
                st.success("Turno programado correctamente.")
                st.rerun()

    if df_prod.empty:
        st.info("No hay turnos registrados aún.")
        return

    st.dataframe(df_prod, use_container_width=True, hide_index=True)

    st.markdown("<div style='height: 1.5rem;'></div>", unsafe_allow_html=True)
    id_sel = st.selectbox("Selecciona el ID del turno a gestionar:", df_prod["id"].tolist())
    fila = df_prod[df_prod["id"] == id_sel].iloc[0]

    if st.button("⚡ Sincronizar conteo actual del PLC en este turno"):
        supabase.table("produccion").update({
            "cantidad_producida": int(contadores_vivos["total"]),
            "cantidad_defectuosa": int(contadores_vivos["r3"]),
        }).eq("id", int(id_sel)).execute()
        st.success(f"Sincronizado: {contadores_vivos['total']} producidas y {contadores_vivos['r3']} de rechazo.")
        st.rerun()

    st.markdown("<div style='height: 0.8rem;'></div>", unsafe_allow_html=True)
    with st.form("form_editar_turno"):
        e1, e2, e3, e4 = st.columns(4, gap="medium")
        e_prog = e1.number_input("Meta programada", min_value=1, value=int(fila["cantidad_programada"]))
        e_prod = e2.number_input("Cant. producida", min_value=0, value=int(fila["cantidad_producida"]))
        e_def = e3.number_input("Cant. defectuosa", min_value=0, value=int(fila["cantidad_defectuosa"]))
        e_parada = e4.number_input("Tiempo parada (min)", min_value=0.0, value=float(fila["tiempo_parada_min"]))

        e5, e6 = st.columns(2, gap="large")
        e_cap = e5.number_input("Capacidad nominal (ppm)", min_value=0.1, value=float(fila["capacidad_nominal_ppm"]))
        e_estado = e6.selectbox("Estado", ["Abierto", "Cerrado"], index=0 if fila["estado_turno"] == "Abierto" else 1)

        b1, b2 = st.columns(2, gap="large")
        if b1.form_submit_button("💾 Guardar cambios / Cerrar turno"):
            supabase.table("produccion").update({
                "cantidad_programada": int(e_prog),
                "cantidad_producida": int(e_prod),
                "cantidad_defectuosa": int(e_def),
                "tiempo_parada_min": float(e_parada),
                "capacidad_nominal_ppm": float(e_cap),
                "estado_turno": e_estado,
            }).eq("id", int(id_sel)).execute()
            st.success("Registro actualizado correctamente.")
            st.rerun()

        if b2.form_submit_button("🗑️ Eliminar turno"):
            supabase.table("produccion").delete().eq("id", int(id_sel)).execute()
            st.warning("Registro eliminado.")
            st.rerun()


def main():
    supabase = init_supabase()

    st.sidebar.markdown("### 🎛️ Filtros de Operación")
    st.sidebar.caption("Filtra los indicadores y gráficas por fecha, turno o zona.")
    auto_refresh = st.sidebar.toggle("Monitoreo en vivo (3 s)", value=True)
    st.sidebar.markdown("---")

    df_clas, df_est, df_prod = cargar_datos(supabase)

    fechas = sorted(df_prod["fecha"].dropna().astype(str).unique().tolist()) if not df_prod.empty else []
    fecha_sel = st.sidebar.multiselect("Fecha de operación", options=fechas, default=fechas)
    turno_sel = st.sidebar.multiselect("Turno", options=["Mañana", "Tarde", "Noche"], default=["Mañana", "Tarde", "Noche"])
    zona_sel = st.sidebar.multiselect(
        "Zona / Rampa",
        options=["Rampa 1 (Azules)", "Rampa 2 (Verdes)", "Rampa 3 (Rechazo)"],
        default=["Rampa 1 (Azules)", "Rampa 2 (Verdes)", "Rampa 3 (Rechazo)"],
    )

    if not df_clas.empty:
        if fecha_sel:
            df_clas = df_clas[df_clas["fecha"].astype(str).isin(fecha_sel)]
        if turno_sel:
            df_clas = df_clas[df_clas["turno"].isin(turno_sel)]
        if zona_sel:
            df_clas = df_clas[df_clas["zona"].isin(zona_sel)]

    if not df_est.empty:
        if fecha_sel:
            df_est = df_est[df_est["fecha"].astype(str).isin(fecha_sel)]
        if turno_sel:
            df_est = df_est[df_est["turno"].isin(turno_sel)]

    if not df_prod.empty:
        if fecha_sel:
            df_prod = df_prod[df_prod["fecha"].astype(str).isin(fecha_sel)]
        if turno_sel:
            df_prod = df_prod[df_prod["turno"].isin(turno_sel)]

    tab_vivo, tab_crud = st.tabs(["📊 Monitoreo & OEE", "⚙️ Gestión de Turnos (CRUD)"])

    with tab_vivo:
        if auto_refresh and hasattr(st, "fragment"):
            @st.fragment(run_every=3)
            def bloque_en_vivo():
                c_live, e_live, p_live = cargar_datos(supabase)
                if fecha_sel:
                    c_live = c_live[c_live["fecha"].astype(str).isin(fecha_sel)] if not c_live.empty else c_live
                    e_live = e_live[e_live["fecha"].astype(str).isin(fecha_sel)] if not e_live.empty else e_live
                    p_live = p_live[p_live["fecha"].astype(str).isin(fecha_sel)] if not p_live.empty else p_live
                if turno_sel:
                    c_live = c_live[c_live["turno"].isin(turno_sel)] if not c_live.empty else c_live
                    e_live = e_live[e_live["turno"].isin(turno_sel)] if not e_live.empty else e_live
                    p_live = p_live[p_live["turno"].isin(turno_sel)] if not p_live.empty else p_live
                if zona_sel and not c_live.empty:
                    c_live = c_live[c_live["zona"].isin(zona_sel)]
                render_vista_monitoreo(c_live, e_live, p_live)

            bloque_en_vivo()
        else:
            render_vista_monitoreo(df_clas, df_est, df_prod)

    with tab_crud:
        contadores_actuales = obtener_contadores_y_estado(df_clas, df_est)
        render_crud_produccion(supabase, df_prod, contadores_actuales)


if __name__ == "__main__":
    main()