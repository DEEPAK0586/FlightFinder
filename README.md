# FlightFinder — Real-Time Flight Search & Price Comparison System

FlightFinder is a full-stack Python web application built with **Streamlit**, the **Duffel Flights REST API (`v2`)**, **Pandas**, **NumPy**, **Plotly**, and **MySQL**. Users can search domestic and international flights in real time, verify live offer pricing, sort and filter itineraries, compare flights side by side, explore interactive price analytics, and persist search history & bookmarked flights in MySQL.

---

## Key Features

- **Real-Time Duffel REST API Integration**
  - Bearer token authentication (`Authorization: Bearer <DUFFEL_ACCESS_TOKEN>`) with `Duffel-Version: v2`.
  - Flight Offer Search (`POST /air/offer_requests?return_offers=true`) for one-way and round-trip journeys.
  - Airport & City Autocomplete Lookup (`GET /places/suggestions`) with local directory fallback.
  - Live Offer & Price Verification (`GET /air/offers/{id}`) via **Check Price**.
  - Clear UI badge distinguishing **TEST / SANDBOX** (`duffel_test_...`) from **PRODUCTION LIVE** (`duffel_live_...`) results.
- **Validated Flight Search Form**
  - Departure & destination city/airport selectors with one-click **Swap (`⇄`)** and custom 3-letter IATA support.
  - One-way / Round-trip toggle, date validation (blocks past dates and invalid return dates), passenger breakdown (`adult`, `child`, `infant_without_seat`), cabin class (`economy`, `premium_economy`, `business`, `first`), and currency display.
- **Sorting, Filtering & Flight Cards**
  - Sort by **Cheapest**, **Fastest**, **Earliest Departure**, and **Latest Departure**.
  - Filter by airline, price range slider, direct flights, 1-stop flights, and 2+ stop flights.
  - Expandable segment-by-segment itinerary breakdown with terminals, aircraft, layover durations, baggage allowance, and fare conditions.
- **Side-by-Side Flight Comparison**
  - Compare 2–4 flights across price, timings, total duration, stops, connecting airports, baggage, and fare conditions, with **Cheapest** and **Fastest** highlights.
- **Interactive Price Analytics (Plotly + Pandas + NumPy)**
  - KPI metrics (cheapest, most expensive, average price, minimum & average journey duration).
  - Airline-wise price comparison, price distribution histogram + box plot, direct vs. connecting comparison, and price-vs-duration scatter plot.
- **MySQL Persistence (`flightfinder_db`)**
  - Parameterized SQL queries storing `search_history` and `saved_flights`.
  - Filterable search history with **Re-run Search** and saved flight bookmarks.

---

## Technology Stack

- **Frontend:** Streamlit, Custom CSS (`assets/styles.css`), HTML components
- **Backend:** Python, Requests, REST APIs
- **Flight Data API:** Duffel Air API v2 (`/air/offer_requests`, `/air/offers/{id}`, `/places/suggestions`) with Bearer Token auth
- **Database:** MySQL 8.0 (`mysql-connector-python`)
- **Data & Analytics:** Pandas, NumPy, Plotly
- **Testing & Config:** Pytest, `python-dotenv`, Python virtual environment (`.venv`)

---

## Project Structure

```text
FlightFinder/
├── .streamlit/
│   └── config.toml           # Theme & sidebar navigation settings
├── app.py                    # Main Streamlit application & router
├── requirements.txt          # Python dependencies
├── .env                      # Local credentials (excluded from git)
├── .env.example              # Environment variable template
├── .gitignore
├── README.md
├── config/
│   └── settings.py           # Environment loaders, constants & airport directory
├── services/
│   ├── auth.py               # Duffel Bearer token authentication provider
│   ├── flight_api.py         # Duffel REST API client & input validation
│   └── flight_parser.py      # Duffel offer/slice parser & Pandas DataFrame builder
├── database/
│   ├── connection.py         # MySQL connection manager & schema bootstrapper
│   ├── schema.sql            # DDL for flightfinder_db
│   └── queries.py            # Parameterized CRUD queries
├── components/
│   ├── search_form.py        # Search form with swap, lookup & validation
│   ├── flight_card.py        # Flight offer card, details, price check & save
│   ├── filters.py            # Sorting & filtering panel
│   └── comparison.py         # Side-by-side comparison matrix
├── pages/
│   ├── analytics.py          # Plotly price & route analytics
│   ├── history.py            # MySQL search history & saved flights
│   └── about.py              # Architecture & environment info
├── assets/
│   └── styles.css            # White & light-blue UI theme
└── tests/
    ├── test_flightfinder.py  # Unit & integration tests
    └── test_streamlit_app.py # Headless Streamlit AppTest UI tests
```

---

## Installation & Setup

### 1. Create and Activate Virtual Environment

```powershell
cd FlightFinder
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Get a Duffel Test Access Token

1. Create a free developer account at [Duffel](https://app.duffel.com/).
2. Navigate to **Developers** → **Access Tokens** in the Duffel dashboard.
3. Generate a **Test** access token (starts with `duffel_test_`).

### 3. Configure `.env`

Copy `.env.example` to `.env` and add your Duffel token:

```env
DUFFEL_ACCESS_TOKEN=duffel_test_your_token_here
DUFFEL_BASE_URL=https://api.duffel.com
DUFFEL_API_VERSION=v2

DEFAULT_CURRENCY=INR
API_TIMEOUT_SECONDS=20

MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_mysql_password
MYSQL_DATABASE=flightfinder_db
```

### 4. MySQL Database Setup

FlightFinder automatically initializes `flightfinder_db` and its tables (`search_history`, `saved_flights`) on connection, or you can apply the schema manually:

```bash
mysql -u root -p < database/schema.sql
```

---

## Running the Application

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run app.py
```

---

## Running Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Test Mode Limitations

- Duffel **Test mode** (`duffel_test_...`) returns simulated flight offers (primarily **Duffel Airways** / test supplier fixtures) rather than live airline seat inventory.
- Test-mode bookings and prices do not charge real payment methods or issue live airline PNRs; switching to a `duffel_live_...` access token queries real-time airline availability.
