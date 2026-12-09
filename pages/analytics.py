"""Price Analytics page using Pandas, NumPy, and Plotly on live API data."""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from services.flight_parser import format_duration, format_price, offers_to_dataframe


def compute_price_analytics(df: pd.DataFrame) -> Dict[str, Any]:
    """Calculate summary price and duration metrics using Pandas and NumPy."""
    if df.empty:
        return {}

    prices = df["total_price"].to_numpy(dtype=float)
    durations = df["total_duration_minutes"].to_numpy(dtype=float)

    return {
        "total_offers": int(len(df)),
        "min_price": float(np.min(prices)),
        "max_price": float(np.max(prices)),
        "avg_price": float(np.mean(prices)),
        "median_price": float(np.median(prices)),
        "min_duration_minutes": int(np.min(durations)),
        "avg_duration_minutes": int(round(float(np.mean(durations)))),
        "currency": str(df["currency"].iloc[0]),
    }


def render_analytics_page(offers: List[Dict[str, Any]]) -> None:
    """Render interactive Plotly analytics charts from retrieved API flight offers."""
    st.markdown("### Price & Route Analytics")

    if not offers:
        st.info(
            "No live flight data loaded yet. Run a search on **Home / Flight Search** to "
            "analyze real ticket prices, durations, airlines, and stop distributions."
        )
        return

    df = offers_to_dataframe(offers)
    metrics = compute_price_analytics(df)
    currency = metrics["currency"]

    ctx = st.session_state.get("last_search_context") or {}
    if ctx:
        st.caption(
            f"Analyzing **{metrics['total_offers']}** live API offers for "
            f"**{ctx.get('origin', '')} → {ctx.get('destination', '')}** "
            f"({ctx.get('environment', 'Duffel API')})"
        )

    # Top KPI Metrics Row
    k1, k2, k3, k4, k5 = st.columns(5)
    kpis = [
        (k1, "Cheapest Flight", format_price(metrics["min_price"], currency), "Lowest available fare"),
        (k2, "Most Expensive", format_price(metrics["max_price"], currency), "Highest available fare"),
        (k3, "Average Price", format_price(metrics["avg_price"], currency), f"Median: {format_price(metrics['median_price'], currency)}"),
        (k4, "Min Duration", format_duration(metrics["min_duration_minutes"]), "Shortest journey time"),
        (k5, "Avg Duration", format_duration(metrics["avg_duration_minutes"]), "Across all offers"),
    ]
    for col, label, value, sub in kpis:
        col.markdown(
            f"""
            <div class="ff-kpi-card">
                <div class="ff-kpi-label">{label}</div>
                <div class="ff-kpi-value">{value}</div>
                <div class="ff-kpi-sub">{sub}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:1rem;'></div>", unsafe_allow_html=True)

    # Chart 1 & 2: Airline-wise Price Comparison & Price Distribution
    col_left, col_right = st.columns(2)

    with col_left:
        airline_stats = (
            df.groupby("airline_name", as_index=False)
            .agg(
                min_price=("total_price", "min"),
                avg_price=("total_price", "mean"),
                max_price=("total_price", "max"),
                flights=("offer_id", "count"),
            )
            .sort_values("min_price", ascending=True)
        )

        fig_airline = go.Figure()
        fig_airline.add_trace(
            go.Bar(
                name="Min Price",
                x=airline_stats["airline_name"],
                y=airline_stats["min_price"],
                marker_color="#1A73E8",
            )
        )
        fig_airline.add_trace(
            go.Bar(
                name="Average Price",
                x=airline_stats["airline_name"],
                y=airline_stats["avg_price"],
                marker_color="#60A5FA",
            )
        )
        fig_airline.update_layout(
            title=f"Airline-wise Price Comparison ({currency})",
            barmode="group",
            xaxis_title="Airline",
            yaxis_title=f"Price ({currency})",
            plot_bgcolor="#FFFFFF",
            paper_bgcolor="#FFFFFF",
            margin=dict(l=20, r=20, t=48, b=20),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        st.plotly_chart(fig_airline, use_container_width=True)

    with col_right:
        fig_dist = px.histogram(
            df,
            x="total_price",
            nbins=min(18, max(5, len(df) // 2)),
            color="flight_type",
            marginal="box",
            title=f"Ticket Price Distribution ({currency})",
            labels={"total_price": f"Ticket Price ({currency})", "flight_type": "Route Type"},
            color_discrete_map={"Direct": "#0F9D58", "Connecting": "#1A73E8"},
        )
        fig_dist.update_layout(
            plot_bgcolor="#FFFFFF",
            paper_bgcolor="#FFFFFF",
            margin=dict(l=20, r=20, t=48, b=20),
        )
        st.plotly_chart(fig_dist, use_container_width=True)

    # Chart 3 & 4: Direct vs Connecting Comparison & Price vs Duration Scatter
    col_b1, col_b2 = st.columns(2)

    with col_b1:
        type_stats = (
            df.groupby("flight_type", as_index=False)
            .agg(
                avg_price=("total_price", "mean"),
                min_price=("total_price", "min"),
                avg_duration=("total_duration_minutes", "mean"),
                offer_count=("offer_id", "count"),
            )
        )
        fig_direct = px.bar(
            type_stats,
            x="flight_type",
            y=["min_price", "avg_price"],
            barmode="group",
            title=f"Direct vs Connecting Flight Prices ({currency})",
            labels={"value": f"Price ({currency})", "flight_type": "Flight Type", "variable": "Metric"},
            color_discrete_sequence=["#0F9D58", "#1A73E8"],
            hover_data=["offer_count"],
        )
        fig_direct.update_layout(
            plot_bgcolor="#FFFFFF",
            paper_bgcolor="#FFFFFF",
            margin=dict(l=20, r=20, t=48, b=20),
        )
        st.plotly_chart(fig_direct, use_container_width=True)

    with col_b2:
        fig_scatter = px.scatter(
            df,
            x="total_duration_minutes",
            y="total_price",
            color="airline_name",
            symbol="stops_label",
            hover_data=["flight_number", "departure_time_display", "total_duration_display", "stops_label"],
            title="Price vs Total Journey Duration",
            labels={
                "total_duration_minutes": "Total Duration (minutes)",
                "total_price": f"Total Price ({currency})",
                "airline_name": "Airline",
                "stops_label": "Stops",
            },
        )
        fig_scatter.update_traces(marker=dict(size=10, opacity=0.85))
        fig_scatter.update_layout(
            plot_bgcolor="#FFFFFF",
            paper_bgcolor="#FFFFFF",
            margin=dict(l=20, r=20, t=48, b=20),
        )
        st.plotly_chart(fig_scatter, use_container_width=True)

    # Summary Table by Airline
    st.markdown("#### Airline Summary Table")
    summary_display = airline_stats.copy()
    summary_display["min_price"] = summary_display["min_price"].map(lambda v: format_price(v, currency))
    summary_display["avg_price"] = summary_display["avg_price"].map(lambda v: format_price(v, currency))
    summary_display["max_price"] = summary_display["max_price"].map(lambda v: format_price(v, currency))
    summary_display.columns = ["Airline", "Lowest Fare", "Average Fare", "Highest Fare", "Offers Count"]
    st.dataframe(summary_display, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    render_analytics_page(st.session_state.get("search_results", []))
