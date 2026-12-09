"""Side-by-side flight comparison component."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st


def compute_comparison_highlights(
    offers: List[Dict[str, Any]],
) -> Tuple[Optional[str], Optional[str]]:
    """Return (cheapest_offer_id, fastest_offer_id) among compared offers."""
    if not offers:
        return None, None
    cheapest = min(offers, key=lambda o: (o.get("total_price", float("inf")), o.get("total_duration_minutes", 0)))
    fastest = min(offers, key=lambda o: (o.get("total_duration_minutes", float("inf")), o.get("total_price", 0.0)))
    return cheapest.get("offer_id"), fastest.get("offer_id")


def render_comparison_view(all_offers: List[Dict[str, Any]]) -> None:
    """Render side-by-side comparison of user-selected flight offers."""
    st.markdown("### Side-by-Side Flight Comparison")

    if not all_offers:
        st.info("Run a flight search first, then add flights to compare from Search Results.")
        return

    offer_map = {o["offer_id"]: o for o in all_offers}
    compare_ids: List[str] = [
        oid for oid in st.session_state.get("compare_offer_ids", []) if oid in offer_map
    ]
    st.session_state["compare_offer_ids"] = compare_ids

    # Allow direct selection/adjustment on the Comparison page too
    label_map = {
        oid: f"{o['airline_name']} ({o['flight_number']}) • {o['departure_time_display']} • {o['price_display']}"
        for oid, o in offer_map.items()
    }
    chosen_ids = st.multiselect(
        "Select 2 to 4 flights to compare",
        options=list(offer_map.keys()),
        default=compare_ids,
        format_func=lambda oid: label_map.get(oid, oid),
        max_selections=4,
        key="comparison_multiselect",
    )
    if chosen_ids != compare_ids:
        st.session_state["compare_offer_ids"] = chosen_ids
        compare_ids = chosen_ids

    if len(compare_ids) < 2:
        st.info("Select at least **2 flights** (using the selector above or 'Add to Compare' on Search Results) to view the side-by-side comparison.")
        return

    compared_offers = [offer_map[oid] for oid in compare_ids]
    cheapest_id, fastest_id = compute_comparison_highlights(compared_offers)

    # Highlight summary banner
    c1, c2 = st.columns(2)
    cheapest_offer = offer_map[cheapest_id]
    fastest_offer = offer_map[fastest_id]
    c1.success(
        f"**Cheapest Option:** {cheapest_offer['airline_name']} ({cheapest_offer['flight_number']}) — "
        f"**{cheapest_offer['price_display']}**"
    )
    c2.info(
        f"**Fastest Option:** {fastest_offer['airline_name']} ({fastest_offer['flight_number']}) — "
        f"**{fastest_offer['total_duration_display']}**"
    )

    # Side-by-side visual cards
    cols = st.columns(len(compared_offers))
    for col, offer in zip(cols, compared_offers):
        oid = offer["offer_id"]
        tags = []
        if oid == cheapest_id:
            tags.append('<span class="ff-badge-tag ff-tag-cheapest">Cheapest</span>')
        if oid == fastest_id:
            tags.append('<span class="ff-badge-tag ff-tag-fastest">Fastest</span>')
        tags_html = " ".join(tags)

        with col:
            st.markdown(
                f"""
                <div class="ff-card">
                    <div style="margin-bottom:0.4rem;">{tags_html}</div>
                    <div style="font-size:1.05rem;font-weight:700;color:#0F172A;">{offer['airline_name']}</div>
                    <div style="font-size:0.82rem;color:#64748B;margin-bottom:0.65rem;">{offer['flight_number']}</div>
                    <div style="font-size:1.35rem;font-weight:800;color:#1557B0;margin-bottom:0.65rem;">{offer['price_display']}</div>
                    <div style="font-size:0.86rem;line-height:1.6;">
                        <b>Route:</b> {offer['origin_code']} → {offer['destination_code']}<br>
                        <b>Departure:</b> {offer['departure_time_display']} ({offer['departure_date_display']})<br>
                        <b>Arrival:</b> {offer['arrival_time_display']} ({offer['arrival_date_display']})<br>
                        <b>Duration:</b> {offer['total_duration_display']}<br>
                        <b>Stops:</b> {offer['stops_label']}<br>
                        <b>Connecting:</b> {offer['connecting_summary']}<br>
                        <b>Baggage:</b> {offer['baggage_info']}<br>
                        <b>Fare:</b> {offer['fare_info']}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # Structured comparison table
    st.markdown("#### Detailed Comparison Matrix")
    matrix_rows = {
        "Parameter": [
            "Airline",
            "Flight Number",
            "Ticket Price",
            "Departure Time",
            "Arrival Time",
            "Total Duration",
            "Stops",
            "Connecting Airports",
            "Checked Baggage",
            "Cabin Baggage",
            "Fare Conditions",
        ]
    }
    for offer in compared_offers:
        oid = offer["offer_id"]
        col_label = f"{offer['airline_code']} {offer['flight_number']}"
        badges = []
        if oid == cheapest_id:
            badges.append("Cheapest")
        if oid == fastest_id:
            badges.append("Fastest")
        if badges:
            col_label = f"{col_label} [{' / '.join(badges)}]"

        matrix_rows[col_label] = [
            offer["airline_name"],
            offer["flight_number"],
            offer["price_display"],
            f"{offer['departure_time_display']} ({offer['departure_date_display']})",
            f"{offer['arrival_time_display']} ({offer['arrival_date_display']})",
            offer["total_duration_display"],
            offer["stops_label"],
            offer["connecting_summary"],
            offer["baggage_info"],
            offer["cabin_baggage_info"],
            offer["fare_info"],
        ]

    st.dataframe(pd.DataFrame(matrix_rows), use_container_width=True, hide_index=True)
