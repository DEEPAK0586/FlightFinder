"""Parameterized SQL queries for search_history and saved_flights tables."""

from __future__ import annotations

import json
from datetime import date
from typing import Any, Dict, List, Optional

from config.settings import MySQLConfig
from database.connection import DatabaseError, ensure_schema, get_db_connection


def save_search_history(
    origin_code: str,
    origin_name: str,
    destination_code: str,
    destination_name: str,
    trip_type: str,
    departure_date: date,
    return_date: Optional[date],
    adults: int,
    children: int,
    infants: int,
    travel_class: str,
    currency: str,
    results_count: int,
    min_price: Optional[float],
    environment: str = "TEST / SANDBOX",
    config: Optional[MySQLConfig] = None,
) -> int:
    """Insert a flight search record into search_history and return the inserted ID."""
    ensure_schema(config=config)
    passenger_count = adults + children + infants

    sql = """
        INSERT INTO search_history (
            origin_code, origin_name, destination_code, destination_name,
            trip_type, departure_date, return_date,
            adults, children, infants, passenger_count,
            travel_class, currency, results_count, min_price, environment
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    params = (
        origin_code.strip().upper()[:3],
        (origin_name or "")[:120],
        destination_code.strip().upper()[:3],
        (destination_name or "")[:120],
        trip_type,
        departure_date,
        return_date,
        adults,
        children,
        infants,
        passenger_count,
        travel_class[:32],
        currency.strip().upper()[:3],
        results_count,
        min_price,
        environment[:32],
    )

    with get_db_connection(config=config) as conn:
        cursor = conn.cursor()
        try:
            cursor.execute(sql, params)
            conn.commit()
            return int(cursor.lastrowid)
        finally:
            cursor.close()


def get_search_history(
    limit: int = 50,
    origin_filter: str = "",
    destination_filter: str = "",
    config: Optional[MySQLConfig] = None,
) -> List[Dict[str, Any]]:
    """Fetch recent flight searches using parameterized filtering."""
    ensure_schema(config=config)

    conditions = ["1 = 1"]
    params: List[Any] = []

    if origin_filter.strip():
        conditions.append("origin_code = %s")
        params.append(origin_filter.strip().upper()[:3])
    if destination_filter.strip():
        conditions.append("destination_code = %s")
        params.append(destination_filter.strip().upper()[:3])

    where_clause = " AND ".join(conditions)
    sql = f"""
        SELECT
            id, origin_code, origin_name, destination_code, destination_name,
            trip_type, departure_date, return_date,
            adults, children, infants, passenger_count,
            travel_class, currency, results_count, min_price, environment, searched_at
        FROM search_history
        WHERE {where_clause}
        ORDER BY searched_at DESC, id DESC
        LIMIT %s
    """
    params.append(max(1, min(int(limit), 500)))

    with get_db_connection(config=config) as conn:
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(sql, tuple(params))
            return list(cursor.fetchall())
        finally:
            cursor.close()


def delete_search_history_entry(entry_id: int, config: Optional[MySQLConfig] = None) -> bool:
    """Delete a single search_history record by primary key."""
    ensure_schema(config=config)
    sql = "DELETE FROM search_history WHERE id = %s"
    with get_db_connection(config=config) as conn:
        cursor = conn.cursor()
        try:
            cursor.execute(sql, (int(entry_id),))
            conn.commit()
            return cursor.rowcount > 0
        finally:
            cursor.close()


def clear_search_history(config: Optional[MySQLConfig] = None) -> int:
    """Delete all records from search_history and return deleted row count."""
    ensure_schema(config=config)
    with get_db_connection(config=config) as conn:
        cursor = conn.cursor()
        try:
            cursor.execute("DELETE FROM search_history")
            conn.commit()
            return int(cursor.rowcount)
        finally:
            cursor.close()


def save_flight_offer(
    parsed_offer: Dict[str, Any],
    trip_type: str,
    departure_date: date,
    return_date: Optional[date] = None,
    notes: str = "",
    config: Optional[MySQLConfig] = None,
) -> int:
    """Persist a user-bookmarked flight offer in saved_flights."""
    ensure_schema(config=config)

    connecting = ", ".join(parsed_offer.get("connecting_airports") or [])[:120]
    raw_json = json.dumps(parsed_offer.get("raw_offer") or {})

    sql = """
        INSERT INTO saved_flights (
            offer_id, origin_code, destination_code, departure_date, return_date,
            trip_type, airline_code, airline_name, flight_number,
            departure_time, arrival_time, duration_minutes, duration_display,
            stops, connecting_airports, baggage_info, fare_info,
            total_price, currency, raw_offer_json, notes
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    params = (
        str(parsed_offer.get("offer_id", ""))[:64],
        str(parsed_offer.get("origin_code", ""))[:3],
        str(parsed_offer.get("destination_code", ""))[:3],
        departure_date,
        return_date,
        trip_type,
        str(parsed_offer.get("airline_code", ""))[:8],
        str(parsed_offer.get("airline_name", ""))[:120],
        str(parsed_offer.get("flight_number", ""))[:32],
        str(parsed_offer.get("departure_time_display", ""))[:32],
        str(parsed_offer.get("arrival_time_display", ""))[:32],
        int(parsed_offer.get("total_duration_minutes") or 0),
        str(parsed_offer.get("total_duration_display", ""))[:32],
        int(parsed_offer.get("stops") or 0),
        connecting or None,
        str(parsed_offer.get("baggage_info", ""))[:120] or None,
        str(parsed_offer.get("fare_info", ""))[:120] or None,
        float(parsed_offer.get("total_price") or 0.0),
        str(parsed_offer.get("currency", "INR"))[:3],
        raw_json,
        notes[:255] if notes else None,
    )

    with get_db_connection(config=config) as conn:
        cursor = conn.cursor()
        try:
            cursor.execute(sql, params)
            conn.commit()
            return int(cursor.lastrowid)
        finally:
            cursor.close()


def get_saved_flights(limit: int = 50, config: Optional[MySQLConfig] = None) -> List[Dict[str, Any]]:
    """Retrieve bookmarked flights ordered by most recently saved."""
    ensure_schema(config=config)
    sql = """
        SELECT
            id, offer_id, origin_code, destination_code, departure_date, return_date,
            trip_type, airline_code, airline_name, flight_number,
            departure_time, arrival_time, duration_minutes, duration_display,
            stops, connecting_airports, baggage_info, fare_info,
            total_price, currency, notes, saved_at
        FROM saved_flights
        ORDER BY saved_at DESC, id DESC
        LIMIT %s
    """
    with get_db_connection(config=config) as conn:
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(sql, (max(1, min(int(limit), 200)),))
            return list(cursor.fetchall())
        finally:
            cursor.close()


def delete_saved_flight(saved_id: int, config: Optional[MySQLConfig] = None) -> bool:
    """Remove a saved flight entry by ID."""
    ensure_schema(config=config)
    sql = "DELETE FROM saved_flights WHERE id = %s"
    with get_db_connection(config=config) as conn:
        cursor = conn.cursor()
        try:
            cursor.execute(sql, (int(saved_id),))
            conn.commit()
            return cursor.rowcount > 0
        finally:
            cursor.close()
