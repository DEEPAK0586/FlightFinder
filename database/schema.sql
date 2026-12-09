-- FlightFinder MySQL Database Schema
-- Database: flightfinder_db

CREATE DATABASE IF NOT EXISTS flightfinder_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE flightfinder_db;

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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
