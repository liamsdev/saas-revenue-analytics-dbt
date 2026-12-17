"""Interactive SaaS Revenue & Retention Analytics Dashboard (Streamlit + Plotly + DuckDB)."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "warehouse.duckdb"

st.set_page_config(
    page_title="SaaS Revenue Analytics · dbt + DuckDB",
    page_icon="📊",
    layout="wide",
)


@st.cache_data(ttl=60)
def load_marts() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        mrr = con.execute("SELECT * FROM main_marts.fct_mrr_monthly ORDER BY revenue_month").df()
        cohorts = con.execute(
            "SELECT * FROM main_marts.fct_cohort_retention ORDER BY cohort_month, months_since_signup"
        ).df()
        customers = con.execute(
            "SELECT * FROM main_marts.dim_customer_health ORDER BY current_mrr_usd DESC"
        ).df()
        audit = con.execute(
            "SELECT * FROM raw._ingestion_audit ORDER BY loaded_at DESC LIMIT 12"
        ).df()
    finally:
        con.close()
    return mrr, cohorts, customers, audit


def main() -> None:
    st.title("SaaS Revenue Analytics & ELT Warehouse")
    st.caption("Powered by Python · Parquet · DuckDB · dbt-core (Medallion Architecture)")

    if not DB_PATH.exists():
        st.error(
            "Warehouse not found at `data/warehouse.duckdb`. "
            "Run `python run_pipeline.py` first to build the Bronze, Silver, and Gold layers."
        )
        st.stop()

    mrr_df, cohort_df, cust_df, audit_df = load_marts()
    latest = mrr_df.iloc[-1]
    prev = mrr_df.iloc[-2] if len(mrr_df) > 1 else latest

    # --- Top Executive KPI Row ---
    c1, c2, c3, c4, c5 = st.columns(5)
    mrr_delta = latest["ending_mrr_usd"] - prev["ending_mrr_usd"]
    c1.metric("Ending MRR", f"${latest['ending_mrr_usd']:,.0f}", f"${mrr_delta:+,.0f} MoM")
    c2.metric("Annualized ARR", f"${latest['arr_usd']:,.0f}")
    nrr_val = latest["net_revenue_retention_pct"]
    c3.metric("Net Revenue Retention", f"{nrr_val:.1f}%" if pd.notna(nrr_val) else "—")
    c4.metric(
        "Active Customers",
        f"{int(latest['active_customers']):,}",
        f"{int(latest['active_customers'] - prev['active_customers']):+d} MoM",
    )
    c5.metric("ARPU", f"${latest['arpu_usd']:,.0f}", f"Churn {latest['logo_churn_rate_pct']:.1f}%")

    tab1, tab2, tab3, tab4 = st.tabs(
        ["MRR & Waterfall", "Cohort Retention", "Customer 360 & Health", "Pipeline Audit"]
    )

    # --- Tab 1: MRR Trend & Waterfall ---
    with tab1:
        col_left, col_right = st.columns(2)
        with col_left:
            fig_mrr = px.area(
                mrr_df,
                x="revenue_month",
                y="ending_mrr_usd",
                title="Monthly Recurring Revenue (MRR) Growth",
                labels={"revenue_month": "Month", "ending_mrr_usd": "MRR (USD)"},
                markers=True,
            )
            fig_mrr.update_layout(hovermode="x unified")
            st.plotly_chart(fig_mrr, use_container_width=True)

        with col_right:
            fig_wf = go.Figure()
            fig_wf.add_bar(name="New MRR", x=mrr_df["revenue_month"], y=mrr_df["new_mrr_usd"], marker_color="#3b82f6")
            fig_wf.add_bar(name="Expansion", x=mrr_df["revenue_month"], y=mrr_df["expansion_mrr_usd"], marker_color="#10b981")
            fig_wf.add_bar(name="Reactivation", x=mrr_df["revenue_month"], y=mrr_df["reactivation_mrr_usd"], marker_color="#06b6d4")
            fig_wf.add_bar(name="Contraction", x=mrr_df["revenue_month"], y=-mrr_df["contraction_mrr_usd"], marker_color="#f59e0b")
            fig_wf.add_bar(name="Churned", x=mrr_df["revenue_month"], y=-mrr_df["churned_mrr_usd"], marker_color="#ef4444")
            fig_wf.add_trace(
                go.Scatter(
                    name="Net New MRR",
                    x=mrr_df["revenue_month"],
                    y=mrr_df["net_new_mrr_usd"],
                    mode="lines+markers",
                    line=dict(color="#ffffff", width=2),
                )
            )
            fig_wf.update_layout(
                barmode="relative",
                title="Monthly MRR Movement Breakdown",
                xaxis_title="Month",
                yaxis_title="MRR Change (USD)",
                hovermode="x unified",
            )
            st.plotly_chart(fig_wf, use_container_width=True)

    # --- Tab 2: Cohort Retention Heatmap ---
    with tab2:
        metric_choice = st.radio(
            "Retention Metric",
            ["logo_retention_pct", "revenue_retention_pct"],
            format_func=lambda x: "Logo Retention (%)" if x == "logo_retention_pct" else "Net Revenue Retention (%)",
            horizontal=True,
        )
        cohort_plot = cohort_df.copy()
        cohort_plot["cohort_label"] = pd.to_datetime(cohort_plot["cohort_month"]).dt.strftime("%Y-%m")
        pivot = cohort_plot.pivot(
            index="cohort_label",
            columns="months_since_signup",
            values=metric_choice,
        )
        fig_heat = px.imshow(
            pivot,
            text_auto=".0f",
            color_continuous_scale="Blues",
            aspect="auto",
            labels={"x": "Months Since Signup", "y": "Signup Cohort", "color": "%"},
            title="Monthly Cohort Retention Matrix",
        )
        st.plotly_chart(fig_heat, use_container_width=True)

    # --- Tab 3: Customer 360 & Health ---
    with tab3:
        f1, f2, f3 = st.columns(3)
        segments = f1.multiselect("Segment", sorted(cust_df["segment"].unique()), default=sorted(cust_df["segment"].unique()))
        regions = f2.multiselect("Region", sorted(cust_df["region"].unique()), default=sorted(cust_df["region"].unique()))
        healths = f3.multiselect("Health Status", sorted(cust_df["health_status"].unique()), default=sorted(cust_df["health_status"].unique()))

        filtered = cust_df[
            cust_df["segment"].isin(segments)
            & cust_df["region"].isin(regions)
            & cust_df["health_status"].isin(healths)
        ]

        ch1, ch2 = st.columns(2)
        with ch1:
            by_plan = filtered.groupby("current_plan", as_index=False)["current_mrr_usd"].sum()
            fig_plan = px.bar(
                by_plan,
                x="current_plan",
                y="current_mrr_usd",
                title="Current MRR by Plan Tier",
                labels={"current_plan": "Plan", "current_mrr_usd": "MRR (USD)"},
            )
            st.plotly_chart(fig_plan, use_container_width=True)
        with ch2:
            by_health = filtered.groupby("health_status", as_index=False)["account_id"].count()
            fig_health = px.pie(
                by_health,
                names="health_status",
                values="account_id",
                title="Customer Health Distribution",
                hole=0.45,
            )
            st.plotly_chart(fig_health, use_container_width=True)

        st.dataframe(
            filtered[
                [
                    "account_id",
                    "company_name",
                    "segment",
                    "region",
                    "current_plan",
                    "current_mrr_usd",
                    "lifetime_paid_usd",
                    "events_last_60d",
                    "health_status",
                ]
            ],
            use_container_width=True,
            hide_index=True,
        )

    # --- Tab 4: Ingestion Audit ---
    with tab4:
        st.subheader("Bronze Layer Ingestion Audit Log")
        st.dataframe(audit_df, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
