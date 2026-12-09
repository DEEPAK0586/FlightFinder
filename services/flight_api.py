"""Duffel Flight Offers Search, Single Offer Pricing, and Places Suggestions API client."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any, Dict, List, Optional

import requests

from config.settings import (
    MAX_PASSENGERS,
    POPULAR_AIRPORTS,
    TRAVEL_CLASSES,
    DuffelConfig,
    get_duffel_config,
)
from services.auth import DuffelAuthError, DuffelAuthProvider, get_auth_provider

IATA_CODE_PATTERN = re.compile(r"^[A-Z]{3}$")


class FlightAPIError(Exception):
    """Base exception for Flight API failures with safe user-facing messages."""

    def __init__(self, user_message: str, status_code: Optional[int] = None) -> None:
        super().__init__(user_message)
        self.user_message = user_message
        self.status_code = status_code


class FlightAPITimeoutError(FlightAPIError):
    """Raised when an API call exceeds the configured timeout."""


class FlightAPIRateLimitError(FlightAPIError):
    """Raised when the API returns HTTP 429 Too Many Requests."""


class FlightAPIValidationError(FlightAPIError):
    """Raised when search parameters fail client-side validation."""


@dataclass(frozen=True)
class SearchParams:
    """Validated parameters for a flight search request."""

    origin: str
    destination: str
    departure_date: date
    return_date: Optional[date] = None
    trip_type: str = "ONE_WAY"  # ONE_WAY | ROUND_TRIP
    adults: int = 1
    children: int = 0
    infants: int = 0
    travel_class: str = "economy"
    currency: str = "INR"
    max_connections: Optional[int] = None

    @property
    def total_passengers(self) -> int:
        return self.adults + self.children + self.infants


def validate_search_params(params: SearchParams, today: Optional[date] = None) -> List[str]:
    """Validate flight search inputs and return a list of human-readable errors."""
    errors: List[str] = []
    ref_today = today or date.today()

    origin = params.origin.strip().upper()
    destination = params.destination.strip().upper()

    if not IATA_CODE_PATTERN.match(origin):
        errors.append("Departure airport must be a valid 3-letter IATA code (e.g., MAA, DEL, JFK).")
    if not IATA_CODE_PATTERN.match(destination):
        errors.append("Destination airport must be a valid 3-letter IATA code (e.g., DEL, BOM, LHR).")
    if origin and destination and origin == destination:
        errors.append("Departure and destination airports cannot be the same.")

    if params.departure_date < ref_today:
        errors.append("Departure date cannot be in the past.")

    if params.trip_type == "ROUND_TRIP":
        if params.return_date is None:
            errors.append("Please select a return date for a round-trip search.")
        elif params.return_date < params.departure_date:
            errors.append("Return date cannot be earlier than the departure date.")

    if params.adults < 1:
        errors.append("At least 1 adult passenger is required.")
    if params.children < 0 or params.infants < 0:
        errors.append("Passenger counts cannot be negative.")
    if params.infants > params.adults:
        errors.append("Number of infants cannot exceed the number of adult passengers.")
    if params.total_passengers < 1 or params.total_passengers > MAX_PASSENGERS:
        errors.append(f"Total passengers must be between 1 and {MAX_PASSENGERS}.")

    valid_classes = set(TRAVEL_CLASSES.values())
    if params.travel_class.strip().lower() not in valid_classes:
        errors.append("Selected travel class is invalid.")

    return errors


class DuffelFlightClient:
    """Client for Duffel REST Air & Places APIs using Bearer token authentication."""

    OFFER_REQUESTS_PATH = "/air/offer_requests"
    OFFERS_PATH = "/air/offers"
    PLACES_SUGGESTIONS_PATH = "/places/suggestions"

    def __init__(
        self,
        auth_provider: Optional[DuffelAuthProvider] = None,
        config: Optional[DuffelConfig] = None,
        session: Optional[requests.Session] = None,
    ) -> None:
        self._config = config or get_duffel_config()
        self._auth_provider = auth_provider or (
            DuffelAuthProvider(self._config) if config is not None else get_auth_provider()
        )
        self._session = session or requests.Session()

    @staticmethod
    def _extract_duffel_error_message(response: requests.Response) -> str:
        """Safely parse Duffel error payload without leaking tokens or stack details."""
        try:
            payload = response.json()
            errors = payload.get("errors", [])
            if errors and isinstance(errors, list):
                first = errors[0]
                message = first.get("message") or first.get("title")
                if message:
                    return str(message)
        except ValueError:
            pass
        return f"Duffel API request failed with status code {response.status_code}."

    def _request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        json_body: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute an authenticated Duffel REST API request with comprehensive error handling."""
        try:
            headers = self._auth_provider.get_auth_headers()
        except DuffelAuthError as exc:
            raise FlightAPIError(exc.user_message, status_code=exc.status_code) from exc

        url = f"{self._config.base_url}{path}"

        try:
            response = self._session.request(
                method=method,
                url=url,
                params=params,
                json=json_body,
                headers=headers,
                timeout=self._config.timeout_seconds,
            )
        except requests.exceptions.Timeout as exc:
            raise FlightAPITimeoutError(
                "The flight search request timed out. Please try again or broaden your search."
            ) from exc
        except requests.exceptions.RequestException as exc:
            raise FlightAPIError(
                "Network error while contacting the Duffel Flight API. Please try again."
            ) from exc

        if response.status_code in (401, 403):
            raise FlightAPIError(
                "Duffel API authentication failed. Verify DUFFEL_ACCESS_TOKEN in your .env file.",
                status_code=response.status_code,
            )

        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After") or response.headers.get("ratelimit-reset")
            hint = f" Please wait {retry_after}s and retry." if retry_after else " Please wait a moment and retry."
            raise FlightAPIRateLimitError(
                f"Duffel API rate limit reached.{hint}",
                status_code=429,
            )

        if response.status_code in (400, 422):
            detail = self._extract_duffel_error_message(response)
            raise FlightAPIError(f"Invalid flight search request: {detail}", status_code=response.status_code)

        if not response.ok:
            detail = self._extract_duffel_error_message(response)
            raise FlightAPIError(detail, status_code=response.status_code)

        try:
            return response.json()
        except ValueError as exc:
            raise FlightAPIError("Received malformed JSON from the Duffel API.") from exc

    def search_flights(self, params: SearchParams) -> Dict[str, Any]:
        """Search flight offers using Duffel POST /air/offer_requests?return_offers=true."""
        validation_errors = validate_search_params(params)
        if validation_errors:
            raise FlightAPIValidationError(" ".join(validation_errors))

        slices: List[Dict[str, str]] = [
            {
                "origin": params.origin.strip().upper(),
                "destination": params.destination.strip().upper(),
                "departure_date": params.departure_date.isoformat(),
            }
        ]
        if params.trip_type == "ROUND_TRIP" and params.return_date is not None:
            slices.append(
                {
                    "origin": params.destination.strip().upper(),
                    "destination": params.origin.strip().upper(),
                    "departure_date": params.return_date.isoformat(),
                }
            )

        passengers: List[Dict[str, str]] = (
            [{"type": "adult"} for _ in range(params.adults)]
            + [{"type": "child"} for _ in range(params.children)]
            + [{"type": "infant_without_seat"} for _ in range(params.infants)]
        )

        request_data: Dict[str, Any] = {
            "slices": slices,
            "passengers": passengers,
            "cabin_class": params.travel_class.strip().lower(),
        }
        if params.max_connections is not None:
            request_data["max_connections"] = params.max_connections

        payload = self._request(
            "POST",
            self.OFFER_REQUESTS_PATH,
            params={"return_offers": "true"},
            json_body={"data": request_data},
        )

        data_obj = payload.get("data") if isinstance(payload, dict) else {}
        live_mode = data_obj.get("live_mode") if isinstance(data_obj, dict) else None
        is_test = (not bool(live_mode)) if live_mode is not None else self._config.is_test_environment

        payload["_meta_env"] = {
            "environment": "TEST / SANDBOX" if is_test else "PRODUCTION LIVE",
            "is_test": is_test,
            "base_url": self._config.base_url,
        }
        return payload

    def confirm_flight_price(self, raw_offer: Dict[str, Any]) -> Dict[str, Any]:
        """Verify latest offer pricing and expiration via Duffel GET /air/offers/{id}."""
        offer_id = str((raw_offer or {}).get("id") or "").strip()
        if not offer_id:
            raise FlightAPIValidationError("Offer ID is required to verify live pricing.")
        return self._request("GET", f"{self.OFFERS_PATH}/{offer_id}")

    def search_airports(self, keyword: str, limit: int = 10) -> List[Dict[str, str]]:
        """Search airports and cities via Duffel Places Suggestions API with local fallback."""
        cleaned = keyword.strip()
        if len(cleaned) < 2:
            return []

        if not self._config.is_configured:
            return self._search_local_airports(cleaned, limit=limit)

        try:
            payload = self._request(
                "GET",
                self.PLACES_SUGGESTIONS_PATH,
                params={"query": cleaned},
            )
            results: List[Dict[str, str]] = []
            for item in payload.get("data", []) or []:
                iata = str(item.get("iata_code") or "").upper()
                if not IATA_CODE_PATTERN.match(iata):
                    continue
                city_obj = item.get("city") or {}
                city_name = (
                    item.get("city_name")
                    or (city_obj.get("name") if isinstance(city_obj, dict) else None)
                    or item.get("name")
                    or iata
                )
                results.append(
                    {
                        "iata": iata,
                        "city": str(city_name).title(),
                        "name": str(item.get("name") or iata).title(),
                        "country": str(item.get("iata_country_code") or "").upper(),
                        "source": "duffel_api",
                    }
                )
                if len(results) >= limit:
                    break
            return results or self._search_local_airports(cleaned, limit=limit)
        except FlightAPIError:
            return self._search_local_airports(cleaned, limit=limit)

    @staticmethod
    def _search_local_airports(keyword: str, limit: int = 10) -> List[Dict[str, str]]:
        """Filter the curated airport directory when API lookup is unavailable."""
        q = keyword.strip().lower()
        matches: List[Dict[str, str]] = []
        for airport in POPULAR_AIRPORTS:
            haystack = (
                f"{airport['iata']} {airport['city']} {airport['name']} {airport['country']}"
            ).lower()
            if q in haystack:
                matches.append({**airport, "source": "directory"})
            if len(matches) >= limit:
                break
        return matches
