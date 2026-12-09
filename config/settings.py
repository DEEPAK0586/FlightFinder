"""Centralized configuration and constants for FlightFinder."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

from dotenv import dotenv_values, load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
load_dotenv(dotenv_path=ENV_PATH, override=False)


def _read_setting(key: str, default: str = "") -> str:
    """Read setting from .env (fresh) or OS environment, ignoring empty placeholders."""
    env_file_val = str((dotenv_values(ENV_PATH).get(key) or "")).strip()
    os_val = os.getenv(key, "").strip()
    return env_file_val or os_val or default


@dataclass(frozen=True)
class DuffelConfig:
    """Duffel API connection settings."""

    access_token: str
    base_url: str
    api_version: str
    timeout_seconds: int

    @property
    def is_configured(self) -> bool:
        return bool(self.access_token.strip())

    @property
    def is_test_environment(self) -> bool:
        token = self.access_token.strip()
        if token.startswith("duffel_live_"):
            return False
        return True

    @property
    def environment_label(self) -> str:
        return "TEST / SANDBOX" if self.is_test_environment else "PRODUCTION LIVE"


@dataclass(frozen=True)
class MySQLConfig:
    """MySQL database connection settings."""

    host: str
    port: int
    user: str
    password: str
    database: str


def get_duffel_config() -> DuffelConfig:
    """Load Duffel API configuration from environment variables."""
    timeout_raw = _read_setting("API_TIMEOUT_SECONDS", "20")
    try:
        timeout_seconds = max(5, int(timeout_raw))
    except ValueError:
        timeout_seconds = 20

    base_url = _read_setting("DUFFEL_BASE_URL", "https://api.duffel.com").rstrip("/")
    if not base_url:
        base_url = "https://api.duffel.com"

    api_version = _read_setting("DUFFEL_API_VERSION", "v2")

    return DuffelConfig(
        access_token=_read_setting("DUFFEL_ACCESS_TOKEN", ""),
        base_url=base_url,
        api_version=api_version,
        timeout_seconds=timeout_seconds,
    )


def get_mysql_config() -> MySQLConfig:
    """Load MySQL connection configuration from environment variables."""
    port_raw = _read_setting("MYSQL_PORT", "3306")
    try:
        port = int(port_raw)
    except ValueError:
        port = 3306

    return MySQLConfig(
        host=_read_setting("MYSQL_HOST", "localhost"),
        port=port,
        user=_read_setting("MYSQL_USER", "root"),
        password=_read_setting("MYSQL_PASSWORD", ""),
        database=_read_setting("MYSQL_DATABASE", "flightfinder_db"),
    )


DEFAULT_CURRENCY = os.getenv("DEFAULT_CURRENCY", "INR").strip().upper() or "INR"

SUPPORTED_CURRENCIES: Dict[str, str] = {
    "INR": "₹",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "AED": "AED ",
    "SGD": "S$",
    "AUD": "A$",
    "CAD": "C$",
    "JPY": "¥",
}

TRAVEL_CLASSES: Dict[str, str] = {
    "Economy": "economy",
    "Premium Economy": "premium_economy",
    "Business": "business",
    "First Class": "first",
}

MAX_PASSENGERS = 9

# Curated major domestic (India) and international airports for quick selection & offline autocomplete fallback.
POPULAR_AIRPORTS: List[Dict[str, str]] = [
    {"iata": "DEL", "city": "New Delhi", "name": "Indira Gandhi International Airport", "country": "India"},
    {"iata": "BOM", "city": "Mumbai", "name": "Chhatrapati Shivaji Maharaj International", "country": "India"},
    {"iata": "BLR", "city": "Bengaluru", "name": "Kempegowda International Airport", "country": "India"},
    {"iata": "MAA", "city": "Chennai", "name": "Chennai International Airport", "country": "India"},
    {"iata": "HYD", "city": "Hyderabad", "name": "Rajiv Gandhi International Airport", "country": "India"},
    {"iata": "CCU", "city": "Kolkata", "name": "Netaji Subhas Chandra Bose International", "country": "India"},
    {"iata": "COK", "city": "Kochi", "name": "Cochin International Airport", "country": "India"},
    {"iata": "GOI", "city": "Goa", "name": "Goa Dabolim International Airport", "country": "India"},
    {"iata": "AMD", "city": "Ahmedabad", "name": "Sardar Vallabhbhai Patel International", "country": "India"},
    {"iata": "PNQ", "city": "Pune", "name": "Pune Airport", "country": "India"},
    {"iata": "JAI", "city": "Jaipur", "name": "Jaipur International Airport", "country": "India"},
    {"iata": "DXB", "city": "Dubai", "name": "Dubai International Airport", "country": "UAE"},
    {"iata": "AUH", "city": "Abu Dhabi", "name": "Zayed International Airport", "country": "UAE"},
    {"iata": "DOH", "city": "Doha", "name": "Hamad International Airport", "country": "Qatar"},
    {"iata": "SIN", "city": "Singapore", "name": "Singapore Changi Airport", "country": "Singapore"},
    {"iata": "BKK", "city": "Bangkok", "name": "Suvarnabhumi Airport", "country": "Thailand"},
    {"iata": "KUL", "city": "Kuala Lumpur", "name": "Kuala Lumpur International Airport", "country": "Malaysia"},
    {"iata": "LHR", "city": "London", "name": "London Heathrow Airport", "country": "United Kingdom"},
    {"iata": "LGW", "city": "London", "name": "London Gatwick Airport", "country": "United Kingdom"},
    {"iata": "CDG", "city": "Paris", "name": "Charles de Gaulle Airport", "country": "France"},
    {"iata": "FRA", "city": "Frankfurt", "name": "Frankfurt Airport", "country": "Germany"},
    {"iata": "AMS", "city": "Amsterdam", "name": "Amsterdam Airport Schiphol", "country": "Netherlands"},
    {"iata": "ZRH", "city": "Zurich", "name": "Zurich Airport", "country": "Switzerland"},
    {"iata": "IST", "city": "Istanbul", "name": "Istanbul Airport", "country": "Turkey"},
    {"iata": "JFK", "city": "New York", "name": "John F. Kennedy International Airport", "country": "USA"},
    {"iata": "EWR", "city": "Newark", "name": "Newark Liberty International Airport", "country": "USA"},
    {"iata": "SFO", "city": "San Francisco", "name": "San Francisco International Airport", "country": "USA"},
    {"iata": "LAX", "city": "Los Angeles", "name": "Los Angeles International Airport", "country": "USA"},
    {"iata": "ORD", "city": "Chicago", "name": "O'Hare International Airport", "country": "USA"},
    {"iata": "YYZ", "city": "Toronto", "name": "Toronto Pearson International Airport", "country": "Canada"},
    {"iata": "NRT", "city": "Tokyo", "name": "Narita International Airport", "country": "Japan"},
    {"iata": "HND", "city": "Tokyo", "name": "Haneda Airport", "country": "Japan"},
    {"iata": "ICN", "city": "Seoul", "name": "Incheon International Airport", "country": "South Korea"},
    {"iata": "HKG", "city": "Hong Kong", "name": "Hong Kong International Airport", "country": "China"},
    {"iata": "SYD", "city": "Sydney", "name": "Sydney Kingsford Smith Airport", "country": "Australia"},
    {"iata": "MEL", "city": "Melbourne", "name": "Melbourne Airport", "country": "Australia"},
]

AIRPORT_CITY_MAP: Dict[str, str] = {item["iata"]: item["city"] for item in POPULAR_AIRPORTS}
