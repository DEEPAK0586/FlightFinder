"""MySQL connection management and schema initialization for FlightFinder."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator, Optional, Tuple

import mysql.connector
from mysql.connector import Error as MySQLConnectorError
from mysql.connector.connection import MySQLConnection

from config.settings import MySQLConfig, get_mysql_config


class DatabaseError(Exception):
    """Safe database error wrapper that avoids exposing sensitive credentials."""

    def __init__(self, user_message: str) -> None:
        super().__init__(user_message)
        self.user_message = user_message


_SCHEMA_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS search_history (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        origin_code CHAR(3) NOT NULL,
        origin_name VARCHAR(120) NULL,
        destination_code CHAR(3) NOT NULL,
        destination_name VARCHAR(120) NULL,
        trip_type ENUM('ONE_WAY', 'ROUND_TRIP') NOT NULL DEFAULT 'ONE_WAY',
        departure_date DATE NOT NULL,
        return_date DATE NULL,
        adults TINYINT UNSIGNED NOT NULL DEFAULT 1,
        children TINYINT UNSIGNED NOT NULL DEFAULT 0,
        infants TINYINT UNSIGNED NOT NULL DEFAULT 0,
        passenger_count TINYINT UNSIGNED NOT NULL DEFAULT 1,
        travel_class VARCHAR(32) NOT NULL DEFAULT 'ECONOMY',
        currency CHAR(3) NOT NULL DEFAULT 'INR',
        results_count INT UNSIGNED NOT NULL DEFAULT 0,
        min_price DECIMAL(12, 2) NULL,
        environment VARCHAR(32) NOT NULL DEFAULT 'TEST / SANDBOX',
        searched_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_search_route (origin_code, destination_code),
        INDEX idx_search_timestamp (searched_at DESC)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS saved_flights (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        offer_id VARCHAR(64) NOT NULL,
        origin_code CHAR(3) NOT NULL,
        destination_code CHAR(3) NOT NULL,
        departure_date DATE NOT NULL,
        return_date DATE NULL,
        trip_type ENUM('ONE_WAY', 'ROUND_TRIP') NOT NULL DEFAULT 'ONE_WAY',
        airline_code VARCHAR(8) NOT NULL,
        airline_name VARCHAR(120) NOT NULL,
        flight_number VARCHAR(32) NOT NULL,
        departure_time VARCHAR(32) NOT NULL,
        arrival_time VARCHAR(32) NOT NULL,
        duration_minutes INT UNSIGNED NOT NULL,
        duration_display VARCHAR(32) NOT NULL,
        stops TINYINT UNSIGNED NOT NULL DEFAULT 0,
        connecting_airports VARCHAR(120) NULL,
        baggage_info VARCHAR(120) NULL,
        fare_info VARCHAR(120) NULL,
        total_price DECIMAL(12, 2) NOT NULL,
        currency CHAR(3) NOT NULL DEFAULT 'INR',
        raw_offer_json JSON NULL,
        notes VARCHAR(255) NULL,
        saved_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_saved_route (origin_code, destination_code),
        INDEX idx_saved_at (saved_at DESC)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
)


def create_connection(
    config: Optional[MySQLConfig] = None,
    use_database: bool = True,
    timeout_seconds: int = 3,
) -> MySQLConnection:
    """Create a MySQL connection using configured environment variables."""
    cfg = config or get_mysql_config()
    kwargs = {
        "host": cfg.host,
        "port": cfg.port,
        "user": cfg.user,
        "password": cfg.password,
        "connection_timeout": timeout_seconds,
        "autocommit": False,
        "charset": "utf8mb4",
    }
    if use_database:
        kwargs["database"] = cfg.database

    try:
        return mysql.connector.connect(**kwargs)  # type: ignore[return-value]
    except MySQLConnectorError as exc:
        raise DatabaseError(
            "Could not connect to MySQL database. Verify MySQL is running and "
            "MYSQL_HOST / MYSQL_USER / MYSQL_PASSWORD in .env are correct."
        ) from exc


@contextmanager
def get_db_connection(
    config: Optional[MySQLConfig] = None,
    use_database: bool = True,
) -> Iterator[MySQLConnection]:
    """Context manager yielding a MySQL connection and ensuring clean close/rollback."""
    conn = create_connection(config=config, use_database=use_database)
    try:
        yield conn
    except MySQLConnectorError as exc:
        if conn.is_connected():
            conn.rollback()
        raise DatabaseError("A database operation failed.") from exc
    finally:
        if conn.is_connected():
            conn.close()


def ensure_schema(config: Optional[MySQLConfig] = None) -> None:
    """Create the flightfinder_db database and required tables if they do not exist."""
    cfg = config or get_mysql_config()

    # Validate database identifier to safe alphanumeric/underscore characters.
    db_name = cfg.database
    if not db_name.replace("_", "").isalnum():
        raise DatabaseError("Invalid database name configured.")

    with get_db_connection(config=cfg, use_database=False) as conn:
        cursor = conn.cursor()
        try:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            cursor.execute(f"USE `{db_name}`")
            for stmt in _SCHEMA_STATEMENTS:
                cursor.execute(stmt)
            conn.commit()
        finally:
            cursor.close()


def test_connection(config: Optional[MySQLConfig] = None) -> Tuple[bool, str]:
    """Verify MySQL connectivity and schema availability without raising."""
    cfg = config or get_mysql_config()
    try:
        with get_db_connection(config=cfg, use_database=False) as conn:
            cursor = conn.cursor()
            try:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            finally:
                cursor.close()
        ensure_schema(config=cfg)
        return True, f"Connected to MySQL ({cfg.database} on {cfg.host}:{cfg.port})"
    except DatabaseError as exc:
        return False, exc.user_message
