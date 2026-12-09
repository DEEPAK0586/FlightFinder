"""End-to-end headless Streamlit UI tests using streamlit.testing.v1.AppTest."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from services.flight_parser import parse_flight_offers
from tests.test_flightfinder import _sample_duffel_response

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


def test_app_boots_and_navigates_all_pages():
    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.run()
    assert not at.exception

    assert at.radio("nav_radio").value == "Home / Flight Search"

    # Test Swap button swaps MAA and DEL
    assert at.session_state["search_origin_iata"] == "MAA"
    assert at.session_state["search_destination_iata"] == "DEL"
    at.button("btn_swap_airports").click().run()
    assert not at.exception
    assert at.session_state["search_origin_iata"] == "DEL"
    assert at.session_state["search_destination_iata"] == "MAA"

    # Test Preset route button updates both selectors
    at.button("preset_BLR_DXB").click().run()
    assert not at.exception
    assert at.session_state["search_origin_iata"] == "BLR"
    assert at.session_state["search_destination_iata"] == "DXB"

    # Navigate across all 6 pages with empty state and verify zero exceptions
    pages = [
        "Search Results",
        "Flight Comparison",
        "Price Analytics",
        "Search History",
        "About Project",
        "Home / Flight Search",
    ]
    for page in pages:
        at.radio("nav_radio").set_value(page).run()
        assert not at.exception, f"Exception on page {page}: {at.exception}"


def test_search_button_submits_and_navigates_to_results():
    sample_resp = _sample_duffel_response(round_trip=False)
    sample_resp["_meta_env"] = {
        "environment": "TEST / SANDBOX",
        "is_test": True,
        "base_url": "https://api.duffel.com",
    }

    with patch("services.flight_api.DuffelFlightClient.search_flights", return_value=sample_resp):
        at = AppTest.from_file(APP_PATH, default_timeout=15)
        at.run()
        assert not at.exception

        at.button("btn_search_flights").click().run()
        assert not at.exception, f"Exception after Search Flights click: {at.exception}"
        assert at.session_state["current_page"] == "Search Results"
        assert at.radio("nav_radio").value == "Search Results"
        assert len(at.session_state["search_results"]) == 3


def test_results_comparison_and_analytics_render_with_parsed_offers():
    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.run()
    assert not at.exception

    parsed = parse_flight_offers(_sample_duffel_response(round_trip=False))
    at.session_state["search_results"] = parsed
    at.session_state["compare_offer_ids"] = [parsed[0]["offer_id"], parsed[1]["offer_id"]]
    at.session_state["last_search_context"] = {
        "origin": "MAA",
        "origin_name": "Chennai",
        "destination": "DEL",
        "destination_name": "New Delhi",
        "departure_date": date.today() + timedelta(days=7),
        "return_date": None,
        "trip_type": "ONE_WAY",
        "passengers": 1,
        "travel_class": "economy",
        "currency": "INR",
        "environment": "TEST / SANDBOX",
        "is_test": True,
    }

    for page in ["Search Results", "Flight Comparison", "Price Analytics"]:
        at.radio("nav_radio").set_value(page).run()
        assert not at.exception, f"Exception rendering {page} with offers: {at.exception}"
