"""
==============================================================================
  Market Ingestion & Analytics Engine
  ─────────────────────────────────────────────────────────────────────────
  Author  : Senior Quantitative Developer & ML Engineer
  Version : 1.0.0
  Date    : 2026-02-27

  Components
  ──────────
  1. StorageManager   – asyncpg connection pool + TimescaleDB hypertable mgmt
  2. iNAV Engine      – Live price fetch via yfinance, NAV computation
  3. Sentiment Engine – RSS/Mock news feed + VADER compound scoring
  4. RL Data Export   – get_rl_state() with price/iNAV/sentiment + RSI
  5. Orchestrator     – asyncio event loop, graceful shutdown, console summary
==============================================================================
"""

from __future__ import annotations

import asyncio
import logging
import signal
import sys
from datetime import datetime, timezone
from typing import Dict, List, Optional

import asyncpg
import feedparser
import numpy as np
import pandas as pd
import yfinance as yf
from tabulate import tabulate
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

# ──────────────────────────────────────────────────────────────────────────────
#  Logging Configuration
# ──────────────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  [%(levelname)s]  %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("market_engine.log", mode="a"),
    ],
)
logger = logging.getLogger("MarketEngine")

# ──────────────────────────────────────────────────────────────────────────────
#  Constants & Configuration
# ──────────────────────────────────────────────────────────────────────────────
DB_CONFIG: Dict[str, str | int] = {
    "host": "localhost",
    "port": 5432,
    "user": "postgres",
    "password": os.getenv("DB_PASS", "sanjay"),
    "database": "postgres",
}

# Mutual Fund Portfolio: ticker → units held
PORTFOLIO: Dict[str, float] = {
    "RELIANCE.NS": 1500,
    "TCS.NS": 800,
    "INFY.NS": 600,
    "HDFCBANK.NS": 1200,
    "WIPRO.NS": 1000,
}

TOTAL_FUND_UNITS: float = 50_000.0   # Outstanding NAV units issued by the fund
CASH_HOLDING: float = 500_000.0      # Cash component of the fund (INR)
FETCH_INTERVAL_SECONDS: int = 60     # Price + sentiment refresh interval

# RSS feeds used for news sentiment (uses Google News RSS – no API key needed)
RSS_FEED_TEMPLATE = "https://news.google.com/rss/search?q={query}+stock&hl=en-IN&gl=IN&ceid=IN:en"

# ──────────────────────────────────────────────────────────────────────────────
#  1. StorageManager
# ──────────────────────────────────────────────────────────────────────────────
class StorageManager:
    """
    Manages a high-throughput asyncpg connection pool to TimescaleDB.

    Responsibilities
    ────────────────
    • Create the ``stock_data`` hypertable if it does not already exist.
    • Provide a non-blocking ``insert_row()`` coroutine for telemetry ingestion.
    • Provide ``query_dataframe()`` for analytical RL-state queries.
    """

    def __init__(self) -> None:
        self.pool: Optional[asyncpg.Pool] = None

    async def init(self) -> None:
        """Open the connection pool and provision the schema."""
        logger.info("Connecting to TimescaleDB at %s:%s …", DB_CONFIG["host"], DB_CONFIG["port"])
        self.pool = await asyncpg.create_pool(
            host=DB_CONFIG["host"],
            port=DB_CONFIG["port"],
            user=DB_CONFIG["user"],
            password=DB_CONFIG["password"],
            database=DB_CONFIG["database"],
            min_size=2,
            max_size=10,
        )
        await self._ensure_hypertable()
        logger.info("TimescaleDB ready — hypertable 'stock_data' provisioned.")

    async def _ensure_hypertable(self) -> None:
        """Create the stock_data table and convert it to a TimescaleDB hypertable."""
        ddl_table = """
        CREATE TABLE IF NOT EXISTS stock_data (
            time             TIMESTAMPTZ     NOT NULL,
            symbol           TEXT            NOT NULL,
            price            DOUBLE PRECISION,
            inav             DOUBLE PRECISION,
            sentiment_score  DOUBLE PRECISION,
            social_hype      TEXT
        );
        """
        async with self.pool.acquire() as conn:
            await conn.execute(ddl_table)
            try:
                # Use positional args for broadest TimescaleDB version compatibility
                await conn.execute(
                    "SELECT create_hypertable('stock_data', 'time', if_not_exists => TRUE);"
                )
                logger.info("Hypertable 'stock_data' is active on TimescaleDB.")
            except asyncpg.exceptions.UndefinedFunctionError:
                logger.warning(
                    "TimescaleDB extension not found. Running as plain PostgreSQL — "
                    "data will still be stored correctly."
                )
            except Exception as e:
                if "already a hypertable" in str(e).lower():
                    logger.info("Hypertable 'stock_data' already exists — skipping creation.")
                else:
                    logger.warning("create_hypertable skipped: %s", e)

    async def insert_row(
        self,
        *,
        ts: datetime,
        symbol: str,
        price: float,
        inav: float,
        sentiment_score: float,
        social_hype: str,
    ) -> None:
        """Non-blocking insert of a single telemetry row."""
        sql = """
        INSERT INTO stock_data (time, symbol, price, inav, sentiment_score, social_hype)
        VALUES ($1, $2, $3, $4, $5, $6)
        """
        async with self.pool.acquire() as conn:
            await conn.execute(sql, ts, symbol, price, inav, sentiment_score, social_hype)

    async def query_dataframe(self, sql: str, *args) -> pd.DataFrame:
        """Execute a SELECT query and return results as a Pandas DataFrame."""
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(sql, *args)
        if not rows:
            return pd.DataFrame()
        return pd.DataFrame(rows, columns=list(rows[0].keys()))

    async def close(self) -> None:
        """Gracefully close the connection pool."""
        if self.pool:
            await self.pool.close()
            logger.info("DB connection pool closed.")


# ──────────────────────────────────────────────────────────────────────────────
#  2. iNAV Engine
# ──────────────────────────────────────────────────────────────────────────────
class INAVEngine:
    """
    Computes the Indicative Net Asset Value (iNAV) of the mutual fund.

    Formula
    ───────
        iNAV = (Σ(price_i × units_i) + Cash) / Total Fund Units

    Uses ``yfinance`` to fetch live market prices for each portfolio ticker.
    """

    def __init__(self, portfolio: Dict[str, float], cash: float, total_units: float) -> None:
        self.portfolio = portfolio          # {ticker: units_held}
        self.cash = cash                    # Cash component in base currency
        self.total_units = total_units      # Outstanding NAV units
        self._last_prices: Dict[str, float] = {}

    def fetch_prices(self) -> Dict[str, float]:
        """
        Fetch the latest 1-day price for each ticker via yfinance.
        Falls back to the last known price on failure.
        """
        tickers = list(self.portfolio.keys())
        prices: Dict[str, float] = {}
        try:
            data = yf.download(
                tickers=" ".join(tickers),
                period="1d",
                interval="1m",
                progress=False,
                auto_adjust=True,
            )
            close = data["Close"] if "Close" in data else data
            latest = close.iloc[-1]
            for ticker in tickers:
                try:
                    val = float(latest[ticker])
                    if not np.isnan(val):
                        prices[ticker] = val
                    else:
                        raise ValueError("NaN price")
                except Exception:
                    fallback = self._last_prices.get(ticker, 0.0)
                    logger.warning("Price unavailable for %s; using last known: %.2f", ticker, fallback)
                    prices[ticker] = fallback
        except Exception as exc:
            logger.error("yfinance download failed: %s", exc)
            # Return last known prices or zeros
            prices = {t: self._last_prices.get(t, 0.0) for t in tickers}

        self._last_prices = prices
        return prices

    def compute_inav(self, prices: Dict[str, float]) -> float:
        """Compute iNAV from live prices."""
        equity_value = sum(prices.get(t, 0.0) * units for t, units in self.portfolio.items())
        return (equity_value + self.cash) / self.total_units


# ──────────────────────────────────────────────────────────────────────────────
#  3. Sentiment Engine
# ──────────────────────────────────────────────────────────────────────────────
class SentimentEngine:
    """
    Aggregates news headlines for portfolio tickers and produces a VADER
    compound sentiment score in the range [-1.0, +1.0].

    Data Source
    ───────────
    Primary  : Google News RSS (no API key required)
    Fallback : Mock headlines injected when the feed is unreachable
    """

    _MOCK_HEADLINES: Dict[str, List[str]] = {
        "RELIANCE.NS": [
            "Reliance Industries posts record quarterly profit, shares surge",
            "RIL expands green energy portfolio with new solar investment",
            "Reliance Jio subscribers cross 500 million milestone",
        ],
        "TCS.NS": [
            "TCS wins $200M digital transformation deal with European bank",
            "TCS Q3 revenue beats analyst estimates; margin guidance raised",
            "Tata Consultancy Services launches AI centre of excellence",
        ],
        "INFY.NS": [
            "Infosys raises FY26 revenue guidance on strong deal wins",
            "Infosys partners with Microsoft Azure for cloud migration services",
            "Infosys faces headwinds from wage hike cycle, analysts say",
        ],
        "HDFCBANK.NS": [
            "HDFC Bank NIM expansion signals strong credit cycle ahead",
            "HDFC Bank digital transactions cross 10 billion mark in FY26",
            "HDFC Bank subsidiary merger synergies ahead of schedule",
        ],
        "WIPRO.NS": [
            "Wipro wins multi-year IT outsourcing contract worth $150M",
            "Wipro restructures business units to improve operational efficiency",
            "Wipro margins under pressure amid elevated attrition rates",
        ],
    }

    def __init__(self) -> None:
        self.analyzer = SentimentIntensityAnalyzer()

    def _fetch_rss_headlines(self, ticker: str) -> List[str]:
        """Attempt Google News RSS; return empty list on failure."""
        query = ticker.replace(".NS", "").replace(".BSE", "")
        url = RSS_FEED_TEMPLATE.format(query=query)
        headlines: List[str] = []
        try:
            feed = feedparser.parse(url)
            headlines = [entry.title for entry in feed.entries[:5]]
        except Exception as exc:
            logger.debug("RSS fetch failed for %s: %s", ticker, exc)
        return headlines

    def get_sentiment(self, ticker: str) -> tuple[float, str]:
        """
        Returns:
            (compound_score, hype_label)
            compound_score ∈ [-1.0, +1.0]
            hype_label     ∈ {'BULLISH', 'BEARISH', 'NEUTRAL'}
        """
        headlines = self._fetch_rss_headlines(ticker)

        if not headlines:
            logger.debug("Using mock headlines for %s.", ticker)
            headlines = self._MOCK_HEADLINES.get(ticker, ["No news available"])

        scores = [self.analyzer.polarity_scores(h)["compound"] for h in headlines]
        compound = float(np.mean(scores)) if scores else 0.0

        if compound >= 0.05:
            hype = "BULLISH"
        elif compound <= -0.05:
            hype = "BEARISH"
        else:
            hype = "NEUTRAL"

        return compound, hype


# ──────────────────────────────────────────────────────────────────────────────
#  4. RL-Ready Data Export
# ──────────────────────────────────────────────────────────────────────────────
def _compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """
    Compute the Relative Strength Index (RSI) for a price series.

    RSI = 100 − (100 / (1 + RS))
    RS  = Avg Gain / Avg Loss  over `period` bars
    """
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)

    avg_gain = gain.ewm(com=period - 1, min_periods=period).mean()
    avg_loss = loss.ewm(com=period - 1, min_periods=period).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi.fillna(50.0)   # Default RSI = 50 (neutral) when insufficient data


async def get_rl_state(
    storage: StorageManager,
    ticker: str,
    lookback_minutes: int = 60,
) -> pd.DataFrame:
    """
    Query the last `lookback_minutes` of data for `ticker` from TimescaleDB
    and return a Pandas DataFrame enriched with technical features.

    Columns Returned
    ────────────────
    time             : UTC timestamp
    symbol           : ticker string
    price            : last traded price (INR)
    inav             : fund iNAV at that timestamp
    sentiment_score  : VADER compound score
    social_hype      : text label (BULLISH/BEARISH/NEUTRAL)
    rsi              : RSI(14) computed on price series
    price_return     : log return: ln(p_t / p_{t-1})
    sentiment_ma5    : 5-period rolling mean of sentiment_score
    """
    sql = """
    SELECT time, symbol, price, inav, sentiment_score, social_hype
    FROM   stock_data
    WHERE  symbol = $1
      AND  time   >= NOW() - ($2 || ' minutes')::INTERVAL
    ORDER  BY time ASC
    """
    df = await storage.query_dataframe(sql, ticker, str(lookback_minutes))

    if df.empty:
        logger.warning("No RL state data found for %s in the last %d minutes.", ticker, lookback_minutes)
        return df

    df["time"] = pd.to_datetime(df["time"], utc=True)
    df = df.sort_values("time").reset_index(drop=True)

    # Technical indicators
    df["rsi"] = _compute_rsi(df["price"])
    df["price_return"] = np.log(df["price"] / df["price"].shift(1)).fillna(0.0)
    df["sentiment_ma5"] = df["sentiment_score"].rolling(window=5, min_periods=1).mean()

    return df


# ──────────────────────────────────────────────────────────────────────────────
#  5. Real-Time Console Summary
# ──────────────────────────────────────────────────────────────────────────────
def print_summary(
    prices: Dict[str, float],
    inav: float,
    sentiments: Dict[str, tuple[float, str]],
    iteration: int,
) -> None:
    """Print a rich console table of live market state."""
    rows = []
    for ticker, price in prices.items():
        score, hype = sentiments.get(ticker, (0.0, "NEUTRAL"))
        rows.append([ticker, f"₹{price:,.2f}", f"{score:+.4f}", hype])

    print("\n" + "═" * 70)
    print(f"  📊  MARKET ENGINE  |  Cycle #{iteration}  |  {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print("═" * 70)
    print(tabulate(
        rows,
        headers=["Ticker", "Live Price", "Sentiment", "Hype"],
        tablefmt="rounded_outline",
        colalign=("left", "right", "right", "center"),
    ))
    print(f"\n  💰  Fund iNAV  :  ₹{inav:,.4f}  per unit  (Total Units: {TOTAL_FUND_UNITS:,.0f})")
    print("═" * 70 + "\n")


# ──────────────────────────────────────────────────────────────────────────────
#  6. Async Tasks
# ──────────────────────────────────────────────────────────────────────────────
async def ingestion_loop(
    storage: StorageManager,
    inav_engine: INAVEngine,
    sentiment_engine: SentimentEngine,
    stop_event: asyncio.Event,
) -> None:
    """
    Main ingestion loop — runs every FETCH_INTERVAL_SECONDS seconds.

    Steps per cycle:
    1. Fetch live prices (yfinance)           — sync, run in thread pool
    2. Fetch sentiment per ticker             — async-friendly via executor
    3. Compute iNAV
    4. Persist each ticker row to TimescaleDB — concurrent inserts
    5. Print console summary
    """
    iteration = 0
    loop = asyncio.get_running_loop()

    while not stop_event.is_set():
        iteration += 1
        ts = datetime.now(timezone.utc)
        logger.info("=== Ingestion cycle #%d starting ===", iteration)

        try:
            # ── Price fetch (blocking IO → run in thread pool)
            prices: Dict[str, float] = await loop.run_in_executor(
                None, inav_engine.fetch_prices
            )

            # ── Sentiment fetch (one per ticker, run concurrently in executor)
            sentiment_tasks = {
                ticker: loop.run_in_executor(None, sentiment_engine.get_sentiment, ticker)
                for ticker in prices
            }
            sentiment_results = await asyncio.gather(*sentiment_tasks.values(), return_exceptions=True)
            sentiments: Dict[str, tuple[float, str]] = {}
            for ticker, result in zip(sentiment_tasks.keys(), sentiment_results):
                if isinstance(result, Exception):
                    logger.error("Sentiment error for %s: %s", ticker, result)
                    sentiments[ticker] = (0.0, "NEUTRAL")
                else:
                    sentiments[ticker] = result  # type: ignore[assignment]

            # ── Compute iNAV
            inav = inav_engine.compute_inav(prices)

            # ── Persist all rows concurrently
            insert_coros = [
                storage.insert_row(
                    ts=ts,
                    symbol=ticker,
                    price=price,
                    inav=inav,
                    sentiment_score=sentiments[ticker][0],
                    social_hype=sentiments[ticker][1],
                )
                for ticker, price in prices.items()
            ]
            await asyncio.gather(*insert_coros)
            logger.info("Persisted %d rows to TimescaleDB (iNAV=₹%.4f).", len(insert_coros), inav)

            # ── Console summary
            print_summary(prices, inav, sentiments, iteration)

            # ── Optional: display RL state for first ticker every 5 cycles
            if iteration % 5 == 0:
                ticker_sample = list(PORTFOLIO.keys())[0]
                logger.info("Fetching RL state for %s …", ticker_sample)
                rl_df = await get_rl_state(storage, ticker_sample, lookback_minutes=60)
                if not rl_df.empty:
                    print(f"\n  🤖  RL State Sample — {ticker_sample}  (last {len(rl_df)} rows)")
                    print(rl_df[["time", "price", "inav", "sentiment_score", "rsi"]].tail(5).to_string(index=False))
                    print()

        except Exception as exc:
            logger.error("Ingestion cycle #%d failed: %s", iteration, exc, exc_info=True)

        # ── Wait for next cycle (interruptible)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=FETCH_INTERVAL_SECONDS)
        except asyncio.TimeoutError:
            pass   # Normal timeout → proceed to next cycle


# ──────────────────────────────────────────────────────────────────────────────
#  7. Entry Point
# ──────────────────────────────────────────────────────────────────────────────
async def main() -> None:
    """
    Bootstrap all components, attach OS signal handlers for graceful shutdown,
    then run the ingestion loop until SIGINT / SIGTERM is received.
    """
    stop_event = asyncio.Event()

    # ── Signal handlers (Linux / macOS)
    def _shutdown(sig_name: str) -> None:
        logger.info("Received %s — initiating graceful shutdown …", sig_name)
        stop_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _shutdown, sig.name)
        except NotImplementedError:
            # Windows does not support add_signal_handler for all signals
            pass

    # ── Component initialization
    storage = StorageManager()
    inav_engine = INAVEngine(PORTFOLIO, CASH_HOLDING, TOTAL_FUND_UNITS)
    sentiment_engine = SentimentEngine()

    try:
        await storage.init()

        print("\n" + "═" * 70)
        print("  🚀  Market Ingestion & Analytics Engine  —  STARTED")
        print(f"  Portfolio : {', '.join(PORTFOLIO.keys())}")
        print(f"  Fund Units: {TOTAL_FUND_UNITS:,.0f}   |   Cash: ₹{CASH_HOLDING:,.0f}")
        print(f"  Refresh   : every {FETCH_INTERVAL_SECONDS}s")
        print("  Press Ctrl+C to stop gracefully.")
        print("═" * 70 + "\n")

        await ingestion_loop(storage, inav_engine, sentiment_engine, stop_event)

    except KeyboardInterrupt:
        logger.info("KeyboardInterrupt caught — shutting down.")
        stop_event.set()
    except Exception as exc:
        logger.critical("Fatal error during startup: %s", exc, exc_info=True)
    finally:
        await storage.close()
        logger.info("Market Engine stopped. Goodbye.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass  # Suppress traceback on Ctrl+C at the event loop level
