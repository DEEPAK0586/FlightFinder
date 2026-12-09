"""FlightFinder — Real-Time Flight Search & Price Comparison System."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import streamlit as st

from components.comparison import render_comparison_view
from components.filters import render_filters_and_sort
from components.flight_card import render_flight_card
from components.search_form import render_search_form
from config.settings import get_duffel_config
from database.connection import DatabaseError, test_connection
from database.queries import save_search_history
from pages.about import render_about_page
from pages.analytics import render_analytics_page
from pages.history import render_history_page
from services.flight_api import (
    DuffelFlightClient,
    FlightAPIError,
    FlightAPIRateLimitError,
    FlightAPITimeoutError,
    FlightAPIValidationError,
    SearchParams,
)
from services.flight_parser import parse_flight_offers

PAGES = [
    "Home / Flight Search",
    "Search Results",
    "Flight Comparison",
    "Price Analytics",
    "Search History",
    "About Project",
]


def _load_css() -> None:
    css_path = Path(__file__).resolve().parent / "assets" / "styles.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def _init_session_state() -> None:
    defaults: Dict[str, Any] = {
        "current_page": "Home / Flight Search",
        "nav_radio": "Home / Flight Search",
        "pending_nav_page": None,
        "search_results": [],
        "last_search_context": None,
        "last_api_error": None,
        "compare_offer_ids": [],
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

    pending = st.session_state.get("pending_nav_page")
    if pending in PAGES:
        st.session_state["current_page"] = pending
        st.session_state["nav_radio"] = pending
        st.session_state["pending_nav_page"] = None


def _navigate_to(page_name: str) -> None:
    """Queue navigation to be applied before sidebar radio widget instantiation on rerun."""
    st.session_state["pending_nav_page"] = page_name


@st.cache_data(ttl=20, show_spinner=False)
def _cached_db_status() -> tuple[bool, str]:
    return test_connection()


def _execute_flight_search(
    api_client: DuffelFlightClient,
    params: SearchParams,
    origin_name: str,
    dest_name: str,
) -> None:
    """Execute live Duffel flight search, parse offers, log to MySQL, and open results."""
    duffel_cfg = get_duffel_config()
    st.session_state["last_api_error"] = None

    with st.spinner(
        f"Searching live flights for {params.origin} → {params.destination} via Duffel API..."
    ):
        try:
            raw_response = api_client.search_flights(params)
            parsed_offers = parse_flight_offers(raw_response)
        except FlightAPIValidationError as exc:
            st.session_state["last_api_error"] = exc.user_message
            st.error(exc.user_message)
            return
        except FlightAPITimeoutError as exc:
            st.session_state["last_api_error"] = exc.user_message
            st.error(exc.user_message)
            return
        except FlightAPIRateLimitError as exc:
            st.session_state["last_api_error"] = exc.user_message
            st.warning(exc.user_message)
            return
        except FlightAPIError as exc:
            st.session_state["last_api_error"] = exc.user_message
            st.error(exc.user_message)
            return

    meta_env = raw_response.get("_meta_env") or {}
    env_label = meta_env.get("environment", duffel_cfg.environment_label)
    is_test_env = bool(meta_env.get("is_test", duffel_cfg.is_test_environment))
    offer_currency = parsed_offers[0]["currency"] if parsed_offers else params.currency

    st.session_state["search_results"] = parsed_offers
    st.session_state["compare_offer_ids"] = []
    st.session_state["last_search_context"] = {
        "origin": params.origin,
        "origin_name": origin_name,
        "destination": params.destination,
        "destination_name": dest_name,
        "departure_date": params.departure_date,
        "return_date": params.return_date,
        "trip_type": params.trip_type,
        "passengers": params.total_passengers,
        "travel_class": params.travel_class,
        "currency": offer_currency,
        "environment": env_label,
        "is_test": is_test_env,
    }

    min_price = min((o["total_price"] for o in parsed_offers), default=None)
    try:
        save_search_history(
            origin_code=params.origin,
            origin_name=origin_name,
            destination_code=params.destination,
            destination_name=dest_name,
            trip_type=params.trip_type,
            departure_date=params.departure_date,
            return_date=params.return_date,
            adults=params.adults,
            children=params.children,
            infants=params.infants,
            travel_class=params.travel_class,
            currency=offer_currency,
            results_count=len(parsed_offers),
            min_price=min_price,
            environment=env_label,
        )
    except DatabaseError:
        # Database logging failure should not block displaying live flight results.
        st.toast("Search succeeded, but MySQL history logging was skipped (DB unavailable).", icon="⚠️")

    _navigate_to("Search Results")
    st.rerun()


def _render_hero_banner() -> None:
    cfg = get_duffel_config()
    badge_cls = "ff-env-test" if cfg.is_test_environment else "ff-env-prod"
    st.markdown(
        f"""
        <div class="ff-hero">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.75rem;">
                <div>
                    <h1>✈ FlightFinder</h1>
                    <p>Real-Time Flight Search, Live Fare Verification &amp; Price Analytics</p>
                </div>
                <span class="ff-env-badge {badge_cls}">{cfg.environment_label}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_sidebar(api_client: DuffelFlightClient) -> str:
    cfg = get_duffel_config()
    with st.sidebar:
        st.markdown("## ✈ FlightFinder")
        st.caption("Smart Flight Comparison Platform")
        st.divider()

        selected = st.radio(
            "Navigation",
            options=PAGES,
            key="nav_radio",
        )
        st.session_state["current_page"] = selected

        st.divider()

        results_count = len(st.session_state.get("search_results", []))
        compare_count = len(st.session_state.get("compare_offer_ids", []))
        st.markdown("**Session Overview**")
        st.write(f"• Loaded offers: **{results_count}**")
        st.write(f"• Selected to compare: **{compare_count} / 4**")

        st.divider()
        st.markdown("**System Status**")
        if cfg.is_configured:
            st.success(f"Duffel API: Configured ({cfg.environment_label})")
        else:
            st.warning("Duffel API: Missing DUFFEL_ACCESS_TOKEN in .env")

        db_ok, _ = _cached_db_status()
        if db_ok:
            st.success("MySQL: Connected (flightfinder_db)")
        else:
            st.info("MySQL: Not connected (optional for search)")

        if compare_count >= 2 and st.session_state["current_page"] != "Flight Comparison":
            if st.button("Open Comparison View", type="primary", use_container_width=True):
                _navigate_to("Flight Comparison")
                st.rerun()

    return st.session_state["current_page"]


def _render_results_page(api_client: DuffelFlightClient) -> None:
    offers: List[Dict[str, Any]] = st.session_state.get("search_results", [])
    ctx = st.session_state.get("last_search_context")

    if ctx is None:
        st.info("No flight search executed yet. Start from **Home / Flight Search**.")
        if st.button("Go to Flight Search", type="primary"):
            _navigate_to("Home / Flight Search")
            st.rerun()
        return

    env_note = (
        "Sandbox / Test API results (simulated GDS inventory — not live bookable airline seats)."
        if ctx.get("is_test")
        else "Live Production API availability."
    )
    st.markdown(
        f"### Search Results: {ctx['origin_name']} ({ctx['origin']}) → {ctx['destination_name']} ({ctx['destination']})"
    )
    st.caption(
        f"Departure: **{ctx['departure_date']}** "
        f"{'| Return: **' + str(ctx['return_date']) + '**' if ctx.get('return_date') else '(One-way)'} | "
        f"Passengers: **{ctx['passengers']}** | Class: **{ctx['travel_class']}** | "
        f"Mode: **{ctx['environment']}** — {env_note}"
    )

    if not offers:
        st.warning(
            "No flight offers were returned by Duffel for this route and date combination. "
            "Try adjusting your dates, switching between major hub airports, or changing travel class."
        )
        if st.button("Modify Search", type="primary"):
            _navigate_to("Home / Flight Search")
            st.rerun()
        return

    filtered = render_filters_and_sort(offers)
    if not filtered:
        st.info("No flights match your active filter criteria. Adjust your filters above.")
        return

    cheapest_id = min(filtered, key=lambda o: o["total_price"])["offer_id"]
    fastest_id = min(filtered, key=lambda o: o["total_duration_minutes"])["offer_id"]

    for offer in filtered:
        render_flight_card(
            offer=offer,
            api_client=api_client,
            is_cheapest=(offer["offer_id"] == cheapest_id),
            is_fastest=(offer["offer_id"] == fastest_id),
        )


def main() -> None:
    st.set_page_config(
        page_title="FlightFinder — Real-Time Flight Search & Comparison",
        page_icon="✈",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _load_css()
    _init_session_state()

    api_client = DuffelFlightClient()
    active_page = _render_sidebar(api_client)
    _render_hero_banner()

    if active_page == "Home / Flight Search":
        cfg = get_duffel_config()
        if not cfg.is_configured:
            st.warning(
                "Duffel API access token is not configured yet. Add `DUFFEL_ACCESS_TOKEN` "
                "to `.env` to enable live flight searches."
            )
        with st.container(border=True):
            render_search_form(
                api_client=api_client,
                on_submit=lambda params, orig_name, dest_name: _execute_flight_search(
                    api_client, params, orig_name, dest_name
                ),
            )
    elif active_page == "Search Results":
        _render_results_page(api_client)
    elif active_page == "Flight Comparison":
        render_comparison_view(st.session_state.get("search_results", []))
    elif active_page == "Price Analytics":
        render_analytics_page(st.session_state.get("search_results", []))
    elif active_page == "Search History":
        render_history_page(
            on_rerun_search=lambda params, orig_name, dest_name: _execute_flight_search(
                api_client, params, orig_name, dest_name
            )
        )
    elif active_page == "About Project":
        render_about_page()


if __name__ == "__main__":
    main()
