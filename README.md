# Live Fund iNAV Dashboard

This project is a FastAPI-based web application that provides live Indicative Net Asset Values (iNAV) for various mutual funds, portfolio intersection analysis, and scraping utilities for grabbing fund data.

## Prerequisites

1. **Python 3.9+**
2. **PostgreSQL** database running

## Installation

1. **Clone the repository.**
2. **Install the dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
   *Note: If you use the playwright or selenium features, you may also need to run `playwright install` to install browser binaries.*

## Configuration

The application uses environment variables for database connections. You can create a `.env` file in the root directory or export them in your shell:

- `DB_HOST` (default: `localhost`)
- `DB_PORT` (default: `5432`)
- `DB_USER` (default: `postgres`)
- `DB_PASS` (default: `sanjay`)
- `DB_NAME` (default: `postgres`)

## Database Setup

Before using the application or the dashboard, you need to set up the database schema.

1. Ensure your PostgreSQL database is running and matches the credentials in your `.env`.
2. Start the FastAPI server (see below).
3. Send a POST request to the `/admin/reload-schema` endpoint to automatically create the required tables. You can use curl, Postman, or the built-in swagger UI (if enabled).

```bash
curl -X POST http://127.0.0.1:8000/admin/reload-schema
```

Alternatively, you could manually run `psql -d <db_name> -f db_schema.sql`.

## Running the Application

To run the live dashboard API locally, start the Uvicorn server with the reload flag for development:

```bash
uvicorn dashboard:app --reload
```

The application will be accessible at:
- Frontend: [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
- API Endpoints: [http://127.0.0.1:8000/api/...](http://127.0.0.1:8000/api/...)

## API Endpoints

- **GET `/api/funds`**: List all available mutual funds (sourced from DB if available, else static fallback).
- **GET `/api/funds/search?q=<query>`**: Search for specific funds by name or AMC.
- **GET `/api/nav/{fund_id}`**: Get the live iNAV with the full portfolio breakdown, live stock prices (from Yahoo Finance / Live Quotes), and expense ratios.
- **GET `/api/overlap?funds=<id1>,<id2>`**: Calculate and return the portfolio overlap between multiple funds (comma-separated IDs).
- **POST `/admin/reload`**: Trigger the scraper to re-fetch holdings for specified funds (or all if none are provided). This takes a JSON body `[]` of strings.
- **POST `/admin/reload-schema`**: Idempotent endpoint to apply `db_schema.sql` to your connected database.
- **GET `/api/scrape-log`**: Retrieve recent database audits and scraper logs.

## Project Structure (Key Files)

- `dashboard.py`: The FastAPI application, API routers, and connection management.
- `db_schema.sql`: The database schema definition.
- `live_nav.py`: The logic for calculating the live Net Asset Value using the fund holdings.
- `amfi_scraper.py`, `groww_scraper.py`, `playwright_scrape.py` etc.: Utilities for scraping fund portfolios from AMFI, Groww, and other sources.
- `requirements.txt`: Python dependencies.
- `static/`: Frontend static files (HTML, CSS, JS).
- `web/`: NextJS/React frontend assets (optional, depending on setup).
