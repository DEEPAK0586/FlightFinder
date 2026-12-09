"""Flight search form component with airport lookup, swap, and validation."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Callable, Dict, List, Optional

import streamlit as st

from config.settings import (
    DEFAULT_CURRENCY,
    MAX_PASSENGERS,
    POPULAR_AIRPORTS,
    SUPPORTED_CURRENCIES,
    TRAVEL_CLASSES,
)
from services.flight_api import DuffelFlightClient, SearchParams, validate_search_params


def _format_airport_option(airport: Dict[str, str]) -> str:
    city = airport.get("city", "")
    name = airport.get("name", "")
    iata = airport.get("iata", "")
    return f"{city} ({iata}) — {name}"


def _build_airport_catalog(extra_airports: List[Dict[str, str]]) -> Dict[str, Dict[str, str]]:
    catalog: Dict[str, Dict[str, str]] = {}
    for airport in POPULAR_AIRPORTS + extra_airports:
        code = airport.get("iata", "").upper()
        if code and code not in catalog:
            catalog[code] = airport
    return catalog


def _ensure_form_state() -> None:
    defaults = {
        "search_origin_iata": "MAA",
        "search_destination_iata": "DEL",
        "search_trip_type": "One-way",
        "search_departure_date": date.today() + timedelta(days=7),
        "search_return_date": date.today() + timedelta(days=14),
        "search_adults": 1,
        "search_children": 0,
        "search_infants": 0,
        "search_travel_class_label": "Economy",
        "search_currency": DEFAULT_CURRENCY if DEFAULT_CURRENCY in SUPPORTED_CURRENCIES else "INR",
        "dynamic_airports": [],
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _sync_airport_widgets(origin: str, destination: str, catalog_codes: List[str]) -> None:
    orig_code = origin.strip().upper()
    dest_code = destination.strip().upper()
    st.session_state["search_origin_iata"] = orig_code
    st.session_state["search_destination_iata"] = dest_code
    st.session_state["orig_select_box"] = orig_code if orig_code in catalog_codes else "CUSTOM"
    st.session_state["dest_select_box"] = dest_code if dest_code in catalog_codes else "CUSTOM"
    if orig_code not in catalog_codes:
        st.session_state["custom_origin_iata"] = orig_code
    if dest_code not in catalog_codes:
        st.session_state["custom_dest_iata"] = dest_code


def _swap_airports(catalog_codes: List[str]) -> None:
    origin = st.session_state.get("search_origin_iata", "MAA")
    dest = st.session_state.get("search_destination_iata", "DEL")
    _sync_airport_widgets(dest, origin, catalog_codes)


def _apply_preset_route(origin: str, destination: str, catalog_codes: List[str]) -> None:
    _sync_airport_widgets(origin, destination, catalog_codes)


def render_search_form(
    api_client: DuffelFlightClient,
    on_submit: Callable[[SearchParams, str, str], None],
) -> None:
    """Render the interactive flight search interface and trigger search on valid submit."""
    _ensure_form_state()

    st.markdown("### Search Flights")
    st.caption(
        "Search domestic and international flights using live Duffel Flight Offers API."
    )

    # Optional dynamic airport lookup using Duffel Places Suggestions API
    with st.expander("Airport & City Autocomplete Lookup (Duffel Places API)", expanded=False):
        lookup_col1, lookup_col2 = st.columns([3, 1])
        lookup_query = lookup_col1.text_input(
            "Type city or airport name (min 2 characters)",
            placeholder="e.g., Tokyo, Paris, Hyderabad, Zurich...",
            key="airport_lookup_query",
        )
        if lookup_col2.button("Find Airports", use_container_width=True, key="btn_lookup_airports"):
            if len(lookup_query.strip()) < 2:
                st.warning("Enter at least 2 characters to look up airports.")
            else:
                matches = api_client.search_airports(lookup_query.strip(), limit=10)
                if matches:
                    existing = st.session_state.get("dynamic_airports", [])
                    st.session_state["dynamic_airports"] = matches + existing
                    st.success(f"Found {len(matches)} airport(s) and added them to the selectors below.")
                else:
                    st.info("No matching airports found. You can still enter any 3-letter IATA code directly.")

    catalog = _build_airport_catalog(st.session_state.get("dynamic_airports", []))
    known_codes = list(catalog.keys())
    iata_codes = known_codes + ["CUSTOM"]

    # Ensure widget keys are initialized once to align with search_origin_iata / search_destination_iata
    if "orig_select_box" not in st.session_state:
        curr_orig = st.session_state["search_origin_iata"].upper()
        st.session_state["orig_select_box"] = curr_orig if curr_orig in known_codes else "CUSTOM"
    if "dest_select_box" not in st.session_state:
        curr_dest = st.session_state["search_destination_iata"].upper()
        st.session_state["dest_select_box"] = curr_dest if curr_dest in known_codes else "CUSTOM"

    # Popular quick-fill route chips (only sets airport codes; never fabricates flight data)
    preset_cols = st.columns([1.4, 1, 1, 1, 1, 1])
    preset_cols[0].markdown("**Popular routes:**")
    presets = [("MAA → DEL", "MAA", "DEL"), ("DEL → BOM", "DEL", "BOM"), ("BLR → DXB", "BLR", "DXB"), ("DEL → LHR", "DEL", "LHR"), ("BOM → SIN", "BOM", "SIN")]
    for idx, (label, orig, dest) in enumerate(presets, start=1):
        preset_cols[idx].button(
            label,
            key=f"preset_{orig}_{dest}",
            use_container_width=True,
            on_click=_apply_preset_route,
            args=(orig, dest, known_codes),
        )

    # Trip Type & Currency Row
    top_c1, top_c2, _ = st.columns([2, 1.5, 2.5])
    trip_choice = top_c1.radio(
        "Trip Type",
        options=["One-way", "Round-trip"],
        horizontal=True,
        key="search_trip_type",
    )
    currency = top_c2.selectbox(
        "Currency",
        options=list(SUPPORTED_CURRENCIES.keys()),
        key="search_currency",
    )

    # Departure, Swap Button, Destination Row
    col_orig, col_swap, col_dest = st.columns([5, 1, 5])

    with col_orig:
        current_orig = st.session_state.get("search_origin_iata", "MAA").upper()
        selected_orig = st.selectbox(
            "From (Departure City / Airport)",
            options=iata_codes,
            format_func=lambda code: (
                "Enter custom 3-letter IATA code..."
                if code == "CUSTOM"
                else _format_airport_option(catalog[code])
            ),
            key="orig_select_box",
        )
        if selected_orig == "CUSTOM":
            origin_iata = st.text_input(
                "Custom Departure IATA Code",
                value=current_orig if current_orig not in catalog else "",
                max_chars=3,
                placeholder="e.g., IXC",
                key="custom_origin_iata",
            ).strip().upper()
        else:
            origin_iata = selected_orig
        st.session_state["search_origin_iata"] = origin_iata

    with col_swap:
        st.markdown("<div style='height: 1.75rem;'></div>", unsafe_allow_html=True)
        st.button(
            "⇄",
            help="Swap departure and destination",
            on_click=_swap_airports,
            args=(known_codes,),
            use_container_width=True,
            key="btn_swap_airports",
        )

    with col_dest:
        current_dest = st.session_state.get("search_destination_iata", "DEL").upper()
        selected_dest = st.selectbox(
            "To (Destination City / Airport)",
            options=iata_codes,
            format_func=lambda code: (
                "Enter custom 3-letter IATA code..."
                if code == "CUSTOM"
                else _format_airport_option(catalog[code])
            ),
            key="dest_select_box",
        )
        if selected_dest == "CUSTOM":
            destination_iata = st.text_input(
                "Custom Destination IATA Code",
                value=current_dest if current_dest not in catalog else "",
                max_chars=3,
                placeholder="e.g., TRV",
                key="custom_dest_iata",
            ).strip().upper()
        else:
            destination_iata = selected_dest
        st.session_state["search_destination_iata"] = destination_iata

    # Dates, Passengers, Travel Class Row
    d_col1, d_col2, p_col1, p_col2, p_col3, c_col = st.columns([1.8, 1.8, 1, 1, 1, 1.8])

    dep_date = d_col1.date_input(
        "Departure Date",
        min_value=date.today(),
        key="search_departure_date",
    )

    is_round_trip = trip_choice == "Round-trip"
    if is_round_trip:
        if st.session_state["search_return_date"] < dep_date:
            st.session_state["search_return_date"] = dep_date + timedelta(days=3)
        ret_date: Optional[date] = d_col2.date_input(
            "Return Date",
            min_value=dep_date,
            key="search_return_date",
        )
    else:
        d_col2.text_input("Return Date", value="One-way trip", disabled=True, key="ret_disabled")
        ret_date = None

    adults = int(
        p_col1.number_input("Adults (12+)", min_value=1, max_value=MAX_PASSENGERS, step=1, key="search_adults")
    )
    children = int(
        p_col2.number_input("Children (2-11)", min_value=0, max_value=8, step=1, key="search_children")
    )
    infants = int(
        p_col3.number_input("Infants (<2)", min_value=0, max_value=9, step=1, key="search_infants")
    )
    travel_class_label = c_col.selectbox(
        "Travel Class",
        options=list(TRAVEL_CLASSES.keys()),
        key="search_travel_class_label",
    )

    # Search Action Row
    act_col1, act_col2 = st.columns([4, 1.5])
    total_pax = adults + children + infants
    act_col1.caption(
        f"Summary: **{origin_iata or '---'} → {destination_iata or '---'}** | "
        f"{trip_choice} | {total_pax} passenger(s) | {travel_class_label} | {currency}"
    )
    submitted = act_col2.button(
        "Search Flights",
        type="primary",
        use_container_width=True,
        key="btn_search_flights",
    )

    if submitted:
        params = SearchParams(
            origin=origin_iata,
            destination=destination_iata,
            departure_date=dep_date,
            return_date=ret_date,
            trip_type="ROUND_TRIP" if is_round_trip else "ONE_WAY",
            adults=adults,
            children=children,
            infants=infants,
            travel_class=TRAVEL_CLASSES[travel_class_label],
            currency=currency,
        )
        errors = validate_search_params(params)
        if errors:
            for err in errors:
                st.error(err)
            return

        origin_name = catalog.get(origin_iata, {}).get("city", origin_iata)
        dest_name = catalog.get(destination_iata, {}).get("city", destination_iata)
        on_submit(params, origin_name, dest_name)
