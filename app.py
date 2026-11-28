import os
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()

st.set_page_config(page_title="Dashboard Industrial OEE - Sorting Station", layout="wide")


@st.cache_resource
def init_supabase() -> Client:
    """Inicializa el cliente de Supabase leyendo .env (local) o st.secrets (nube)."""
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url or not key:
        url = st.secrets["SUPABASE_URL"]
        key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)


def cargar_datos(supabase: Client):
    """Consulta las tres tablas principales desde Supabase y las convierte a DataFrames."""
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
            "capacidad_nominal_ppm", "estado_turno"
        ]
    )
    return df_clas, df_est, df_prod


def calcular_kpis(df_clas: pd.DataFrame, df_est: pd.DataFrame, df_prod: pd.DataFrame) -> dict:
    """Calcula Eficiencia, Tasa de Defectos, Disponibilidad, Rendimiento, Calidad y OEE evitando división por cero."""
    # Tomar totales desde la tabla produccion filtrada y complementar con telemetría en vivo si existe
    cant_prog = float(df_prod["cantidad_programada"].sum()) if not df_prod.empty else 0.0
    cant_prod_base = float(df_prod["cantidad_producida"].sum()) if not df_prod.empty else 0.0
    cant_def_base = float(df_prod["cantidad_defectuosa"].sum()) if not df_prod.empty else 0.0

    cant_prod_vivo = float(df_clas["cantidad"].sum()) if not df_clas.empty else 0.0
    cant_def_vivo = float(df_clas[df_clas["es_defectuosa"] == True]["cantidad"].sum()) if not df_clas.empty else 0.0

    cant_prod = max(cant_prod_base, cant_prod_vivo)
    cant_def = max(cant_def_base, cant_def_vivo)

    tiempo_prog = float(df_prod["tiempo_programado_min"].sum()) if not df_prod.empty else 0.0
    tiempo_parada_prod = float(df_prod["tiempo_parada_min"].sum()) if not df_prod.empty else 0.0
    tiempo_parada_est = float(df_est[df_est["estado"] == "STOP"]["duracion_min"].sum()) if not df_est.empty else 0.0
    tiempo_parada = max(tiempo_parada_prod, tiempo_parada_est)

    cap_nominal = float(df_prod["capacidad_nominal_ppm"].mean()) if not df_prod.empty else 0.0
    tiempo_operativo = max(tiempo_prog - tiempo_parada, 0.0)

    # Fórmulas exactas de la Fase 5 protegidas contra división por cero
    eficiencia = (cant_prod / cant_prog * 100.0) if cant_prog > 0 else 0.0
    tasa_defectos = (cant_def / cant_prod * 100.0) if cant_prod > 0 else 0.0
    disponibilidad = ((tiempo_prog - tiempo_parada) / tiempo_prog * 100.0) if tiempo_prog > 0 else 0.0
    rendimiento = (cant_prod / (cap_nominal * tiempo_operativo) * 100.0) if (cap_nominal * tiempo_operativo) > 0 else 0.0
    calidad = ((cant_prod - cant_def) / cant_prod * 100.0) if cant_prod > 0 else 0.0

    # OEE = Disponibilidad x Rendimiento x Calidad (en escala porcentual)
    oee = (disponibilidad / 100.0) * (rendimiento / 100.0) * (calidad / 100.0) * 100.0

    return {
        "eficiencia": round(eficiencia, 2),
        "tasa_defectos": round(tasa_defectos, 2),
        "disponibilidad": round(disponibilidad, 2),
        "rendimiento": round(rendimiento, 2),
        "calidad": round(calidad, 2),
        "oee": round(oee, 2),
        "producidas": int(cant_prod),
        "defectuosas": int(cant_def),
    }


def render_graficos_produccion(df_clas: pd.DataFrame):
    """Renderiza gráfico de barras por zona y gráfico de líneas de producción por hora."""
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Piezas Clasificadas por Zona")
        if not df_clas.empty:
            resumen_zona = df_clas.groupby("zona", as_index=False)["cantidad"].sum()
            fig_bar = px.bar(
                resumen_zona, x="zona", y="cantidad", color="zona",
                labels={"zona": "Zona / Rampa", "cantidad": "Total Piezas"},
                text_auto=True
            )
            st.plotly_chart(fig_bar, use_container_width=True)
        else:
            st.info("Sin registros de clasificación para los filtros seleccionados.")

    with col2:
        st.subheader("Producción por Hora")
        if not df_clas.empty and "created_at" in df_clas.columns:
            df_hora = df_clas.copy()
            df_hora["hora"] = pd.to_datetime(df_hora["created_at"]).dt.floor("h")
            serie_hora = df_hora.groupby(["hora", "zona"], as_index=False)["cantidad"].sum()
            fig_line = px.line(
                serie_hora, x="hora", y="cantidad", color="zona", markers=True,
                labels={"hora": "Hora", "cantidad": "Unidades", "zona": "Zona"}
            )
            st.plotly_chart(fig_line, use_container_width=True)
        else:
            st.info("Aún no hay suficientes marcas horarias para graficar.")


def render_graficos_paradas(df_est: pd.DataFrame):
    """Renderiza el Diagrama de Pareto de causas de parada y la línea de tiempo de estados."""
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Diagrama de Pareto - Causas de Parada")
        df_paradas = df_est[df_est["estado"] == "STOP"] if not df_est.empty else pd.DataFrame()
        if not df_paradas.empty:
            pareto = (
                df_paradas.groupby("causa_parada", as_index=False)["duracion_min"]
                .sum()
                .sort_values("duracion_min", ascending=False)
            )
            total_min = pareto["duracion_min"].sum()
            pareto["porcentaje_acum"] = (pareto["duracion_min"].cumsum() / total_min * 100.0) if total_min > 0 else 0.0

            fig_pareto = make_subplots(specs=[[{"secondary_y": True}]])
            fig_pareto.add_trace(
                go.Bar(x=pareto["causa_parada"], y=pareto["duracion_min"], name="Minutos de parada"),
                secondary_y=False
            )
            fig_pareto.add_trace(
                go.Scatter(
                    x=pareto["causa_parada"], y=pareto["porcentaje_acum"],
                    name="% Acumulado", mode="lines+markers", line=dict(color="red", width=3)
                ),
                secondary_y=True
            )
            fig_pareto.update_yaxes(title_text="Minutos", secondary_y=False)
            fig_pareto.update_yaxes(title_text="% Acumulado", range=[0, 105], secondary_y=True)
            st.plotly_chart(fig_pareto, use_container_width=True)
        else:
            st.info("No se registran paradas en el rango seleccionado.")

    with col2:
        st.subheader("Línea de Tiempo de Estados de la Línea")
        if not df_est.empty and "created_at" in df_est.columns:
            df_tl = df_est.sort_values("created_at")
            fig_tl = px.scatter(
                df_tl, x="created_at", y="estado", color="estado",
                size="duracion_min", hover_data=["causa_parada", "duracion_min"],
                color_discrete_map={"RUN": "#2ecc71", "STOP": "#e74c3c"},
                labels={"created_at": "Marca de Tiempo", "estado": "Estado"}
            )
            fig_tl.update_traces(mode="lines+markers")
            st.plotly_chart(fig_tl, use_container_width=True)
        else:
            st.info("Sin historial de estados para mostrar.")


def render_crud_produccion(supabase: Client, df_prod: pd.DataFrame):
    """Módulo CRUD completo para metas por turno, corrección de registros y cierre de turno."""
    st.subheader("Gestión de Turnos y Metas de Producción (CRUD)")

    # CREATE: Registrar nueva programación de turno
    with st.expander("➕ Programar nuevo turno / meta de producción", expanded=False):
        with st.form("form_crear_turno"):
            c1, c2, c3 = st.columns(3)
            fecha_nueva = c1.date_input("Fecha")
            turno_nuevo = c2.selectbox("Turno", ["Mañana", "Tarde", "Noche"])
            prog_nueva = c3.number_input("Cantidad programada (unid)", min_value=1, value=120)

            c4, c5, c6 = st.columns(3)
            tiempo_prog_nuevo = c4.number_input("Tiempo programado (min)", min_value=1.0, value=60.0)
            cap_nom_nueva = c5.number_input("Capacidad nominal (piezas/min)", min_value=0.1, value=6.0)
            prod_inicial = c6.number_input("Cantidad producida inicial", min_value=0, value=0)

            if st.form_submit_button("Guardar programación"):
                supabase.table("produccion").insert({
                    "fecha": str(fecha_nueva),
                    "turno": turno_nuevo,
                    "cantidad_programada": int(prog_nueva),
                    "cantidad_producida": int(prod_inicial),
                    "cantidad_defectuosa": 0,
                    "tiempo_programado_min": float(tiempo_prog_nuevo),
                    "tiempo_parada_min": 0.0,
                    "capacidad_nominal_ppm": float(cap_nom_nueva),
                    "estado_turno": "Abierto"
                }).execute()
                st.success("Turno programado correctamente.")
                st.rerun()

    # READ, UPDATE & DELETE
    if df_prod.empty:
        st.warning("No existen registros en la tabla produccion.")
        return

    st.dataframe(df_prod, use_container_width=True)

    st.markdown("---")
    st.markdown("**Editar registro, corregir conteos o cerrar turno**")
    ids_disponibles = df_prod["id"].tolist()
    id_sel = st.selectbox("Selecciona el ID del registro a modificar:", ids_disponibles)
    fila = df_prod[df_prod["id"] == id_sel].iloc[0]

    with st.form("form_editar_turno"):
        e1, e2, e3, e4 = st.columns(4)
        edit_prog = e1.number_input("Cant. Programada", min_value=1, value=int(fila["cantidad_programada"]))
        edit_prod = e2.number_input("Cant. Producida", min_value=0, value=int(fila["cantidad_producida"]))
        edit_def = e3.number_input("Cant. Defectuosa", min_value=0, value=int(fila["cantidad_defectuosa"]))
        edit_parada = e4.number_input("Tiempo Parada (min)", min_value=0.0, value=float(fila["tiempo_parada_min"]))

        e5, e6 = st.columns(2)
        edit_cap = e5.number_input("Capacidad Nominal (ppm)", min_value=0.1, value=float(fila["capacidad_nominal_ppm"]))
        edit_estado = e6.selectbox(
            "Estado del Turno", ["Abierto", "Cerrado"],
            index=0 if fila["estado_turno"] == "Abierto" else 1
        )

        col_btn1, col_btn2 = st.columns(2)
        actualizar = col_btn1.form_submit_button("💾 Actualizar / Cerrar Turno")
        eliminar = col_btn2.form_submit_button("🗑️ Eliminar Registro")

        if actualizar:
            supabase.table("produccion").update({
                "cantidad_programada": int(edit_prog),
                "cantidad_producida": int(edit_prod),
                "cantidad_defectuosa": int(edit_def),
                "tiempo_parada_min": float(edit_parada),
                "capacidad_nominal_ppm": float(edit_cap),
                "estado_turno": edit_estado
            }).eq("id", int(id_sel)).execute()
            st.success(f"Registro ID {id_sel} actualizado.")
            st.rerun()

        if eliminar:
            supabase.table("produccion").delete().eq("id", int(id_sel)).execute()
            st.warning(f"Registro ID {id_sel} eliminado.")
            st.rerun()


def main():
    supabase = init_supabase()
    st.title("🏭 Panel de Control de Producción y OEE - Estación de Clasificación")

    df_clas, df_est, df_prod = cargar_datos(supabase)

    # BARRA LATERAL: Filtros por fecha, turno y zona
    st.sidebar.header("Filtros de Operación")
    if st.sidebar.button("🔄 Actualizar datos en vivo"):
        st.rerun()

    fechas_unicas = sorted(df_prod["fecha"].dropna().unique().tolist()) if not df_prod.empty else []
    fecha_sel = st.sidebar.multiselect("Fecha", options=fechas_unicas, default=fechas_unicas)

    turnos_opciones = ["Mañana", "Tarde", "Noche"]
    turno_sel = st.sidebar.multiselect("Turno", options=turnos_opciones, default=turnos_opciones)

    zonas_opciones = ["Rampa 1 (Azules)", "Rampa 2 (Verdes)", "Rampa 3 (Rechazo)"]
    zona_sel = st.sidebar.multiselect("Zona de Clasificación", options=zonas_opciones, default=zonas_opciones)

    # Aplicar filtros a los DataFrames
    if not df_clas.empty:
        if fecha_sel:
            df_clas = df_clas[df_clas["fecha"].astype(str).isin([str(f) for f in fecha_sel])]
        if turno_sel:
            df_clas = df_clas[df_clas["turno"].isin(turno_sel)]
        if zona_sel:
            df_clas = df_clas[df_clas["zona"].isin(zona_sel)]

    if not df_est.empty:
        if fecha_sel:
            df_est = df_est[df_est["fecha"].astype(str).isin([str(f) for f in fecha_sel])]
        if turno_sel:
            df_est = df_est[df_est["turno"].isin(turno_sel)]

    if not df_prod.empty:
        if fecha_sel:
            df_prod = df_prod[df_prod["fecha"].astype(str).isin([str(f) for f in fecha_sel])]
        if turno_sel:
            df_prod = df_prod[df_prod["turno"].isin(turno_sel)]

    # PESTAÑAS PRINCIPALES
    tab_dashboard, tab_crud = st.tabs(["📊 Dashboard de Producción y OEE", "⚙️ Módulo CRUD - Producción"])

    with tab_dashboard:
        kpis = calcular_kpis(df_clas, df_est, df_prod)

        # Fila 1 de métricas principales solicitadas en st.metric
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Eficiencia de Producción", f"{kpis['eficiencia']} %")
        m2.metric("Tasa de Defectos", f"{kpis['tasa_defectos']} %", delta=f"{kpis['defectuosas']} defectuosas", delta_color="inverse")
        m3.metric("Disponibilidad", f"{kpis['disponibilidad']} %")
        m4.metric("OEE Global", f"{kpis['oee']} %")

        # Fila 2 con desglose de Rendimiento, Calidad y Total Producido
        m5, m6, m7 = st.columns(3)
        m5.metric("Rendimiento", f"{kpis['rendimiento']} %")
        m6.metric("Calidad", f"{kpis['calidad']} %")
        m7.metric("Total Producido", f"{kpis['producidas']} unid")

        st.markdown("---")
        render_graficos_produccion(df_clas)
        render_graficos_paradas(df_est)

        st.markdown("---")
        st.subheader("Registro Histórico de Clasificación y Descarga")
        st.dataframe(df_clas, use_container_width=True)
        csv_data = df_clas.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="📥 Descargar registros en CSV",
            data=csv_data,
            file_name="reporte_clasificacion.csv",
            mime="text/csv"
        )

    with tab_crud:
        render_crud_produccion(supabase, df_prod)


if __name__ == "__main__":
    main()
    