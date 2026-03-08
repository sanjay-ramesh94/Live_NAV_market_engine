"""
amfi_scraper.py
───────────────
Automated monthly portfolio holdings fetcher.

Priority chain per fund:
  1. AMFI Portfolio Disclosure page  (Playwright — most accurate)
  2. Direct AMC CSV/XLSX download    (requests + openpyxl)
  3. Moneycontrol holdings page      (Playwright fallback)

All results are upserted into the `fund_holdings` + `fund_metadata` tables.

Usage
─────
    # Standalone run (scrapes all funds):
    python amfi_scraper.py

    # From dashboard.py /admin/reload endpoint:
    await scrape_and_reload(db_pool, fund_ids=["ppfcf"])
"""

from __future__ import annotations

import asyncio
import logging
import time
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import asyncpg
import aiohttp
from bs4 import BeautifulSoup

# Gemini-based scraper (Source 0 — highest priority)
try:
    from gemini_scraper import scrape_fund_gemini  # noqa: F401
    _GEMINI_AVAILABLE = True
except ImportError:
    _GEMINI_AVAILABLE = False

logger = logging.getLogger("AMFIScraper")

# ── DB config (matches main.py) ───────────────────────────────────────────────
DB_CONFIG = {
    "host": "localhost", "port": 5432,
    "user": os.getenv("DB_USER", "postgres"), "password": os.getenv("DB_PASS", "sanjay"), "database": os.getenv("DB_NAME", "postgres"),
}

# ── Fund → source URLs ────────────────────────────────────────────────────────
# Moneycontrol URL slug maps to each fund's portfolio page
FUND_SOURCES: Dict[str, Dict[str, Any]] = {
    "ppfcf": {
        "mfapi_code":       "122639",
        "moneycontrol_url": "https://www.moneycontrol.com/mutual-funds/ppfas-mutual-fund/portfolio/MAFPPF01",
        "amc_csv_url":      None,   # PPFAS publishes XLSX — handled via Playwright
        "amfi_search_name": "Parag Parikh Flexi Cap",
        "expense_ratio":    0.63,
    },
    "mirae_largecap": {
        "mfapi_code":       "118834",
        "moneycontrol_url": "https://www.moneycontrol.com/mutual-funds/mirae-asset-mutual-fund/portfolio/MIRAE_LARGE",
        "amfi_search_name": "Mirae Asset Large Cap",
        "expense_ratio":    0.54,
    },
    "sbi_bluechip": {
        "mfapi_code":       "125497",
        "moneycontrol_url": "https://www.moneycontrol.com/mutual-funds/sbi-mutual-fund/portfolio/SBIBCF",
        "amfi_search_name": "SBI Blue Chip",
        "expense_ratio":    0.85,
    },
    "axis_bluechip": {
        "mfapi_code":       "125354",
        "moneycontrol_url": "https://www.moneycontrol.com/mutual-funds/axis-mutual-fund/portfolio/AXBCF",
        "amfi_search_name": "Axis Bluechip",
        "expense_ratio":    0.52,
    },
    "hdfc_top100": {
        "mfapi_code":       "100232",
        "moneycontrol_url": "https://www.moneycontrol.com/mutual-funds/hdfc-mutual-fund/portfolio/HT100F",
        "amfi_search_name": "HDFC Top 100",
        "expense_ratio":    0.90,
    },
    "uti_nifty50": {
        "mfapi_code":       "120716",
        "moneycontrol_url": "https://www.moneycontrol.com/mutual-funds/uti-mutual-fund/portfolio/UTINIF",
        "amfi_search_name": "UTI Nifty 50 Index",
        "expense_ratio":    0.18,
    },
    "dsp_midcap": {
        "mfapi_code":       "108000",
        "moneycontrol_url": "https://www.moneycontrol.com/mutual-funds/dsp-mutual-fund/portfolio/DSPMID",
        "amfi_search_name": "DSP Midcap",
        "expense_ratio":    0.78,
    },
    "kotak_smallcap": {
        "mfapi_code":       "120505",
        "moneycontrol_url": "https://www.moneycontrol.com/mutual-funds/kotak-mahindra-mutual-fund/portfolio/KOTSC",
        "amfi_search_name": "Kotak Small Cap",
        "expense_ratio":    0.48,
    },
}

# ── ISIN → NSE ticker mapping (cached after first lookup) ─────────────────────
_isin_cache: Dict[str, str] = {}


def isin_to_nse_symbol(isin: str, company_name: str) -> str:
    """
    Best-effort ISIN → yfinance ticker conversion.
    Priority: known ISIN map → regex clean name → fallback name.NS
    """
    # Known mappings for US-listed stocks held by Indian funds
    US_ISINS = {
        "US02079K3059": "GOOGL",
        "US30303M1027": "META",
        "US0231351067": "AMZN",
        "US5949181045": "MSFT",
    }
    if isin in US_ISINS:
        return US_ISINS[isin]

    # For Indian stocks, convert company name → ticker heuristic
    # (Screener.in or NSE ISIN lookup would be ideal; this is best-effort)
    name_map = {
        "hdfc bank": "HDFCBANK.NS",
        "icici bank": "ICICIBANK.NS",
        "reliance industries": "RELIANCE.NS",
        "infosys": "INFY.NS",
        "tata consultancy": "TCS.NS",
        "power grid": "POWERGRID.NS",
        "coal india": "COALINDIA.NS",
        "itc": "ITC.NS",
        "bajaj holdings": "BAJAJHLDNG.NS",
        "kotak mahindra bank": "KOTAKBANK.NS",
        "mahindra & mahindra": "M&M.NS",
        "mahindra mahindra": "M&M.NS",
        "axis bank": "AXISBANK.NS",
        "bharti airtel": "BHARTIARTL.NS",
        "maruti suzuki": "MARUTI.NS",
        "hcl technologies": "HCLTECH.NS",
        "dr. reddy": "DRREDDY.NS",
        "cipla": "CIPLA.NS",
        "zydus lifesciences": "ZYDUSLIFE.NS",
        "zydus wellness": "ZYDUSWELL.NS",
        "indian energy exchange": "IEX.NS",
        "balkrishna industries": "BALKRISIND.NS",
        "eid parry": "EIDPARRY.NS",
        "e.i.d. parry": "EIDPARRY.NS",
        "larsen & toubro": "LT.NS",
        "state bank": "SBIN.NS",
        "bajaj finance": "BAJFINANCE.NS",
        "bajaj finserv": "BAJAJFINSV.NS",
        "titan": "TITAN.NS",
        "asian paints": "ASIANPAINT.NS",
        "hindustan unilever": "HINDUNILVR.NS",
        "ntpc": "NTPC.NS",
        "sun pharmaceutical": "SUNPHARMA.NS",
        "tata motors": "TATAMOTORS.NS",
        "nestle": "NESTLEIND.NS",
        "wipro": "WIPRO.NS",
        "persistent systems": "PERSISTENT.NS",
        "pi industries": "PIIND.NS",
        "tata communications": "TATACOMM.NS",
        "aurobindo pharma": "AUROPHARMA.NS",
        "max healthcare": "MAXHEALTH.NS",
        "coforge": "COFORGE.NS",
        "godrej consumer": "GODREJCP.NS",
        "voltas": "VOLTAS.NS",
        "mphasis": "MPHASIS.NS",
        "trent": "TRENT.NS",
        "ltimindtree": "LTIM.NS",
        "crompton": "CROMPTON.NS",
        "aarti industries": "AARTIIND.NS",
        "sundaram finance": "SUNDARMFIN.NS",
        "tata elxsi": "TATAELXSI.NS",
        "astral": "ASTRAL.NS",
        "narayana hrudayalaya": "NH.NS",
        "central depository": "CDSL.NS",
        "multi commodity exchange": "MCX.NS",
        "icra": "ICRA.NS",
        "zomato": "ZOMATO.NS",
        "jio financial": "JIOFIN.NS",
        "bharat electronics": "BEL.NS",
        "indusind bank": "INDUSINDBK.NS",
        "tata steel": "TATASTEEL.NS",
        "hindalco": "HINDALCO.NS",
        "dlf": "DLF.NS",
        "punjab national bank": "PNB.NS",
        "hindustan aeronautics": "HAL.NS",
        "varun beverages": "VBL.NS",
        "grasim": "GRASIM.NS",
        "lic housing": "LICHSGFIN.NS",
        "bank of baroda": "BANKBARODA.NS",
        "jsw steel": "JSWSTEEL.NS",
        "indus towers": "INDUSTOWER.NS",
        "divi's laboratories": "DIVISLAB.NS",
        "idfc first bank": "IDFCFIRSTB.NS",
        "eicher motors": "EICHERMOT.NS",
        "vedanta": "VEDL.NS",
        "lupin": "LUPIN.NS",
        "nmdc": "NMDC.NS",
        "hindustan petroleum": "HINDPETRO.NS",
        "shriram finance": "SHRIRAMFIN.NS",
        "tata consumer": "TATACONSUM.NS",
        "bandhan bank": "BANDHANBNK.NS",
        "biocon": "BIOCON.NS",
        "great eastern shipping": "GESHIP.NS",
        "maharashtra scooters": "MAHSCOOTER.NS",
        "nesco": "NESCO.NS",
        "swaraj engines": "SWARAJENG.NS",
        "cie automotive": "CIEINDIA.NS",
        "kansai nerolac": "KANSAINER.NS",
        "dmart": "DMART.NS",
        "avenue supermarts": "DMART.NS",
        "pidilite": "PIDILITIND.NS",
        "grindwell norton": "GRINDWELL.NS",
        "ratnamani metals": "RATNAMANI.NS",
        "fine organic": "FINEORG.NS",
        "neogen chemicals": "NEOGEN.NS",
        "kpr mill": "KPRMILL.NS",
        "safari industries": "SAFARI.NS",
        "mazagon dock": "MAZDOCK.NS",
        "aptus value": "APTUS.NS",
        "uti amc": "UTIAMC.NS",
        "jk cement": "JKCEMENT.NS",
        "kfin technologies": "KFINTECH.NS",
        "campus activewear": "CAMPUS.NS",
        "motilal oswal": "MOTILALOFS.NS",
        "coal india": "COALINDIA.NS",
    }
    nm = company_name.lower().strip()
    for key, ticker in name_map.items():
        if key in nm:
            return ticker
    # Fallback: uppercase + strip special chars + .NS
    cleaned = re.sub(r"[^a-zA-Z0-9]", "", company_name.split("(")[0]).upper()
    return cleaned + ".NS"


# ── Source 1: Moneycontrol holdings scraper ───────────────────────────────────
async def scrape_moneycontrol(fund_id: str, url: str) -> List[Dict[str, Any]]:
    """
    Scrape Moneycontrol portfolio page using aiohttp + BeautifulSoup.
    Moneycontrol's portfolio table is mostly server-side rendered.
    Returns list of {symbol, isin, name, sector, weight, market_value_cr}
    """
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-IN,en;q=0.9",
        "Referer": "https://www.moneycontrol.com/",
    }
    holdings = []
    try:
        async with aiohttp.ClientSession(headers=headers) as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                if resp.status != 200:
                    logger.warning("Moneycontrol returned %d for %s", resp.status, fund_id)
                    return []
                html = await resp.text()

        soup = BeautifulSoup(html, "html.parser")

        # Moneycontrol portfolio table has class "mctable1" or similar
        tables = soup.find_all("table")
        for table in tables:
            rows = table.find_all("tr")
            if len(rows) < 3:
                continue
            header = [th.get_text(strip=True).lower() for th in rows[0].find_all(["th", "td"])]
            if not any("stock" in h or "company" in h or "name" in h for h in header):
                continue

            for row in rows[1:]:
                cells = [td.get_text(strip=True) for td in row.find_all("td")]
                if len(cells) < 3:
                    continue
                try:
                    name = cells[0]
                    sector = cells[1] if len(cells) > 1 else ""
                    weight_str = cells[-1] if "%" in cells[-1] else cells[-2]
                    weight = float(re.sub(r"[^0-9.]", "", weight_str)) / 100
                    symbol = isin_to_nse_symbol("", name)
                    holdings.append({
                        "symbol": symbol, "isin": None, "name": name,
                        "sector": sector, "weight": weight, "market_value_cr": None,
                    })
                except (ValueError, IndexError):
                    continue

        logger.info("Moneycontrol scrape for %s: %d holdings", fund_id, len(holdings))
    except Exception as exc:
        logger.error("Moneycontrol scrape failed for %s: %s", fund_id, exc)

    return holdings


# ── Source 2: Playwright AMFI + AMC scraper (async) ───────────────────────────
async def scrape_with_playwright(fund_id: str, url: str) -> List[Dict[str, Any]]:
    """
    Use Playwright headless browser for JS-rendered portfolio pages.
    Falls back gracefully if playwright is not installed.
    """
    holdings = []
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        logger.warning("Playwright not installed. Run: pip install playwright && playwright install chromium")
        return holdings

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            await page.set_extra_http_headers({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            await page.goto(url, wait_until="networkidle", timeout=30000)
            await page.wait_for_timeout(2000)

            # Try to extract table rows
            rows = await page.query_selector_all("table tr")
            for row in rows[1:]:   # skip header
                cells = await row.query_selector_all("td")
                texts = [await c.inner_text() for c in cells]
                if len(texts) < 3:
                    continue
                try:
                    name = texts[0].strip()
                    weight_str = next((t for t in texts if "%" in t), "0%")
                    weight = float(re.sub(r"[^0-9.]", "", weight_str)) / 100
                    if weight <= 0 or not name:
                        continue
                    symbol = isin_to_nse_symbol("", name)
                    holdings.append({
                        "symbol": symbol, "isin": None, "name": name,
                        "sector": texts[1].strip() if len(texts) > 2 else "",
                        "weight": weight, "market_value_cr": None,
                    })
                except (ValueError, IndexError):
                    continue

            await browser.close()
        logger.info("Playwright scrape for %s: %d holdings", fund_id, len(holdings))
    except Exception as exc:
        logger.error("Playwright scrape failed for %s: %s", fund_id, exc)

    return holdings


# ── DB upsert ─────────────────────────────────────────────────────────────────
async def upsert_holdings(
    pool: asyncpg.Pool,
    fund_id: str,
    holdings: List[Dict[str, Any]],
    source: str,
    portfolio_date: str,
) -> int:
    """
    Upsert holdings into fund_holdings table.
    Returns number of rows upserted.
    """
    if not holdings:
        return 0

    sql = """
    INSERT INTO fund_holdings (fund_id, symbol, isin, name, sector, weight, market_value_cr, portfolio_date)
    VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
    ON CONFLICT (fund_id, symbol, portfolio_date)
    DO UPDATE SET
        weight          = EXCLUDED.weight,
        market_value_cr = EXCLUDED.market_value_cr,
        sector          = EXCLUDED.sector,
        ingested_at     = NOW()
    """
    count = 0
    async with pool.acquire() as conn:
        for h in holdings:
            await conn.execute(
                sql, fund_id,
                h["symbol"], h.get("isin"), h.get("name"), h.get("sector"),
                float(h["weight"]), h.get("market_value_cr"), portfolio_date,
            )
            count += 1

        # Log the scrape
        await conn.execute(
            """
            INSERT INTO scrape_log (fund_id, source, status, holdings_found)
            VALUES ($1, $2, 'success', $3)
            """,
            fund_id, source, count,
        )

    logger.info("Upserted %d holdings for %s from %s", count, fund_id, source)
    return count


# ── Master scrape function ────────────────────────────────────────────────────
async def scrape_fund(
    pool: asyncpg.Pool,
    fund_id: str,
    portfolio_date: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Run the full priority chain for one fund.
    Returns result dict with {fund_id, source, holdings_count, status}
    """
    source_cfg = FUND_SOURCES.get(fund_id, {})
    if not portfolio_date:
        now = datetime.now()
        portfolio_date = now.strftime("%b %Y")   # e.g. "Feb 2026"

    start = time.time()
    holdings: List[Dict] = []
    used_source = "none"

    # ── Source 0: Gemini API (handles JS, returns structured JSON) ──────────
    if _GEMINI_AVAILABLE:
        try:
            holdings = await scrape_fund_gemini(fund_id)
            if len(holdings) >= 5:          # sanity check: at least 5 rows
                used_source = "gemini"
                logger.info("Gemini scrape OK for %s: %d holdings", fund_id, len(holdings))
            else:
                logger.warning("Gemini returned only %d rows for %s — falling back", len(holdings), fund_id)
                holdings = []
        except Exception as gem_exc:
            logger.warning("Gemini scrape failed for %s: %s — falling back", fund_id, gem_exc)
            holdings = []
    else:
        logger.debug("Gemini not available (google-generativeai not installed)")

    # ── Source 1: Moneycontrol (fast, mostly server-side rendered) ──────────
    mc_url = source_cfg.get("moneycontrol_url")
    if not holdings and mc_url:
        holdings = await scrape_moneycontrol(fund_id, mc_url)
        if holdings:
            used_source = "moneycontrol"

    # ── Source 2: Playwright fallback (AMFI or AMC page) ───────────────────
    if not holdings:
        logger.info("Moneycontrol empty for %s, trying Playwright...", fund_id)
        amc_url = source_cfg.get("amc_csv_url") or mc_url
        if amc_url:
            holdings = await scrape_with_playwright(fund_id, amc_url)
            if holdings:
                used_source = "playwright"

    if not holdings:
        logger.error("All sources failed for %s", fund_id)
        async with pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO scrape_log (fund_id, source, status, error_msg) VALUES ($1, $2, 'error', $3)",
                fund_id, "all_sources", "No data from any source",
            )
        return {"fund_id": fund_id, "source": "none", "holdings_count": 0, "status": "error"}

    count = await upsert_holdings(pool, fund_id, holdings, used_source, portfolio_date)
    elapsed = int((time.time() - start) * 1000)
    logger.info("✅ %s: %d holdings from %s in %dms", fund_id, count, used_source, elapsed)

    return {
        "fund_id":        fund_id,
        "source":         used_source,
        "holdings_count": count,
        "status":         "success",
        "duration_ms":    elapsed,
    }


async def scrape_all_funds(fund_ids: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Scrape all (or specified) funds and return results."""
    pool = await asyncpg.create_pool(**DB_CONFIG, min_size=2, max_size=5)
    funds_to_scrape = fund_ids or list(FUND_SOURCES.keys())

    results = []
    for fund_id in funds_to_scrape:
        result = await scrape_fund(pool, fund_id)
        results.append(result)
        await asyncio.sleep(1)   # polite crawl delay

    await pool.close()
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s — %(message)s")
    results = asyncio.run(scrape_all_funds())
    print("\n=== Scrape Results ===")
    for r in results:
        status_icon = "✅" if r["status"] == "success" else "❌"
        print(f"  {status_icon} {r['fund_id']:20s} — {r.get('holdings_count', 0):3d} holdings  [{r['source']}]")
