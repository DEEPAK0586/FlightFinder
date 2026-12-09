"""Parser and DataFrame utilities for Duffel Offer Requests & Offers API responses."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from config.settings import AIRPORT_CITY_MAP, SUPPORTED_CURRENCIES

ISO_DURATION_RE = re.compile(
    r"^P(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?)?$"
)

FALLBACK_AIRLINE_NAMES: Dict[str, str] = {
    "ZZ": "Duffel Airways",
    "AI": "Air India",
    "6E": "IndiGo",
    "UK": "Vistara",
    "IX": "Air India Express",
    "SG": "SpiceJet",
    "QP": "Akasa Air",
    "EK": "Emirates",
    "EY": "Etihad Airways",
    "QR": "Qatar Airways",
    "SQ": "Singapore Airlines",
    "LH": "Lufthansa",
    "BA": "British Airways",
    "AF": "Air France",
    "KL": "KLM Royal Dutch Airlines",
    "TK": "Turkish Airlines",
    "UA": "United Airlines",
    "DL": "Delta Air Lines",
    "AA": "American Airlines",
    "TG": "Thai Airways",
    "MH": "Malaysia Airlines",
    "CX": "Cathay Pacific",
    "NH": "All Nippon Airways",
    "JL": "Japan Airlines",
    "QF": "Qantas",
}


def parse_iso_duration(iso_str: Optional[str]) -> int:
    """Convert an ISO-8601 duration string (e.g. 'PT2H45M') into total minutes."""
    if not iso_str or not isinstance(iso_str, str):
        return 0
    match = ISO_DURATION_RE.match(iso_str.strip().upper())
    if not match:
        return 0
    days = int(match.group("days") or 0)
    hours = int(match.group("hours") or 0)
    minutes = int(match.group("minutes") or 0)
    seconds = int(match.group("seconds") or 0)
    return days * 24 * 60 + hours * 60 + minutes + (1 if seconds >= 30 else 0)


def format_duration(minutes: int) -> str:
    """Format duration in minutes as e.g. '2h 45m'."""
    if minutes <= 0:
        return "0m"
    hours, mins = divmod(int(minutes), 60)
    if hours == 0:
        return f"{mins}m"
    return f"{hours}h {mins:02d}m"


def format_datetime_parts(iso_dt: Optional[str]) -> Tuple[str, str]:
    """Return (time_display, date_display) from an ISO datetime string."""
    if not iso_dt:
        return ("--:--", "--")
    try:
        dt = datetime.fromisoformat(iso_dt.replace("Z", "+00:00"))
        return (dt.strftime("%I:%M %p"), dt.strftime("%d %b %Y"))
    except ValueError:
        return (iso_dt, "")


def extract_departure_minutes_of_day(iso_dt: Optional[str]) -> int:
    """Return minutes since midnight (0-1439) for sorting by departure time."""
    if not iso_dt:
        return 0
    try:
        dt = datetime.fromisoformat(iso_dt.replace("Z", "+00:00"))
        return dt.hour * 60 + dt.minute
    except ValueError:
        return 0


def format_price(amount: float, currency: str) -> str:
    """Format a numeric price with its currency symbol or code."""
    code = (currency or "INR").upper()
    symbol = SUPPORTED_CURRENCIES.get(code, f"{code} ")
    if code == "INR":
        return f"{symbol}{amount:,.0f}" if amount.is_integer() else f"{symbol}{amount:,.2f}"
    return f"{symbol}{amount:,.2f}"


def get_airline_logo_url(carrier_code: str) -> str:
    """Return an airline logo URL keyed by IATA carrier code."""
    code = (carrier_code or "").strip().upper()
    return f"https://pics.avs.io/200/80/{code}.png" if code else ""


def _resolve_airline_name(carrier_obj: Optional[Dict[str, Any]], fallback_code: str = "") -> str:
    if isinstance(carrier_obj, dict) and carrier_obj.get("name"):
        return str(carrier_obj["name"])
    upper = (
        str(carrier_obj.get("iata_code") or fallback_code)
        if isinstance(carrier_obj, dict)
        else fallback_code
    ).strip().upper()
    if upper in FALLBACK_AIRLINE_NAMES:
        return FALLBACK_AIRLINE_NAMES[upper]
    return upper or "Unknown Airline"


def _compute_layover_minutes(prev_arrival_iso: str, next_departure_iso: str) -> int:
    try:
        arr = datetime.fromisoformat(prev_arrival_iso.replace("Z", "+00:00"))
        dep = datetime.fromisoformat(next_departure_iso.replace("Z", "+00:00"))
        diff = int((dep - arr).total_seconds() // 60)
        return max(0, diff)
    except ValueError:
        return 0


def _parse_slice(slice_obj: Dict[str, Any]) -> Dict[str, Any]:
    """Parse a Duffel slice object into normalized itinerary & segment dictionaries."""
    segments_raw = slice_obj.get("segments", []) or []
    duration_minutes = parse_iso_duration(slice_obj.get("duration"))

    parsed_segments: List[Dict[str, Any]] = []
    connecting_details: List[str] = []
    connecting_airports: List[str] = []

    for idx, seg in enumerate(segments_raw):
        origin_obj = seg.get("origin") or {}
        dest_obj = seg.get("destination") or {}

        marketing_carrier = seg.get("marketing_carrier") or {}
        operating_carrier = seg.get("operating_carrier") or {}
        carrier_obj = marketing_carrier if marketing_carrier else operating_carrier

        carrier_code = str(
            carrier_obj.get("iata_code") or operating_carrier.get("iata_code") or ""
        ).upper()
        airline_name = _resolve_airline_name(carrier_obj, carrier_code)
        flight_num = str(
            seg.get("marketing_carrier_flight_number")
            or seg.get("operating_carrier_flight_number")
            or ""
        )

        aircraft_obj = seg.get("aircraft") or {}
        if isinstance(aircraft_obj, dict):
            aircraft_name = str(aircraft_obj.get("name") or aircraft_obj.get("iata_code") or "N/A")
        else:
            aircraft_name = str(aircraft_obj or "N/A")

        dep_iso = str(seg.get("departing_at") or "")
        arr_iso = str(seg.get("arriving_at") or "")
        dep_time, dep_date = format_datetime_parts(dep_iso)
        arr_time, arr_date = format_datetime_parts(arr_iso)

        seg_duration_min = parse_iso_duration(seg.get("duration"))
        if seg_duration_min == 0 and dep_iso and arr_iso:
            seg_duration_min = _compute_layover_minutes(dep_iso, arr_iso)

        dep_iata = str(origin_obj.get("iata_code") or "").upper()
        arr_iata = str(dest_obj.get("iata_code") or "").upper()

        layover_min = 0
        if idx < len(segments_raw) - 1:
            next_dep = str(segments_raw[idx + 1].get("departing_at") or "")
            layover_min = _compute_layover_minutes(arr_iso, next_dep)
            if arr_iata:
                connecting_airports.append(arr_iata)
                city = dest_obj.get("city_name") or AIRPORT_CITY_MAP.get(arr_iata, "")
                label = f"{arr_iata} ({city})" if city else arr_iata
                if layover_min > 0:
                    label = f"{label} • {format_duration(layover_min)} layover"
                connecting_details.append(label)

        parsed_segments.append(
            {
                "carrier_code": carrier_code,
                "airline_name": airline_name,
                "flight_number": f"{carrier_code} {flight_num}".strip(),
                "departure_iata": dep_iata,
                "departure_terminal": str(seg.get("origin_terminal") or ""),
                "departure_iso": dep_iso,
                "departure_time": dep_time,
                "departure_date": dep_date,
                "arrival_iata": arr_iata,
                "arrival_terminal": str(seg.get("destination_terminal") or ""),
                "arrival_iso": arr_iso,
                "arrival_time": arr_time,
                "arrival_date": arr_date,
                "duration_minutes": seg_duration_min,
                "duration_display": format_duration(seg_duration_min),
                "aircraft": aircraft_name,
                "layover_after_minutes": layover_min,
                "layover_after_display": format_duration(layover_min) if layover_min > 0 else "",
            }
        )

    if duration_minutes == 0 and parsed_segments:
        duration_minutes = sum(
            s["duration_minutes"] + s["layover_after_minutes"] for s in parsed_segments
        )

    first_seg = parsed_segments[0] if parsed_segments else {}
    last_seg = parsed_segments[-1] if parsed_segments else {}
    stops = max(0, len(parsed_segments) - 1)

    slice_origin = (slice_obj.get("origin") or {}).get("iata_code") or first_seg.get("departure_iata", "")
    slice_dest = (slice_obj.get("destination") or {}).get("iata_code") or last_seg.get("arrival_iata", "")

    return {
        "origin_code": str(slice_origin).upper(),
        "destination_code": str(slice_dest).upper(),
        "departure_iso": first_seg.get("departure_iso", ""),
        "departure_time": first_seg.get("departure_time", "--:--"),
        "departure_date": first_seg.get("departure_date", ""),
        "arrival_iso": last_seg.get("arrival_iso", ""),
        "arrival_time": last_seg.get("arrival_time", "--:--"),
        "arrival_date": last_seg.get("arrival_date", ""),
        "duration_minutes": duration_minutes,
        "duration_display": format_duration(duration_minutes),
        "stops": stops,
        "connecting_airports": connecting_airports,
        "connecting_details": connecting_details,
        "flight_numbers": " / ".join(s["flight_number"] for s in parsed_segments if s["flight_number"]),
        "segments": parsed_segments,
    }


def _extract_baggage_and_fare(offer: Dict[str, Any]) -> Tuple[str, str, str, str]:
    """Extract checked baggage, cabin baggage, cabin class, and fare conditions from a Duffel offer."""
    checked_parts: List[str] = []
    cabin_parts: List[str] = []
    cabins: List[str] = []
    marketing_cabins: List[str] = []

    for slice_obj in offer.get("slices", []) or []:
        for seg in slice_obj.get("segments", []) or []:
            for pax in seg.get("passengers", []) or []:
                cabin = str(pax.get("cabin_class") or "").replace("_", " ").title()
                if cabin and cabin not in cabins:
                    cabins.append(cabin)

                mkt_cabin = str(pax.get("cabin_class_marketing_name") or "").strip()
                if mkt_cabin and mkt_cabin not in marketing_cabins:
                    marketing_cabins.append(mkt_cabin)

                for bag in pax.get("baggages", []) or []:
                    bag_type = str(bag.get("type") or "").lower()
                    qty = bag.get("quantity")
                    if qty is None:
                        continue
                    qty_int = int(qty)
                    if bag_type == "checked":
                        label = (
                            "No checked bag"
                            if qty_int == 0
                            else f"{qty_int} checked bag{'s' if qty_int != 1 else ''}"
                        )
                        if label not in checked_parts:
                            checked_parts.append(label)
                    elif bag_type == "carry_on":
                        label = (
                            "No carry-on bag"
                            if qty_int == 0
                            else f"{qty_int} cabin bag{'s' if qty_int != 1 else ''}"
                        )
                        if label not in cabin_parts:
                            cabin_parts.append(label)

    checked_str = ", ".join(checked_parts) if checked_parts else "Check airline policy"
    cabin_bag_str = ", ".join(cabin_parts) if cabin_parts else "Standard carry-on"
    cabin_str = ", ".join(cabins) if cabins else "Economy"

    conditions = offer.get("conditions") or {}
    condition_tags: List[str] = []
    refund_cond = conditions.get("refund_before_departure")
    if isinstance(refund_cond, dict):
        condition_tags.append("Refundable" if refund_cond.get("allowed") else "Non-refundable")
    change_cond = conditions.get("change_before_departure")
    if isinstance(change_cond, dict):
        condition_tags.append("Changeable" if change_cond.get("allowed") else "No changes")

    unique_marketing = [m for m in marketing_cabins if m.lower() != cabin_str.lower()]
    fare_parts = [p for p in [cabin_str, ", ".join(unique_marketing), " • ".join(condition_tags)] if p]
    fare_info_str = " • ".join(fare_parts) if fare_parts else cabin_str

    return checked_str, cabin_bag_str, cabin_str, fare_info_str


def _extract_raw_offers(api_response: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Extract Duffel offers list from /air/offer_requests response or direct offer list."""
    data = api_response.get("data")
    if isinstance(data, dict):
        offers = data.get("offers")
        if isinstance(offers, list):
            return offers
    if isinstance(data, list):
        return data
    offers = api_response.get("offers")
    if isinstance(offers, list):
        return offers
    return []


def parse_flight_offers(api_response: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Parse raw Duffel Offer Requests response into structured flight dicts."""
    if not api_response or not isinstance(api_response, dict):
        return []

    raw_offers = _extract_raw_offers(api_response)
    parsed: List[Dict[str, Any]] = []

    for offer in raw_offers:
        offer_id = str(offer.get("id") or "")
        slices_raw = offer.get("slices", []) or []
        if not slices_raw:
            continue

        parsed_slices = [_parse_slice(sl) for sl in slices_raw]
        outbound = parsed_slices[0]
        return_slice = parsed_slices[1] if len(parsed_slices) > 1 else None

        owner = offer.get("owner") or {}
        first_seg = outbound["segments"][0] if outbound["segments"] else {}

        primary_carrier = str(
            owner.get("iata_code") or first_seg.get("carrier_code") or ""
        ).upper()
        airline_name = _resolve_airline_name(owner, primary_carrier)
        logo_url = str(owner.get("logo_symbol_url") or "") or get_airline_logo_url(primary_carrier)

        try:
            total_price = float(offer.get("total_amount") or 0.0)
        except (TypeError, ValueError):
            total_price = 0.0
        try:
            base_price = float(offer.get("base_amount") or total_price)
        except (TypeError, ValueError):
            base_price = total_price
        currency = str(offer.get("total_currency") or "USD").upper()

        outbound_stops = outbound["stops"]
        return_stops = return_slice["stops"] if return_slice else 0
        max_stops = max(outbound_stops, return_stops) if return_slice else outbound_stops

        if max_stops == 0:
            stops_label = "Non-stop"
        elif max_stops == 1:
            stops_label = "1 Stop"
        else:
            stops_label = f"{max_stops} Stops"

        total_duration_minutes = outbound["duration_minutes"] + (
            return_slice["duration_minutes"] if return_slice else 0
        )

        all_connecting_airports = list(outbound["connecting_airports"])
        all_connecting_details = list(outbound["connecting_details"])
        if return_slice:
            for code in return_slice["connecting_airports"]:
                if code not in all_connecting_airports:
                    all_connecting_airports.append(code)
            for det in return_slice["connecting_details"]:
                all_connecting_details.append(f"Return: {det}")

        connecting_summary = (
            "; ".join(all_connecting_details) if all_connecting_details else "Direct flight"
        )

        checked_bag, cabin_bag, cabin_class, fare_info = _extract_baggage_and_fare(offer)

        parsed.append(
            {
                "offer_id": offer_id,
                "airline_code": primary_carrier,
                "airline_name": airline_name,
                "airline_logo_url": logo_url,
                "flight_number": outbound["flight_numbers"],
                "origin_code": outbound["origin_code"],
                "destination_code": outbound["destination_code"],
                "departure_time_iso": outbound["departure_iso"],
                "departure_time_display": outbound["departure_time"],
                "departure_date_display": outbound["departure_date"],
                "departure_minutes_of_day": extract_departure_minutes_of_day(outbound["departure_iso"]),
                "arrival_time_iso": outbound["arrival_iso"],
                "arrival_time_display": outbound["arrival_time"],
                "arrival_date_display": outbound["arrival_date"],
                "outbound_duration_minutes": outbound["duration_minutes"],
                "outbound_duration_display": outbound["duration_display"],
                "return_duration_minutes": return_slice["duration_minutes"] if return_slice else 0,
                "return_duration_display": return_slice["duration_display"] if return_slice else "",
                "total_duration_minutes": total_duration_minutes,
                "total_duration_display": format_duration(total_duration_minutes),
                "outbound_stops": outbound_stops,
                "return_stops": return_stops,
                "stops": max_stops,
                "stops_label": stops_label,
                "connecting_airports": all_connecting_airports,
                "connecting_summary": connecting_summary,
                "baggage_info": checked_bag,
                "cabin_baggage_info": cabin_bag,
                "cabin_class": cabin_class,
                "fare_info": fare_info,
                "bookable_seats": None,
                "expires_at": offer.get("expires_at"),
                "total_price": total_price,
                "base_price": base_price,
                "currency": currency,
                "price_display": format_price(total_price, currency),
                "is_round_trip": return_slice is not None,
                "return_summary": return_slice,
                "itineraries": parsed_slices,
                "raw_offer": offer,
            }
        )

    return parsed


def offers_to_dataframe(parsed_offers: List[Dict[str, Any]]) -> pd.DataFrame:
    """Convert parsed flight offer dicts into a Pandas DataFrame for filtering & analytics."""
    if not parsed_offers:
        return pd.DataFrame(
            columns=[
                "offer_id",
                "airline_code",
                "airline_name",
                "flight_number",
                "origin_code",
                "destination_code",
                "departure_time_display",
                "arrival_time_display",
                "departure_minutes_of_day",
                "outbound_duration_minutes",
                "total_duration_minutes",
                "total_duration_display",
                "stops",
                "stops_label",
                "flight_type",
                "total_price",
                "currency",
                "baggage_info",
                "cabin_class",
            ]
        )

    rows = []
    for item in parsed_offers:
        rows.append(
            {
                "offer_id": item["offer_id"],
                "airline_code": item["airline_code"],
                "airline_name": item["airline_name"],
                "flight_number": item["flight_number"],
                "origin_code": item["origin_code"],
                "destination_code": item["destination_code"],
                "departure_time_display": item["departure_time_display"],
                "arrival_time_display": item["arrival_time_display"],
                "departure_minutes_of_day": item["departure_minutes_of_day"],
                "outbound_duration_minutes": item["outbound_duration_minutes"],
                "total_duration_minutes": item["total_duration_minutes"],
                "total_duration_display": item["total_duration_display"],
                "stops": item["stops"],
                "stops_label": item["stops_label"],
                "flight_type": "Direct" if item["stops"] == 0 else "Connecting",
                "total_price": item["total_price"],
                "currency": item["currency"],
                "baggage_info": item["baggage_info"],
                "cabin_class": item["cabin_class"],
            }
        )
    return pd.DataFrame(rows)
