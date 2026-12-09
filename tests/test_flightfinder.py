"""Comprehensive unit and integration tests for FlightFinder (Duffel API)."""

from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import MagicMock, patch

import pytest
import requests

from components.comparison import compute_comparison_highlights
from components.filters import filter_and_sort_offers
from config.settings import DuffelConfig, MySQLConfig
from database import queries
from pages.analytics import compute_price_analytics
from services.auth import DuffelAuthError, DuffelAuthProvider
from services.flight_api import (
    DuffelFlightClient,
    FlightAPIError,
    FlightAPIRateLimitError,
    FlightAPITimeoutError,
    FlightAPIValidationError,
    SearchParams,
    validate_search_params,
)
from services.flight_parser import (
    format_duration,
    offers_to_dataframe,
    parse_flight_offers,
    parse_iso_duration,
)


def _sample_duffel_response(round_trip: bool = False) -> dict:
    """Build a realistic Duffel POST /air/offer_requests?return_offers=true payload for tests."""
    offer_1_slices = [
        {
            "id": "sli_001_out",
            "duration": "PT2H45M",
            "origin": {"iata_code": "MAA", "city_name": "Chennai"},
            "destination": {"iata_code": "DEL", "city_name": "New Delhi"},
            "segments": [
                {
                    "id": "seg_001",
                    "departing_at": "2026-12-20T06:00:00",
                    "arriving_at": "2026-12-20T08:45:00",
                    "duration": "PT2H45M",
                    "origin": {"iata_code": "MAA", "city_name": "Chennai"},
                    "origin_terminal": "1",
                    "destination": {"iata_code": "DEL", "city_name": "New Delhi"},
                    "destination_terminal": "3",
                    "marketing_carrier": {"iata_code": "AI", "name": "Air India"},
                    "marketing_carrier_flight_number": "440",
                    "operating_carrier": {"iata_code": "AI", "name": "Air India"},
                    "operating_carrier_flight_number": "440",
                    "aircraft": {"iata_code": "320", "name": "Airbus A320"},
                    "passengers": [
                        {
                            "cabin_class": "economy",
                            "cabin_class_marketing_name": "Classic",
                            "baggages": [{"type": "checked", "quantity": 1}, {"type": "carry_on", "quantity": 1}],
                        }
                    ],
                }
            ],
        }
    ]
    if round_trip:
        offer_1_slices.append(
            {
                "id": "sli_001_ret",
                "duration": "PT2H50M",
                "origin": {"iata_code": "DEL", "city_name": "New Delhi"},
                "destination": {"iata_code": "MAA", "city_name": "Chennai"},
                "segments": [
                    {
                        "id": "seg_002",
                        "departing_at": "2026-12-25T18:00:00",
                        "arriving_at": "2026-12-25T20:50:00",
                        "duration": "PT2H50M",
                        "origin": {"iata_code": "DEL"},
                        "origin_terminal": "3",
                        "destination": {"iata_code": "MAA"},
                        "destination_terminal": "1",
                        "marketing_carrier": {"iata_code": "AI", "name": "Air India"},
                        "marketing_carrier_flight_number": "539",
                        "aircraft": {"iata_code": "320", "name": "Airbus A320"},
                        "passengers": [{"cabin_class": "economy", "baggages": [{"type": "checked", "quantity": 1}]}],
                    }
                ],
            }
        )

    offer_2_slices = [
        {
            "id": "sli_002_out",
            "duration": "PT5H20M",
            "origin": {"iata_code": "MAA"},
            "destination": {"iata_code": "DEL"},
            "segments": [
                {
                    "id": "seg_003",
                    "departing_at": "2026-12-20T09:15:00",
                    "arriving_at": "2026-12-20T11:10:00",
                    "duration": "PT1H55M",
                    "origin": {"iata_code": "MAA"},
                    "destination": {"iata_code": "BOM", "city_name": "Mumbai"},
                    "marketing_carrier": {"iata_code": "6E", "name": "IndiGo"},
                    "marketing_carrier_flight_number": "612",
                    "aircraft": {"iata_code": "32N", "name": "Airbus A320neo"},
                    "passengers": [{"cabin_class": "economy", "baggages": [{"type": "checked", "quantity": 1}]}],
                },
                {
                    "id": "seg_004",
                    "departing_at": "2026-12-20T12:25:00",
                    "arriving_at": "2026-12-20T14:35:00",
                    "duration": "PT2H10M",
                    "origin": {"iata_code": "BOM"},
                    "destination": {"iata_code": "DEL"},
                    "marketing_carrier": {"iata_code": "6E", "name": "IndiGo"},
                    "marketing_carrier_flight_number": "2104",
                    "aircraft": {"iata_code": "32N", "name": "Airbus A320neo"},
                    "passengers": [{"cabin_class": "economy", "baggages": [{"type": "checked", "quantity": 1}]}],
                },
            ],
        }
    ]

    offer_3_slices = [
        {
            "id": "sli_003_out",
            "duration": "PT7H40M",
            "origin": {"iata_code": "MAA"},
            "destination": {"iata_code": "DEL"},
            "segments": [
                {
                    "id": "seg_005",
                    "departing_at": "2026-12-20T15:30:00",
                    "arriving_at": "2026-12-20T16:30:00",
                    "duration": "PT1H00M",
                    "origin": {"iata_code": "MAA"},
                    "destination": {"iata_code": "BLR"},
                    "marketing_carrier": {"iata_code": "UK", "name": "Vistara"},
                    "marketing_carrier_flight_number": "832",
                    "aircraft": {"name": "Airbus A320"},
                    "passengers": [{"cabin_class": "economy", "baggages": [{"type": "checked", "quantity": 2}]}],
                },
                {
                    "id": "seg_006",
                    "departing_at": "2026-12-20T17:45:00",
                    "arriving_at": "2026-12-20T18:55:00",
                    "duration": "PT1H10M",
                    "origin": {"iata_code": "BLR"},
                    "destination": {"iata_code": "HYD"},
                    "marketing_carrier": {"iata_code": "UK", "name": "Vistara"},
                    "marketing_carrier_flight_number": "898",
                    "aircraft": {"name": "Airbus A320"},
                    "passengers": [{"cabin_class": "economy", "baggages": [{"type": "checked", "quantity": 2}]}],
                },
                {
                    "id": "seg_007",
                    "departing_at": "2026-12-20T20:40:00",
                    "arriving_at": "2026-12-20T23:10:00",
                    "duration": "PT2H30M",
                    "origin": {"iata_code": "HYD"},
                    "destination": {"iata_code": "DEL"},
                    "marketing_carrier": {"iata_code": "UK", "name": "Vistara"},
                    "marketing_carrier_flight_number": "870",
                    "aircraft": {"name": "Airbus A320"},
                    "passengers": [{"cabin_class": "economy", "baggages": [{"type": "checked", "quantity": 2}]}],
                },
            ],
        }
    ]

    return {
        "data": {
            "id": "orq_test_001",
            "live_mode": False,
            "offers": [
                {
                    "id": "off_001",
                    "owner": {"iata_code": "AI", "name": "Air India"},
                    "total_amount": "6500.00",
                    "base_amount": "5600.00",
                    "total_currency": "INR",
                    "slices": offer_1_slices,
                    "conditions": {
                        "change_before_departure": {"allowed": True},
                        "refund_before_departure": {"allowed": False},
                    },
                },
                {
                    "id": "off_002",
                    "owner": {"iata_code": "6E", "name": "IndiGo"},
                    "total_amount": "5200.00",
                    "base_amount": "4500.00",
                    "total_currency": "INR",
                    "slices": offer_2_slices,
                    "conditions": {
                        "change_before_departure": {"allowed": False},
                        "refund_before_departure": {"allowed": False},
                    },
                },
                {
                    "id": "off_003",
                    "owner": {"iata_code": "UK", "name": "Vistara"},
                    "total_amount": "8900.00",
                    "base_amount": "7800.00",
                    "total_currency": "INR",
                    "slices": offer_3_slices,
                    "conditions": {
                        "change_before_departure": {"allowed": True},
                        "refund_before_departure": {"allowed": True},
                    },
                },
            ],
        }
    }


def _make_config(token: str = "duffel_test_token_123") -> DuffelConfig:
    return DuffelConfig(
        access_token=token,
        base_url="https://api.duffel.com",
        api_version="v2",
        timeout_seconds=10,
    )


# 1. Bearer token header generation & missing token validation
def test_duffel_bearer_auth_headers_and_missing_token():
    provider = DuffelAuthProvider(config=_make_config("duffel_test_abc"))
    headers = provider.get_auth_headers()
    assert headers["Authorization"] == "Bearer duffel_test_abc"
    assert headers["Duffel-Version"] == "v2"
    assert headers["Content-Type"] == "application/json"

    empty_provider = DuffelAuthProvider(config=_make_config(""))
    with pytest.raises(DuffelAuthError) as exc_info:
        empty_provider.get_auth_headers()
    assert "DUFFEL_ACCESS_TOKEN" in exc_info.value.user_message


# 2. Valid one-way flight search via Duffel POST /air/offer_requests
def test_valid_one_way_flight_search():
    session = MagicMock(spec=requests.Session)
    search_resp = MagicMock(status_code=201, ok=True)
    search_resp.json.return_value = _sample_duffel_response(round_trip=False)
    session.request.return_value = search_resp

    cfg = _make_config()
    client = DuffelFlightClient(config=cfg, session=session)

    dep = date.today() + timedelta(days=5)
    params = SearchParams(
        origin="MAA",
        destination="DEL",
        departure_date=dep,
        trip_type="ONE_WAY",
        adults=1,
        travel_class="economy",
        currency="INR",
    )
    payload = client.search_flights(params)
    parsed = parse_flight_offers(payload)

    call_kwargs = session.request.call_args.kwargs
    assert call_kwargs["method"] == "POST"
    assert call_kwargs["url"] == "https://api.duffel.com/air/offer_requests"
    assert call_kwargs["params"] == {"return_offers": "true"}
    assert call_kwargs["headers"]["Authorization"] == "Bearer duffel_test_token_123"
    assert call_kwargs["headers"]["Duffel-Version"] == "v2"
    assert len(call_kwargs["json"]["data"]["slices"]) == 1
    assert call_kwargs["json"]["data"]["cabin_class"] == "economy"
    assert call_kwargs["json"]["data"]["passengers"] == [{"type": "adult"}]

    assert len(parsed) == 3
    assert parsed[0]["origin_code"] == "MAA"
    assert parsed[0]["destination_code"] == "DEL"
    assert parsed[0]["stops"] == 0
    assert parsed[0]["outbound_duration_minutes"] == 165
    assert parsed[1]["stops"] == 1
    assert parsed[1]["connecting_airports"] == ["BOM"]
    assert parsed[2]["stops"] == 2
    assert payload["_meta_env"]["is_test"] is True


# 3. Valid round-trip flight search
def test_valid_round_trip_flight_search():
    session = MagicMock(spec=requests.Session)
    search_resp = MagicMock(status_code=201, ok=True)
    search_resp.json.return_value = _sample_duffel_response(round_trip=True)
    session.request.return_value = search_resp

    client = DuffelFlightClient(config=_make_config(), session=session)

    dep = date.today() + timedelta(days=7)
    ret = dep + timedelta(days=5)
    params = SearchParams(
        origin="MAA",
        destination="DEL",
        departure_date=dep,
        return_date=ret,
        trip_type="ROUND_TRIP",
        adults=2,
        children=1,
        infants=1,
        travel_class="business",
    )
    payload = client.search_flights(params)
    parsed = parse_flight_offers(payload)

    sent_data = session.request.call_args.kwargs["json"]["data"]
    assert len(sent_data["slices"]) == 2
    assert sent_data["slices"][1] == {
        "origin": "DEL",
        "destination": "MAA",
        "departure_date": ret.isoformat(),
    }
    assert sent_data["passengers"] == [
        {"type": "adult"},
        {"type": "adult"},
        {"type": "child"},
        {"type": "infant_without_seat"},
    ]
    assert parsed[0]["is_round_trip"] is True
    assert parsed[0]["return_summary"] is not None
    assert parsed[0]["total_duration_minutes"] == 165 + 170


# 4. Single offer verification (GET /air/offers/{id}) and Places lookup
def test_single_offer_pricing_and_places_lookup():
    session = MagicMock(spec=requests.Session)
    offer_resp = MagicMock(status_code=200, ok=True)
    offer_resp.json.return_value = {
        "data": {"id": "off_001", "total_amount": "6550.00", "total_currency": "INR"}
    }
    places_resp = MagicMock(status_code=200, ok=True)
    places_resp.json.return_value = {
        "data": [
            {
                "iata_code": "LHR",
                "city_name": "London",
                "name": "Heathrow Airport",
                "iata_country_code": "GB",
            }
        ]
    }
    session.request.side_effect = [offer_resp, places_resp]

    client = DuffelFlightClient(config=_make_config(), session=session)
    priced = client.confirm_flight_price({"id": "off_001"})
    assert priced["data"]["total_amount"] == "6550.00"
    assert session.request.call_args_list[0].kwargs["url"] == "https://api.duffel.com/air/offers/off_001"

    places = client.search_airports("heathrow")
    assert len(places) == 1
    assert places[0]["iata"] == "LHR"
    assert places[0]["source"] == "duffel_api"


# 5. Invalid airport codes & same origin/destination
def test_invalid_airport_codes_and_same_city_validation():
    future = date.today() + timedelta(days=3)
    bad_iata = SearchParams(origin="MA", destination="12X", departure_date=future)
    errors = validate_search_params(bad_iata)
    assert len(errors) == 2

    same_city = SearchParams(origin="DEL", destination="DEL", departure_date=future)
    same_errors = validate_search_params(same_city)
    assert any("cannot be the same" in e for e in same_errors)

    client = DuffelFlightClient(config=_make_config())
    with pytest.raises(FlightAPIValidationError):
        client.search_flights(bad_iata)


# 6. Past departure dates & invalid return date / passengers
def test_past_departure_date_and_passenger_validation():
    yesterday = date.today() - timedelta(days=1)
    params = SearchParams(
        origin="MAA",
        destination="DEL",
        departure_date=yesterday,
        return_date=yesterday - timedelta(days=2),
        trip_type="ROUND_TRIP",
        adults=1,
        infants=2,
    )
    errors = validate_search_params(params)
    assert any("past" in e.lower() for e in errors)
    assert any("earlier than the departure" in e.lower() for e in errors)
    assert any("infants" in e.lower() for e in errors)


# 7. Empty API responses
def test_empty_api_response_handling():
    parsed = parse_flight_offers({"data": {"id": "orq_empty", "offers": []}})
    assert parsed == []
    df = offers_to_dataframe(parsed)
    assert df.empty
    assert compute_price_analytics(df) == {}


# 8. API authentication failure (401/403)
def test_api_authentication_failure():
    session = MagicMock(spec=requests.Session)
    auth_resp = MagicMock(status_code=401, ok=False)
    session.request.return_value = auth_resp

    client = DuffelFlightClient(config=_make_config("duffel_test_invalid"), session=session)
    params = SearchParams(origin="MAA", destination="DEL", departure_date=date.today() + timedelta(days=2))
    with pytest.raises(FlightAPIError) as api_exc:
        client.search_flights(params)
    assert api_exc.value.status_code == 401
    assert "authentication failed" in api_exc.value.user_message.lower()


# 9. API timeout & rate limit handling
def test_api_timeout_and_rate_limit_handling():
    session = MagicMock(spec=requests.Session)
    session.request.side_effect = requests.exceptions.Timeout("Read timed out")

    client = DuffelFlightClient(config=_make_config(), session=session)
    params = SearchParams(origin="MAA", destination="DEL", departure_date=date.today() + timedelta(days=4))

    with pytest.raises(FlightAPITimeoutError):
        client.search_flights(params)

    session.request.side_effect = None
    rate_resp = MagicMock(status_code=429, ok=False, headers={"Retry-After": "10"})
    session.request.return_value = rate_resp
    with pytest.raises(FlightAPIRateLimitError):
        client.search_flights(params)


# 10. Sorting and filtering
def test_sorting_and_filtering():
    offers = parse_flight_offers(_sample_duffel_response())

    cheapest = filter_and_sort_offers(offers, sort_by="Cheapest")
    assert [o["offer_id"] for o in cheapest] == ["off_002", "off_001", "off_003"]

    fastest = filter_and_sort_offers(offers, sort_by="Fastest")
    assert [o["offer_id"] for o in fastest] == ["off_001", "off_002", "off_003"]

    earliest = filter_and_sort_offers(offers, sort_by="Earliest Departure")
    assert [o["offer_id"] for o in earliest] == ["off_001", "off_002", "off_003"]

    latest = filter_and_sort_offers(offers, sort_by="Latest Departure")
    assert [o["offer_id"] for o in latest] == ["off_003", "off_002", "off_001"]

    direct_only = filter_and_sort_offers(
        offers, allow_direct=True, allow_one_stop=False, allow_multi_stop=False
    )
    assert [o["offer_id"] for o in direct_only] == ["off_001"]

    one_stop_only = filter_and_sort_offers(
        offers, allow_direct=False, allow_one_stop=True, allow_multi_stop=False
    )
    assert [o["offer_id"] for o in one_stop_only] == ["off_002"]

    airline_filtered = filter_and_sort_offers(offers, selected_airlines=["Air India", "Vistara"])
    assert {o["airline_name"] for o in airline_filtered} == {"Air India", "Vistara"}

    price_filtered = filter_and_sort_offers(offers, price_range=(5000.0, 7000.0))
    assert {o["offer_id"] for o in price_filtered} == {"off_001", "off_002"}


# 11. Flight comparison & analytics
def test_flight_comparison_and_analytics():
    offers = parse_flight_offers(_sample_duffel_response())
    cheapest_id, fastest_id = compute_comparison_highlights(offers)
    assert cheapest_id == "off_002"
    assert fastest_id == "off_001"

    df = offers_to_dataframe(offers)
    analytics = compute_price_analytics(df)
    assert analytics["min_price"] == 5200.0
    assert analytics["max_price"] == 8900.0
    assert analytics["min_duration_minutes"] == 165
    assert analytics["total_offers"] == 3


# 12. Database insertion and retrieval
def test_database_insertion_and_retrieval():
    fake_conn = MagicMock()
    fake_conn.is_connected.return_value = True
    fake_cursor = MagicMock()
    fake_cursor.lastrowid = 42
    fake_cursor.fetchall.return_value = [
        {
            "id": 42,
            "origin_code": "MAA",
            "destination_code": "DEL",
            "trip_type": "ONE_WAY",
            "departure_date": date(2026, 12, 20),
            "return_date": None,
            "passenger_count": 1,
            "travel_class": "economy",
            "currency": "INR",
            "results_count": 3,
            "min_price": 5200.0,
        }
    ]
    fake_conn.cursor.return_value = fake_cursor

    cfg = MySQLConfig(host="localhost", port=3306, user="root", password="", database="flightfinder_db")

    with patch("database.queries.ensure_schema"), patch("database.queries.get_db_connection") as mock_ctx:
        mock_ctx.return_value.__enter__.return_value = fake_conn

        inserted_id = queries.save_search_history(
            origin_code="MAA",
            origin_name="Chennai",
            destination_code="DEL",
            destination_name="New Delhi",
            trip_type="ONE_WAY",
            departure_date=date(2026, 12, 20),
            return_date=None,
            adults=1,
            children=0,
            infants=0,
            travel_class="economy",
            currency="INR",
            results_count=3,
            min_price=5200.0,
            config=cfg,
        )
        assert inserted_id == 42
        fake_conn.commit.assert_called_once()

        rows = queries.get_search_history(limit=10, origin_filter="MAA", config=cfg)
        assert len(rows) == 1
        assert rows[0]["origin_code"] == "MAA"
        assert rows[0]["destination_code"] == "DEL"


# 13. Helper duration unit test
def test_iso_duration_parser_and_formatter():
    assert parse_iso_duration("PT2H45M") == 165
    assert parse_iso_duration("PT55M") == 55
    assert parse_iso_duration("P1DT1H5M") == 1505
    assert format_duration(165) == "2h 45m"
