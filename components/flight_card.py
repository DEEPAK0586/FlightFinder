"""Flight card component with details modal/expander, live price check, compare & save actions."""

from __future__ import annotations

import html
from typing import Any, Dict, Optional

import streamlit as st

from config.settings import AIRPORT_CITY_MAP
from database.connection import DatabaseError
from database.queries import save_flight_offer
from services.flight_api import DuffelFlightClient, FlightAPIError
from services.flight_parser import format_price


def _stop_badge_class(stops: int) -> str:
    if stops == 0:
        return "ff-stop-direct"
    if stops == 1:
        return "ff-stop-one"
    return "ff-stop-multi"


def _airport_label(iata: str) -> str:
    city = AIRPORT_CITY_MAP.get(iata, "")
    return f"{city} ({iata})" if city else iata


def render_flight_card(
    offer: Dict[str, Any],
    api_client: DuffelFlightClient,
    is_cheapest: bool = False,
    is_fastest: bool = False,
) -> None:
    """Render an individual flight card with View Details, Check Price, Compare, and Save actions."""
    offer_id = offer["offer_id"]
    airline_name = html.escape(offer["airline_name"])
    airline_code = html.escape(offer["airline_code"])
    flight_number = html.escape(offer["flight_number"])
    logo_url = html.escape(offer.get("airline_logo_url", ""))

    origin_label = html.escape(_airport_label(offer["origin_code"]))
    dest_label = html.escape(_airport_label(offer["destination_code"]))
    dep_time = html.escape(offer["departure_time_display"])
    dep_date = html.escape(offer["departure_date_display"])
    arr_time = html.escape(offer["arrival_time_display"])
    arr_date = html.escape(offer["arrival_date_display"])

    out_dur = html.escape(offer["outbound_duration_display"])
    stops_label = html.escape(offer["stops_label"])
    stop_cls = _stop_badge_class(int(offer["stops"]))
    price_display = html.escape(offer["price_display"])
    currency = html.escape(offer["currency"])

    badges_html = ""
    if is_cheapest:
        badges_html += '<span class="ff-badge-tag ff-tag-cheapest">Cheapest</span>'
    if is_fastest:
        badges_html += '<span class="ff-badge-tag ff-tag-fastest">Fastest</span>'

    return_block_html = ""
    if offer.get("is_round_trip") and offer.get("return_summary"):
        ret = offer["return_summary"]
        ret_orig = html.escape(_airport_label(ret["origin_code"]))
        ret_dest = html.escape(_airport_label(ret["destination_code"]))
        ret_dep_t = html.escape(ret["departure_time"])
        ret_dep_d = html.escape(ret["departure_date"])
        ret_arr_t = html.escape(ret["arrival_time"])
        ret_arr_d = html.escape(ret["arrival_date"])
        ret_dur = html.escape(ret["duration_display"])
        ret_stops = "Non-stop" if ret["stops"] == 0 else (f"{ret['stops']} Stop" if ret["stops"] == 1 else f"{ret['stops']} Stops")
        ret_stop_cls = _stop_badge_class(int(ret["stops"]))
        return_block_html = (
            '<div style="margin-top:0.85rem; padding-top:0.75rem; border-top:1px dashed #DBEAFE;">'
            '<div style="font-size:0.74rem; font-weight:700; color:#1A73E8; text-transform:uppercase; margin-bottom:0.35rem;">Return Flight</div>'
            '<div class="ff-route-grid" style="margin:0;">'
            f'<div class="ff-endpoint"><span class="ff-time">{ret_dep_t}</span><span class="ff-airport">{ret_orig}</span><span class="ff-date-sub">{ret_dep_d}</span></div>'
            f'<div class="ff-leg-line"><div class="ff-duration-label">{ret_dur}</div><div class="ff-track"></div><span class="ff-stop-pill {ret_stop_cls}">{html.escape(ret_stops)}</span></div>'
            f'<div class="ff-endpoint ff-endpoint-right"><span class="ff-time">{ret_arr_t}</span><span class="ff-airport">{ret_dest}</span><span class="ff-date-sub">{ret_arr_d}</span></div>'
            '</div></div>'
        )

    connecting_chip = html.escape(offer.get("connecting_summary", "Direct flight"))
    baggage_chip = html.escape(offer.get("baggage_info", "Check airline policy"))
    fare_chip = html.escape(offer.get("fare_info", "Economy"))
    seats = offer.get("bookable_seats")
    seats_chip = f'<span class="ff-meta-chip">Seats left: {int(seats)}</span>' if seats else ""

    card_html = (
        '<div class="ff-card">'
        '  <div class="ff-flight-header">'
        '    <div class="ff-airline-wrap">'
        f'      <img class="ff-airline-logo" src="{logo_url}" alt="{airline_code}" onerror="this.style.display=\'none\'">'
        '      <div>'
        f'        <div class="ff-airline-name">{airline_name} <span style="font-weight:500;color:#64748B;">({airline_code})</span> {badges_html}</div>'
        f'        <div class="ff-flight-num">Flight: {flight_number}</div>'
        '      </div>'
        '    </div>'
        '    <div class="ff-price-box">'
        f'      <div class="ff-price-amount">{price_display}</div>'
        f'      <div class="ff-price-sub">Total price ({currency})</div>'
        '    </div>'
        '  </div>'
        '  <div class="ff-route-grid">'
        '    <div class="ff-endpoint">'
        f'      <span class="ff-time">{dep_time}</span>'
        f'      <span class="ff-airport">{origin_label}</span>'
        f'      <span class="ff-date-sub">{dep_date}</span>'
        '    </div>'
        '    <div class="ff-leg-line">'
        f'      <div class="ff-duration-label">Duration: {out_dur}</div>'
        '      <div class="ff-track"></div>'
        f'      <span class="ff-stop-pill {stop_cls}">{stops_label}</span>'
        '    </div>'
        '    <div class="ff-endpoint ff-endpoint-right">'
        f'      <span class="ff-time">{arr_time}</span>'
        f'      <span class="ff-airport">{dest_label}</span>'
        f'      <span class="ff-date-sub">{arr_date}</span>'
        '    </div>'
        '  </div>'
        f'  {return_block_html}'
        '  <div class="ff-meta-row">'
        f'    <span class="ff-meta-chip">Connecting: {connecting_chip}</span>'
        f'    <span class="ff-meta-chip">Baggage: {baggage_chip}</span>'
        f'    <span class="ff-meta-chip">Fare: {fare_chip}</span>'
        f'    {seats_chip}'
        '  </div>'
        '</div>'
    )
    st.markdown(card_html, unsafe_allow_html=True)

    # Action Buttons Bar
    compare_ids = st.session_state.setdefault("compare_offer_ids", [])
    is_compared = offer_id in compare_ids

    b1, b2, b3, b4 = st.columns(4)

    details_key = f"show_details_{offer_id}"
    if b1.button(
        "Hide Details" if st.session_state.get(details_key) else "View Details",
        key=f"btn_details_{offer_id}",
        use_container_width=True,
    ):
        st.session_state[details_key] = not st.session_state.get(details_key, False)
        st.rerun()

    if b2.button("Check Price", key=f"btn_price_{offer_id}", use_container_width=True):
        with st.spinner("Verifying live fare with Duffel Offers API..."):
            try:
                pricing_resp = api_client.confirm_flight_price(offer["raw_offer"])
                offer_data = pricing_resp.get("data") or {}
                if isinstance(offer_data, dict) and offer_data.get("total_amount"):
                    verified_total = float(offer_data.get("total_amount") or offer["total_price"])
                    verified_curr = str(offer_data.get("total_currency") or offer["currency"]).upper()
                    expires_at = offer_data.get("expires_at")
                    expiry_note = f" • Expires: {expires_at}" if expires_at else ""
                    st.session_state[f"verified_price_{offer_id}"] = (
                        f"Verified live price: {format_price(verified_total, verified_curr)} ({verified_curr}){expiry_note}"
                    )
                else:
                    st.session_state[f"verified_price_{offer_id}"] = "Price verified, no fare changes reported."
            except FlightAPIError as exc:
                st.session_state[f"verified_price_err_{offer_id}"] = exc.user_message

    compare_label = "Remove Compare" if is_compared else "Add to Compare"
    if b3.button(compare_label, key=f"btn_cmp_{offer_id}", use_container_width=True):
        if is_compared:
            compare_ids.remove(offer_id)
        else:
            if len(compare_ids) >= 4:
                st.warning("You can compare up to 4 flights side by side.")
            else:
                compare_ids.append(offer_id)
        st.session_state["compare_offer_ids"] = compare_ids
        st.rerun()

    if b4.button("Save Flight", key=f"btn_save_{offer_id}", use_container_width=True):
        ctx = st.session_state.get("last_search_context") or {}
        try:
            saved_id = save_flight_offer(
                parsed_offer=offer,
                trip_type=ctx.get("trip_type", "ONE_WAY"),
                departure_date=ctx.get("departure_date"),
                return_date=ctx.get("return_date"),
            )
            st.success(f"Flight saved to MySQL (ID #{saved_id}).")
        except DatabaseError as exc:
            st.warning(exc.user_message)

    # Display live pricing confirmation if checked
    if st.session_state.get(f"verified_price_{offer_id}"):
        st.success(st.session_state[f"verified_price_{offer_id}"])
    if st.session_state.get(f"verified_price_err_{offer_id}"):
        st.error(st.session_state[f"verified_price_err_{offer_id}"])

    # Expandable segment-by-segment details
    if st.session_state.get(details_key):
        with st.container(border=True):
            st.markdown(f"**Detailed Itinerary — Offer #{offer_id}**")
            for idx, itin in enumerate(offer.get("itineraries", [])):
                leg_title = "Outbound Journey" if idx == 0 else "Return Journey"
                st.markdown(f"**{leg_title}** (Total: {itin['duration_display']})")
                for seg_idx, seg in enumerate(itin.get("segments", []), start=1):
                    dep_term = f" (Terminal {seg['departure_terminal']})" if seg.get("departure_terminal") else ""
                    arr_term = f" (Terminal {seg['arrival_terminal']})" if seg.get("arrival_terminal") else ""
                    st.markdown(
                        f"- **Segment {seg_idx}:** {seg['airline_name']} `{seg['flight_number']}` | "
                        f"**{seg['departure_iata']}{dep_term}** {seg['departure_time']} ({seg['departure_date']}) → "
                        f"**{seg['arrival_iata']}{arr_term}** {seg['arrival_time']} ({seg['arrival_date']}) | "
                        f"Duration: `{seg['duration_display']}` | Aircraft: `{seg['aircraft']}`"
                    )
                    if seg.get("layover_after_display"):
                        st.caption(f"⏱ Layover in {seg['arrival_iata']}: {seg['layover_after_display']}")
            st.caption(
                f"Checked Baggage: {offer['baggage_info']} | Cabin Baggage: {offer['cabin_baggage_info']} | "
                f"Base Fare: {format_price(offer['base_price'], offer['currency'])} | "
                f"Total with Taxes: {offer['price_display']}"
            )
