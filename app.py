from datetime import date, datetime, timedelta
from pathlib import Path
import random
import re

import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import Column, Date, DateTime, Integer, MetaData, String, Table, Text, insert, select

from production_utils import (
    apply_named_migration,
    configure_logging,
    create_app_engine,
    ensure_authorized_session,
    ensure_core_tables,
    load_audit_events,
    load_settings,
    record_audit_event,
    render_shell,
    seed_admin_user,
    validate_runtime_settings,
)

BASE_DIR = Path(__file__).resolve().parent
APP_SLUG = "digital-inspection-quality-control"
APP_NAME = "Digital Inspection & Quality Control System"
ACCENT = "#2f88d6"
SETTINGS = load_settings(APP_SLUG, APP_NAME, BASE_DIR, "inspection.db")
ENGINE = create_app_engine(SETTINGS.database_url)

METADATA = MetaData()

inspections = Table(
    "inspection_records",
    METADATA,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("component_id", String(64), nullable=False),
    Column("production_line", String(64), nullable=False),
    Column("inspector", String(128), nullable=False),
    Column("inspection_date", Date, nullable=False),
    Column("result", String(16), nullable=False),
    Column("defect_type", String(128), nullable=False),
    Column("comments", Text, nullable=True),
    Column("shift", String(32), nullable=False),
    Column("created_by", String(128), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)


def validate_component_id(value: str) -> bool:
    return bool(re.fullmatch(r"COMP-[A-Z0-9-]{3,24}", value))


def run_migrations() -> bool:
    return apply_named_migration(
        ENGINE,
        "001_initial",
        "Create inspection records schema",
        lambda engine: METADATA.create_all(engine),
    )


def setup_database() -> None:
    run_migrations()
    with ENGINE.begin() as conn:
        existing = conn.execute(select(inspections.c.id)).first()
        if existing is not None or not SETTINGS.seed_demo_data:
            return
        inspectors = ["M. Bauer", "S. Keller", "L. Weber", "A. Schmidt"]
        lines = ["Line A", "Line B", "Rotor Cell", "Assembly 4"]
        shifts = ["Early", "Late", "Night"]
        defects = ["No defect", "Surface damage", "Dimension drift", "Torque issue", "Traceability missing"]
        random.seed(7)
        rows = []
        today = date.today()
        for index in range(64):
            result = "Fail" if random.random() < 0.22 else "Pass"
            defect = "No defect" if result == "Pass" else random.choice(defects[1:])
            rows.append(
                {
                    "component_id": f"COMP-{1200 + index % 18}",
                    "production_line": random.choice(lines),
                    "inspector": random.choice(inspectors),
                    "inspection_date": today - timedelta(days=index % 28),
                    "result": result,
                    "defect_type": defect,
                    "comments": "Operator comment available" if result == "Fail" else "Released to next operation",
                    "shift": random.choice(shifts),
                    "created_by": "seed",
                    "created_at": datetime.now().astimezone() - timedelta(days=index % 28),
                }
            )
        conn.execute(insert(inspections), rows)


def load_data() -> pd.DataFrame:
    query = select(inspections).order_by(inspections.c.inspection_date.desc(), inspections.c.id.desc())
    with ENGINE.begin() as conn:
        data = pd.read_sql(query, conn)
    if not data.empty:
        data["inspection_date"] = pd.to_datetime(data["inspection_date"])
        data["created_at"] = pd.to_datetime(data["created_at"])
    return data


def add_inspection(record: dict) -> None:
    with ENGINE.begin() as conn:
        conn.execute(insert(inspections).values(**record))


def main() -> None:
    configure_logging(SETTINGS)
    validate_runtime_settings(SETTINGS)
    render_shell(
        SETTINGS,
        ACCENT,
        APP_NAME,
        "Production-grade inspection capture with stricter validation, role-gated writes, traceability history, and audit logging.",
        eyebrow="Industrial Quality Workflow",
    )
    ensure_core_tables(ENGINE)
    seed_admin_user(ENGINE, SETTINGS)
    current_user = ensure_authorized_session(ENGINE, SETTINGS, {"viewer", "operator", "engineer", "manager", "admin"})
    setup_database()

    data = load_data()
    can_edit = current_user.role in {"operator", "engineer", "manager", "admin"}

    with st.sidebar:
        st.subheader("Inspection Input")
        with st.form("inspection_form", clear_on_submit=True):
            component_id = st.text_input("Component ID", placeholder="COMP-1251").strip().upper()
            production_line = st.selectbox("Production Line", ["Line A", "Line B", "Rotor Cell", "Assembly 4"])
            inspector = st.selectbox("Inspector", ["M. Bauer", "S. Keller", "L. Weber", "A. Schmidt"])
            inspection_date = st.date_input("Inspection Date", value=date.today())
            shift = st.selectbox("Shift", ["Early", "Late", "Night"])
            result = st.radio("Result", ["Pass", "Fail"], horizontal=True)
            defect_type = st.selectbox(
                "Defect Type",
                ["No defect", "Surface damage", "Dimension drift", "Torque issue", "Traceability missing"],
            )
            comments = st.text_area("Comments", placeholder="Containment action or traceability note", max_chars=600)
            submitted = st.form_submit_button("Save inspection", disabled=not can_edit)
            if submitted:
                if not validate_component_id(component_id):
                    st.error("Component ID must match the format COMP-XXXX.")
                elif result == "Fail" and defect_type == "No defect":
                    st.error("Failed inspections must include a defect category.")
                else:
                    final_defect = "No defect" if result == "Pass" else defect_type
                    record = {
                        "component_id": component_id,
                        "production_line": production_line,
                        "inspector": inspector,
                        "inspection_date": inspection_date,
                        "result": result,
                        "defect_type": final_defect,
                        "comments": comments.strip(),
                        "shift": shift,
                        "created_by": current_user.username,
                        "created_at": datetime.now().astimezone(),
                    }
                    add_inspection(record)
                    record_audit_event(
                        ENGINE,
                        SETTINGS,
                        current_user.username,
                        "inspection.created",
                        "inspection_record",
                        component_id,
                        {"result": result, "production_line": production_line, "shift": shift},
                    )
                    st.success("Inspection stored successfully.")
                    st.rerun()

        st.divider()
        st.subheader("Analysis Filters")
        component_filter = st.selectbox("Component trace", ["All"] + sorted(data["component_id"].unique().tolist()))
        line_filter = st.multiselect("Production lines", sorted(data["production_line"].unique().tolist()))

    filtered = data.copy()
    if component_filter != "All":
        filtered = filtered[filtered["component_id"] == component_filter]
    if line_filter:
        filtered = filtered[filtered["production_line"].isin(line_filter)]

    fail_rate = (filtered["result"].eq("Fail").mean() * 100) if not filtered.empty else 0
    top_defect = (
        filtered.loc[filtered["result"] == "Fail", "defect_type"].mode().iloc[0]
        if (filtered["result"] == "Fail").any()
        else "No recurring defects"
    )

    metric_1, metric_2, metric_3, metric_4 = st.columns(4)
    metric_1.metric("Inspections", f"{len(filtered):,}")
    metric_2.metric("Fail rate", f"{fail_rate:.1f}%")
    metric_3.metric("Component scope", component_filter if component_filter != "All" else "Fleet")
    metric_4.metric("Top recurring defect", top_defect)

    weekly = (
        filtered.assign(week=filtered["inspection_date"].dt.to_period("W").dt.start_time)
        .groupby("week")["result"]
        .apply(lambda series: (series == "Fail").mean() * 100)
        .reset_index(name="fail_rate")
    )
    defects = (
        filtered[filtered["result"] == "Fail"]
        .groupby("defect_type", as_index=False)
        .size()
        .sort_values("size", ascending=False)
    )

    tab_dashboard, tab_history, tab_audit = st.tabs(["Dashboard", "Component History", "Audit Trail"])

    with tab_dashboard:
        col_a, col_b = st.columns([1.3, 1])
        with col_a:
            if not weekly.empty:
                weekly_chart = px.line(
                    weekly,
                    x="week",
                    y="fail_rate",
                    markers=True,
                    title="Weekly fail rate trend",
                    color_discrete_sequence=[ACCENT],
                )
                weekly_chart.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(weekly_chart, use_container_width=True)
        with col_b:
            if not defects.empty:
                defect_chart = px.bar(
                    defects,
                    x="size",
                    y="defect_type",
                    orientation="h",
                    title="Top defect categories",
                    color_discrete_sequence=[ACCENT],
                )
                defect_chart.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(defect_chart, use_container_width=True)

        st.dataframe(
            filtered[
                ["inspection_date", "component_id", "production_line", "result", "defect_type", "inspector", "shift", "comments", "created_by"]
            ],
            use_container_width=True,
            hide_index=True,
        )

    with tab_history:
        selected_component = st.selectbox("Select component", sorted(data["component_id"].unique().tolist()))
        component_history = data[data["component_id"] == selected_component].sort_values("inspection_date", ascending=False)
        st.dataframe(component_history, use_container_width=True, hide_index=True)
        st.caption("Records are role-gated and stored via an environment-driven database connection.")

    with tab_audit:
        audit_df = load_audit_events(ENGINE, SETTINGS, 40)
        st.dataframe(audit_df, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
