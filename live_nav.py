"""
live_nav.py
───────────
NavEngine — core logic for computing live intraday iNAV.

Formula (with expense ratio accrual)
──────────────────────────────────────
    iNAV = official_nav × (1 + portfolio_daily_return) − daily_expense_drag

    portfolio_daily_return = Σ (weightᵢ × daily_returnᵢ)
    daily_returnᵢ          = (live_priceᵢ − prev_closeᵢ) / prev_closeᵢ
    daily_expense_drag     = (expense_ratio_annual / 252) × official_nav

Data sources (priority order):
  1. fund_holdings table (DB — auto-updated by amfi_scraper.py)
  2. fund_universe.py    (static fallback if DB is unavailable)
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import yfinance as yf

logger = logging.getLogger("NavEngine")

# ── Price cache: {symbol: (prev_close, live_price, fetch_time)} ───────────────
_price_cache: Dict[str, Tuple[float, float, datetime]] = {}
CACHE_TTL_SECONDS = 25

# ── Official NAV cache: {fund_id: (nav, fetch_time)} ─────────────────────────
_nav_cache: Dict[str, Tuple[float, datetime]] = {}
NAV_CACHE_TTL = 300   # 5 minutes

# ── DB pool (injected by dashboard.py at startup) ──────────────────────────────
_db_pool = None

def set_db_pool(pool) -> None:
    """Called once by dashboard.py after DB connects."""
    global _db_pool
    _db_pool = pool


# ─────────────────────────────────────────────────────────────────────────────
#  Fund metadata & holdings — DB first, fund_universe fallback
# ─────────────────────────────────────────────────────────────────────────────
async def _get_fund_from_db(fund_id: str) -> Optional[Dict[str, Any]]:
    """Load fund metadata + all holdings from DB."""
    if _db_pool is None:
        return None
    try:
        async with _db_pool.acquire() as conn:
            meta = await conn.fetchrow(
                "SELECT * FROM fund_metadata WHERE fund_id = $1", fund_id
            )
            if not meta:
                return None
            holdings_rows = await conn.fetch(
                """
                SELECT symbol, isin, name, sector, weight, market_value_cr
                FROM   fund_holdings
                WHERE  fund_id = $1
                ORDER  BY weight DESC
                """,
                fund_id,
            )
            return {
                "id":             meta["fund_id"],
                "name":           meta["name"],
                "amc":            meta["amc"],
                "category":       meta["category"],
                "risk":           meta["risk"],
                "expense_ratio":  float(meta["expense_ratio"] or 0.0),
                "cash_pct":       float(meta["cash_pct"] or 0.0) / 100,
                "portfolio_date": meta["portfolio_date"],
                "holdings": [
                    {
                        "symbol":  r["symbol"],
                        "isin":    r["isin"],
                        "name":    r["name"],
                        "sector":  r["sector"],
                        "weight":  float(r["weight"]),
                    }
                    for r in holdings_rows
                ],
            }
    except Exception as exc:
        logger.warning("DB fund lookup failed for %s: %s", fund_id, exc)
        return None


def _get_fund_from_static(fund_id: str) -> Optional[Dict[str, Any]]:
    """Fallback to fund_universe.py static data."""
    try:
        from fund_universe import FUND_BY_ID
        f = FUND_BY_ID.get(fund_id)
        if not f:
            return None
        return {
            **f,
            "expense_ratio": f.get("expense_ratio", 0.0),
            "cash_pct":      f.get("cash_pct", 0.0) / 100,
        }
    except Exception as exc:
        logger.error("fund_universe import failed: %s", exc)
        return None


async def get_fund(fund_id: str) -> Optional[Dict[str, Any]]:
    """Get fund data: DB preferred, static fallback."""
    fund = await _get_fund_from_db(fund_id)
    if fund and fund["holdings"]:
        return fund
    logger.info("Falling back to static fund_universe for %s", fund_id)
    return _get_fund_from_static(fund_id)


# ─────────────────────────────────────────────────────────────────────────────
#  Fund list & search
# ─────────────────────────────────────────────────────────────────────────────
async def list_all_funds() -> List[Dict[str, Any]]:
    """Return summary list of all funds (DB preferred)."""
    if _db_pool:
        try:
            async with _db_pool.acquire() as conn:
                rows = await conn.fetch(
                    """
                    SELECT fm.fund_id as id, fm.name, fm.amc, fm.category, fm.risk,
                           fm.portfolio_date,
                           COUNT(fh.id) as holdings_count
                    FROM   fund_metadata fm
                    LEFT JOIN fund_holdings fh ON fh.fund_id = fm.fund_id
                    GROUP BY fm.fund_id, fm.name, fm.amc, fm.category, fm.risk, fm.portfolio_date
                    ORDER BY fm.name
                    """
                )
                if rows:
                    return [dict(r) for r in rows]
        except Exception as exc:
            logger.warning("DB fund list failed: %s", exc)

    # Fallback to static
    from fund_universe import FUNDS
    return [
        {
            "id": f["id"], "name": f["name"], "amc": f["amc"],
            "category": f["category"], "risk": f["risk"],
            "holdings_count": len(f["holdings"]),
            "portfolio_date": f["portfolio_date"],
        }
        for f in FUNDS
    ]


def search_funds(query: str) -> List[Dict[str, Any]]:
    """Case-insensitive search across static fund list (sync, used by /api/funds/search)."""
    from fund_universe import FUNDS
    q = query.strip().lower()
    if not q:
        return FUNDS
    return [
        f for f in FUNDS
        if q in f["name"].lower()
        or q in f["amc"].lower()
        or q in f["category"].lower()
        or q in f["id"].lower()
    ]


# ─────────────────────────────────────────────────────────────────────────────
#  Official NAV from mfapi.in
# ─────────────────────────────────────────────────────────────────────────────
async def get_official_nav(fund_id: str, scheme_code: Optional[str] = None) -> Optional[float]:
    """Fetch latest official NAV from mfapi.in (5-min cache)."""
    now = datetime.now(timezone.utc)
    if fund_id in _nav_cache:
        nav, fetch_time = _nav_cache[fund_id]
        if (now - fetch_time).total_seconds() < NAV_CACHE_TTL:
            return nav

    # Resolve scheme code from DB or static
    if not scheme_code:
        try:
            from fund_universe import FUND_BY_ID
            scheme_code = FUND_BY_ID.get(fund_id, {}).get("mfapi_code")
        except Exception:
            pass

    if not scheme_code:
        return None

    url = f"https://api.mfapi.in/mf/{scheme_code}"
    try:
        import aiohttp
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=8)) as resp:
                data = await resp.json(content_type=None)
                nav = float(data["data"][0]["nav"])
                _nav_cache[fund_id] = (nav, now)
                logger.info("Official NAV for %s: ₹%.4f", fund_id, nav)
                return nav
    except Exception as exc:
        logger.warning("NAV fetch failed for %s: %s", fund_id, exc)
        if fund_id in _nav_cache:
            return _nav_cache[fund_id][0]
        return None


# ─────────────────────────────────────────────────────────────────────────────
#  Live Prices (yfinance, 25-second cache)
# ─────────────────────────────────────────────────────────────────────────────
def _fetch_prices_sync(symbols: List[str]) -> Dict[str, Tuple[float, float]]:
    """
    Synchronous yfinance download → {symbol: (prev_close, live_price)}.
    Runs in thread pool executor so it doesn't block the event loop.
    """
    now = datetime.now(timezone.utc)
    result: Dict[str, Tuple[float, float]] = {}

    stale = [
        s for s in symbols
        if s not in _price_cache
        or (now - _price_cache[s][2]).total_seconds() > CACHE_TTL_SECONDS
    ]

    if stale:
        try:
            data = yf.download(
                " ".join(stale),
                period="2d",
                interval="1m",
                progress=False,
                auto_adjust=True,
                group_by="ticker",
            )
            for sym in stale:
                try:
                    close_series = data[sym]["Close"] if len(stale) > 1 else data["Close"]
                    close_series = close_series.dropna()
                    if len(close_series) < 2:
                        raise ValueError("Insufficient data")

                    live      = float(close_series.iloc[-1])
                    today     = close_series.index[-1].date()
                    prev_mask = close_series.index.date < today
                    prev_close = (
                        float(close_series[prev_mask].iloc[-1])
                        if prev_mask.any()
                        else float(close_series.iloc[-2])
                    )
                    _price_cache[sym] = (prev_close, live, now)
                except Exception as e:
                    logger.debug("Price parse error for %s: %s", sym, e)
        except Exception as e:
            logger.error("yfinance download error: %s", e)

    for sym in symbols:
        if sym in _price_cache:
            prev_close, live, _ = _price_cache[sym]
            result[sym] = (prev_close, live)

    return result


# ─────────────────────────────────────────────────────────────────────────────
#  Live iNAV Computation (with expense ratio)
# ─────────────────────────────────────────────────────────────────────────────
async def get_live_inav(fund_id: str) -> Dict[str, Any]:
    """
    Compute live intraday iNAV for a fund.

    Returns dict with:
        fund_id, fund_name, official_nav, live_inav,
        expense_ratio, daily_expense_drag,
        delta (₹), delta_pct (%), holdings (list with per-stock contribution)
    """
    fund = await get_fund(fund_id)
    if not fund:
        return {"error": f"Fund '{fund_id}' not found"}

    holdings      = fund["holdings"]
    expense_ratio = fund.get("expense_ratio", 0.0)   # Annual %, e.g. 0.63
    symbols       = [h["symbol"].strip() for h in holdings]

    # Fetch official NAV and live prices concurrently
    loop = asyncio.get_running_loop()
    official_nav_task = get_official_nav(fund_id)
    prices_task       = loop.run_in_executor(None, _fetch_prices_sync, symbols)

    official_nav, prices = await asyncio.gather(official_nav_task, prices_task)

    if not official_nav:
        official_nav = 100.0
        logger.warning("Using fallback NAV=100 for %s", fund_id)

    # ── Daily expense drag (accrued linearly over 252 trading days)
    daily_expense_drag = (expense_ratio / 100) / 252 * official_nav

    # ── Portfolio daily return across all holdings
    enriched_holdings = []
    port_return = 0.0

    for h in holdings:
        sym    = h["symbol"].strip()
        weight = h["weight"]
        price_tuple = prices.get(sym)

        if price_tuple:
            prev_close, live = price_tuple
        else:
            prev_close, live = None, None

        if prev_close and live and prev_close > 0:
            day_return = (live - prev_close) / prev_close
        else:
            day_return = 0.0
            live       = prev_close or 0.0
            prev_close = live

        port_return      += weight * day_return
        nav_contribution = official_nav * weight * day_return

        enriched_holdings.append({
            "symbol":           sym,
            "isin":             h.get("isin"),
            "name":             h.get("name", sym),
            "sector":           h.get("sector", ""),
            "weight":           round(weight * 100, 4),      # as %
            "prev_close":       round(prev_close or 0, 2),
            "live_price":       round(live or 0, 2),
            "day_return":       round(day_return * 100, 4),  # as %
            "nav_contribution": round(nav_contribution, 5),  # ₹ impact on NAV
        })

    # ── iNAV formula: equity return − daily expense accrual
    live_inav  = official_nav * (1 + port_return) - daily_expense_drag
    delta      = live_inav - official_nav
    delta_pct  = (delta / official_nav) * 100

    return {
        "fund_id":            fund_id,
        "fund_name":          fund["name"],
        "amc":                fund["amc"],
        "category":           fund["category"],
        "risk":               fund["risk"],
        "portfolio_date":     fund["portfolio_date"],
        "official_nav":       round(official_nav, 4),
        "live_inav":          round(live_inav, 4),
        "delta":              round(delta, 4),
        "delta_pct":          round(delta_pct, 4),
        "expense_ratio":      expense_ratio,
        "daily_expense_drag": round(daily_expense_drag, 6),
        "cash_pct":           fund.get("cash_pct", 0) * 100,
        "holdings_count":     len(enriched_holdings),
        "holdings":           sorted(enriched_holdings, key=lambda x: -x["weight"]),
        "updated_at":         datetime.now(timezone.utc).isoformat(),
    }


# ─────────────────────────────────────────────────────────────────────────────
#  Portfolio Overlap Calculation
# ─────────────────────────────────────────────────────────────────────────────
async def calculate_portfolio_overlap(fund_ids: List[str]) -> Dict[str, Any]:
    """
    Calculate the exact percentage of overlapping stock holdings across multiple funds.
    True overlap of a stock is the minimum weight it holds across all selected funds.
    """
    if len(fund_ids) < 2:
        return {"error": "Need at least 2 funds to calculate overlap"}

    funds_data = []
    for fid in fund_ids:
        f = await get_fund(fid)
        if not f:
            return {"error": f"Fund '{fid}' not found"}
        funds_data.append(f)

    # Build a map of symbol -> {fund_id: weight}
    symbol_weights: Dict[str, Dict[str, float]] = {}
    symbol_meta: Dict[str, Dict[str, str]] = {}
    
    for f in funds_data:
        fid = f["id"]
        for h in f["holdings"]:
            sym = h["symbol"]
            weight = h["weight"]
            
            if sym not in symbol_weights:
                symbol_weights[sym] = {}
                symbol_meta[sym] = {
                    "name": h.get("name", sym),
                    "sector": h.get("sector", ""),
                    "isin": h.get("isin", "")
                }
            symbol_weights[sym][fid] = weight

    # Calculate intersection
    overlapping_holdings = []
    total_overlap_pct = 0.0

    # For an overlap to exist, the stock MUST be present in ALL selected funds
    for sym, weights_by_fund in symbol_weights.items():
        if len(weights_by_fund) == len(fund_ids):
            # The true overlap is the minimum weight across all funds
            min_weight = min(weights_by_fund.values())
            total_overlap_pct += min_weight
            
            holding_detail = {
                "symbol": sym,
                "name": symbol_meta[sym]["name"],
                "sector": symbol_meta[sym]["sector"],
                "overlap_weight": round(min_weight * 100, 4),
                "fund_weights": {fid: round(w * 100, 4) for fid, w in weights_by_fund.items()}
            }
            overlapping_holdings.append(holding_detail)

    # Sort overlapping holdings by largest overlap first
    overlapping_holdings.sort(key=lambda x: -x["overlap_weight"])

    return {
        "fund_ids": fund_ids,
        "funds": [{"id": f["id"], "name": f["name"], "amc": f["amc"], "category": f["category"]} for f in funds_data],
        "total_overlap_pct": round(total_overlap_pct * 100, 2),
        "overlapping_holdings_count": len(overlapping_holdings),
        "overlapping_holdings": overlapping_holdings,
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
