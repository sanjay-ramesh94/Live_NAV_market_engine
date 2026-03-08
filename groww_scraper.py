"""
groww_scraper.py
─────────────────
Playwright-based scraper for Groww mutual fund holdings pages.

For each fund:
  1. Opens Groww fund page
  2. Scrolls to Holdings section
  3. Clicks "SEE ALL" to expand all holdings
  4. Extracts company name + weight % from each row
  5. Maps names → yfinance tickers
  6. Upserts into fund_holdings DB table (if pool available)

Usage:
    python groww_scraper.py                     # scrape all 8 funds
    python groww_scraper.py ppfcf               # scrape one fund
    python groww_scraper.py ppfcf --no-db       # scrape without DB upsert
"""

import asyncio
import json
import re
import sys
import time
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger("GrowwScraper")

# ── Fund → Groww URL (verified live) ─────────────────────────────────────────
GROWW_URLS: Dict[str, str] = {
    "ppfcf":          "https://groww.in/mutual-funds/parag-parikh-flexi-cap-fund-direct-growth",
    "mirae_largecap": "https://groww.in/mutual-funds/mirae-asset-large-cap-fund-direct-plan-growth",
    "sbi_bluechip":   "https://groww.in/mutual-funds/sbi-blue-chip-fund-direct-plan-growth",
    "axis_bluechip":  "https://groww.in/mutual-funds/axis-bluechip-fund-direct-growth",
    "hdfc_top100":    "https://groww.in/mutual-funds/hdfc-top-100-fund-direct-plan-growth",
    "uti_nifty50":    "https://groww.in/mutual-funds/uti-nifty-fund-direct-growth",
    "dsp_midcap":     "https://groww.in/mutual-funds/dsp-midcap-fund-direct-plan-growth",
    "kotak_smallcap": "https://groww.in/mutual-funds/kotak-small-cap-fund-direct-plan-growth",
}

# ── Company name → yfinance ticker lookup ─────────────────────────────────────
NAME_MAP = {
    # Banks & Financial
    "hdfc bank":              "HDFCBANK.NS",
    "icici bank":             "ICICIBANK.NS",
    "kotak mahindra bank":    "KOTAKBANK.NS",
    "axis bank":              "AXISBANK.NS",
    "state bank of india":    "SBIN.NS",
    "bajaj holdings":         "BAJAJHLDNG.NS",
    "bajaj finance":          "BAJFINANCE.NS",
    "bajaj finserv":          "BAJAJFINSV.NS",
    "hdfc life":              "HDFCLIFE.NS",
    "icici prudential":       "ICICIPRULI.NS",
    "indusind bank":          "INDUSINDBK.NS",
    "punjab national bank":   "PNB.NS",
    "bank of baroda":         "BANKBARODA.NS",
    "bandhan bank":           "BANDHANBNK.NS",
    "idfc first bank":        "IDFCFIRSTB.NS",
    "shriram finance":        "SHRIRAMFIN.NS",
    "sundaram finance":       "SUNDARMFIN.NS",
    "lic housing":            "LICHSGFIN.NS",
    "jio financial":          "JIOFIN.NS",
    "motilal oswal":          "MOTILALOFS.NS",
    # Energy & Utilities
    "power grid":             "POWERGRID.NS",
    "coal india":             "COALINDIA.NS",
    "ntpc":                   "NTPC.NS",
    "reliance industries":    "RELIANCE.NS",
    "bharti airtel":          "BHARTIARTL.NS",
    "oil & natural gas":      "ONGC.NS",
    "ongc":                   "ONGC.NS",
    "hinduja":                "HINDPETRO.NS",
    "hindustan petroleum":    "HINDPETRO.NS",
    "indus towers":           "INDUSTOWER.NS",
    "adani ports":            "ADANIPORTS.NS",
    "adani enterprises":      "ADANIENT.NS",
    # IT & Technology
    "infosys":                "INFY.NS",
    "tata consultancy":       "TCS.NS",
    "hcl technologies":       "HCLTECH.NS",
    "wipro":                  "WIPRO.NS",
    "persistent systems":     "PERSISTENT.NS",
    "ltimindtree":            "LTIM.NS",
    "mphasis":                "MPHASIS.NS",
    "coforge":                "COFORGE.NS",
    "tata elxsi":             "TATAELXSI.NS",
    "tata communications":    "TATACOMM.NS",
    "pi industries":          "PIIND.NS",
    # Automobile
    "maruti suzuki":          "MARUTI.NS",
    "mahindra & mahindra":    "M&M.NS",
    "tata motors":            "TATAMOTORS.NS",
    "eicher motors":          "EICHERMOT.NS",
    "bajaj auto":             "BAJAJ-AUTO.NS",
    "hero motocorp":          "HEROMOTOCO.NS",
    "balkrishna industries":  "BALKRISIND.NS",
    # Consumer & FMCG
    "itc":                    "ITC.NS",
    "hindustan unilever":     "HINDUNILVR.NS",
    "nestle india":           "NESTLEIND.NS",
    "tata consumer":          "TATACONSUM.NS",
    "godrej consumer":        "GODREJCP.NS",
    "asian paints":           "ASIANPAINT.NS",
    "pidilite":               "PIDILITIND.NS",
    "dmart":                  "DMART.NS",
    "avenue supermarts":      "DMART.NS",
    "varun beverages":        "VBL.NS",
    "trent":                  "TRENT.NS",
    "crompton greaves":       "CROMPTON.NS",
    "voltas":                 "VOLTAS.NS",
    "kansai nerolac":         "KANSAINER.NS",
    "safari industries":      "SAFARI.NS",
    "campus activewear":      "CAMPUS.NS",
    # Pharma & Healthcare
    "dr. reddy":              "DRREDDY.NS",
    "cipla":                  "CIPLA.NS",
    "zydus lifesciences":     "ZYDUSLIFE.NS",
    "zydus wellness":         "ZYDUSWELL.NS",
    "sun pharmaceutical":     "SUNPHARMA.NS",
    "lupin":                  "LUPIN.NS",
    "aurobindo pharma":       "AUROPHARMA.NS",
    "biocon":                 "BIOCON.NS",
    "narayana hrudayalaya":   "NH.NS",
    "max healthcare":         "MAXHEALTH.NS",
    "divi's laboratories":    "DIVISLAB.NS",
    "abbott india":           "ABBOTINDIA.NS",
    "torrent pharma":         "TORNTPHARM.NS",
    # Metals & Materials
    "tata steel":             "TATASTEEL.NS",
    "hindalco":               "HINDALCO.NS",
    "jsw steel":              "JSWSTEEL.NS",
    "vedanta":                "VEDL.NS",
    "nmdc":                   "NMDC.NS",
    "grindwell norton":       "GRINDWELL.NS",
    "ratnamani metals":       "RATNAMANI.NS",
    # Capital Goods & Infra
    "larsen & toubro":        "LT.NS",
    "bharat electronics":     "BEL.NS",
    "hindustan aeronautics":  "HAL.NS",
    "mazagon dock":           "MAZDOCK.NS",
    "dlf":                    "DLF.NS",
    "aarti industries":       "AARTIIND.NS",
    "astral":                 "ASTRAL.NS",
    # Commodities / Agri
    "e.i.d. parry":           "EIDPARRY.NS",
    "indian energy exchange": "IEX.NS",
    "multi commodity exchange": "MCX.NS",
    "central depository":     "CDSL.NS",
    # Others
    "grasim":                 "GRASIM.NS",
    "titan":                  "TITAN.NS",
    "zomato":                 "ZOMATO.NS",
    "jk cement":              "JKCEMENT.NS",
    "kfin technologies":      "KFINTECH.NS",
    "uti amc":                "UTIAMC.NS",
    "icra":                   "ICRA.NS",
    "great eastern shipping":  "GESHIP.NS",
    "maharashtra scooters":   "MAHSCOOTER.NS",
    "nesco":                  "NESCO.NS",
    "fine organic":           "FINEORG.NS",
    "neogen chemicals":       "NEOGEN.NS",
    "kpr mill":               "KPRMILL.NS",
    "aptus value":            "APTUS.NS",
    # US-listed (held by PPFCF, HDFC, etc.)
    "alphabet":               "GOOGL",
    "google":                 "GOOGL",
    "meta platforms":         "META",
    "amazon":                 "AMZN",
    "microsoft":              "MSFT",
    "apple":                  "AAPL",
}

def name_to_ticker(name: str) -> str:
    """Convert company display name to yfinance ticker."""
    nm = name.lower().strip()
    # Exact or substring match
    for key, ticker in NAME_MAP.items():
        if key in nm:
            return ticker
    # Fallback: strip special chars → UPPERCASE + .NS
    cleaned = re.sub(r"[^a-zA-Z0-9]", "", name.split("(")[0]).upper()
    return cleaned + ".NS"


async def scrape_groww_fund(fund_id: str, url: str) -> List[Dict[str, Any]]:
    """
    Use Playwright to scrape holdings from a Groww MF page.
    Clicks 'SEE ALL' to expand full list, then extracts all rows.
    """
    from playwright.async_api import async_playwright

    holdings = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
        )
        ctx = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
            viewport={"width": 1440, "height": 900},
        )
        page = await ctx.new_page()

        logger.info("Loading %s ...", url)
        await page.goto(url, wait_until="networkidle", timeout=45000)
        await page.wait_for_timeout(2000)

        # Scroll down to load lazy-rendered holdings section
        for _ in range(8):
            await page.keyboard.press("End")
            await page.wait_for_timeout(600)

        # Click "SEE ALL" button to expand full holdings
        try:
            see_all = await page.query_selector("button:has-text('SEE ALL'), button:has-text('See All'), a:has-text('SEE ALL')")
            if see_all:
                logger.info("Clicking 'SEE ALL' button for %s", fund_id)
                await see_all.click()
                await page.wait_for_timeout(2500)
                # Scroll again after expansion
                await page.keyboard.press("End")
                await page.wait_for_timeout(1000)
            else:
                logger.warning("No 'SEE ALL' button found for %s", fund_id)
        except Exception as e:
            logger.warning("SEE ALL click failed for %s: %s", fund_id, e)

        # Extract holdings from all table rows containing company name links
        rows = await page.query_selector_all("tr:has(a.contentPrimary)")
        logger.info("Found %d holding rows for %s", len(rows), fund_id)

        for row in rows:
            try:
                # Company name: inside a.contentPrimary span
                name_el = await row.query_selector("a.contentPrimary span, a.contentPrimary")
                if not name_el:
                    continue
                name = (await name_el.inner_text()).strip()
                if not name:
                    continue

                # All td cells in this row
                cells = await row.query_selector_all("td")
                texts = [((await c.inner_text()).strip()) for c in cells]

                # Sector: usually 2nd column
                sector = texts[1] if len(texts) > 1 else ""

                # Weight %: the cell containing '%'
                weight_str = next((t for t in texts if "%" in t), None)
                if not weight_str:
                    continue
                weight = float(re.sub(r"[^0-9.]", "", weight_str)) / 100
                if weight <= 0 or weight > 1.1:
                    continue   # skip junk rows

                ticker = name_to_ticker(name)
                holdings.append({
                    "symbol":  ticker,
                    "name":    name,
                    "sector":  sector,
                    "weight":  round(weight, 6),
                    "isin":    None,
                    "market_value_cr": None,
                })
            except Exception as e:
                logger.debug("Row parse error: %s", e)
                continue

        await browser.close()

    logger.info("Scraped %d holdings for %s", len(holdings), fund_id)
    return holdings


async def scrape_and_save(
    fund_ids: Optional[List[str]] = None,
    save_to_db: bool = True,
    portfolio_date: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Scrape one or all funds from Groww and optionally save to DB."""
    if not portfolio_date:
        now = datetime.now()
        # Portfolio date is previous month
        if now.month == 1:
            portfolio_date = f"Dec {now.year - 1}"
        else:
            months = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
                      "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
            portfolio_date = f"{months[now.month - 1]} {now.year}"

    funds_to_scrape = fund_ids or list(GROWW_URLS.keys())
    results = []

    # DB pool (optional)
    pool = None
    if save_to_db:
        try:
            import asyncpg
            pool = await asyncpg.create_pool(
                host="localhost", port=5432, user="postgres",
                password=os.getenv("DB_PASS", "sanjay"), database="postgres",
                min_size=1, max_size=4,
            )
        except Exception as e:
            logger.warning("DB unavailable, will save to JSON only: %s", e)
            pool = None

    for fund_id in funds_to_scrape:
        url = GROWW_URLS.get(fund_id)
        if not url:
            logger.error("Unknown fund_id: %s", fund_id)
            continue

        t0 = time.time()
        print(f"\n[{fund_id}] Scraping {url}")
        holdings = await scrape_groww_fund(fund_id, url)
        elapsed = time.time() - t0

        if holdings:
            # Save to JSON file (always)
            out_path = f"_holdings_{fund_id}.json"
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(holdings, f, indent=2)
            print(f"  ✅ {len(holdings)} holdings in {elapsed:.1f}s → {out_path}")

            # Save to DB (if available)
            if pool:
                try:
                    sql = """
                        INSERT INTO fund_holdings
                            (fund_id, symbol, isin, name, sector, weight, market_value_cr, portfolio_date)
                        VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                        ON CONFLICT (fund_id, symbol, portfolio_date)
                        DO UPDATE SET
                            weight=EXCLUDED.weight,
                            sector=EXCLUDED.sector,
                            ingested_at=NOW()
                    """
                    async with pool.acquire() as conn:
                        for h in holdings:
                            await conn.execute(
                                sql, fund_id,
                                h["symbol"], h.get("isin"), h["name"],
                                h["sector"], float(h["weight"]),
                                h.get("market_value_cr"), portfolio_date,
                            )
                    print(f"  💾 Saved to DB (portfolio_date={portfolio_date})")
                except Exception as e:
                    print(f"  ⚠️  DB save failed: {e}")

            for h in holdings[:5]:
                print(f"     {h['symbol']:20s} {h['weight']*100:.2f}%  {h['name']}")
            if len(holdings) > 5:
                print(f"     ... and {len(holdings)-5} more")
        else:
            print(f"  ❌ 0 holdings scraped")

        results.append({
            "fund_id": fund_id, "holdings_count": len(holdings),
            "duration_s": round(elapsed, 1),
            "status": "success" if holdings else "error",
        })

        await asyncio.sleep(2)  # polite delay between funds

    if pool:
        await pool.close()
    return results


async def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(level)s] %(message)s")

    fund_ids = None
    save_to_db = True

    args = sys.argv[1:]
    if "--no-db" in args:
        save_to_db = False
        args.remove("--no-db")
    if args:
        fund_ids = [a for a in args if a in GROWW_URLS]
        unknown = [a for a in args if a not in GROWW_URLS]
        if unknown:
            print(f"Unknown funds: {unknown}")
            print(f"Available: {', '.join(GROWW_URLS)}")
            return

    print(f"=== Groww Holdings Scraper ===")
    print(f"Funds: {fund_ids or 'ALL'}")
    print(f"Save to DB: {save_to_db}\n")

    results = await scrape_and_save(fund_ids, save_to_db)

    print(f"\n{'='*50}")
    print("SUMMARY")
    print(f"{'='*50}")
    for r in results:
        icon = "✅" if r["status"] == "success" else "❌"
        print(f"  {icon} {r['fund_id']:20s}  {r['holdings_count']:3d} holdings  {r['duration_s']}s")


if __name__ == "__main__":
    asyncio.run(main())
