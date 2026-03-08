"""
groww_selenium.py
─────────────────
Selenium-based scraper for Groww mutual fund holdings pages.

For each fund:
  1. Opens Groww fund page
  2. Scrolls to Holdings section
  3. Clicks "SEE ALL" to expand all holdings
  4. Extracts company name + weight % from each row
  5. Maps names → yfinance tickers
  6. Upserts into fund_holdings DB table (if pool available)

Usage:
    python groww_selenium.py                     # scrape all 8 funds
    python groww_selenium.py ppfcf               # scrape one fund
    python groww_selenium.py ppfcf --no-db       # scrape without DB upsert
"""

import os
import json
import re
import sys
import time
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional
import asyncio

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException

try:
    from webdriver_manager.chrome import ChromeDriverManager
except ImportError:
    pass

logger = logging.getLogger("GrowwSelenium")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

# ── Fund → Groww URL ─────────────────────────────────────────────────────────
GROWW_URLS: Dict[str, str] = {
    "ppfcf":          "https://groww.in/mutual-funds/parag-parikh-long-term-value-fund-direct-growth",
    "mirae_largecap": "https://groww.in/mutual-funds/mirae-asset-large-cap-fund-direct-plan-growth",
    "sbi_bluechip":   "https://groww.in/mutual-funds/sbi-blue-chip-fund-direct-plan-growth",
    "axis_bluechip":  "https://groww.in/mutual-funds/axis-bluechip-fund-direct-growth",
    "hdfc_top100":    "https://groww.in/mutual-funds/hdfc-top-100-fund-direct-plan-growth",
    "uti_nifty50":    "https://groww.in/mutual-funds/uti-nifty-fund-direct-growth",
    "dsp_midcap":     "https://groww.in/mutual-funds/dsp-midcap-fund-direct-plan-growth",
    "kotak_smallcap": "https://groww.in/mutual-funds/kotak-small-cap-fund-direct-plan-growth",
}

NAME_MAP = {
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
    "maruti suzuki":          "MARUTI.NS",
    "mahindra & mahindra":    "M&M.NS",
    "tata motors":            "TATAMOTORS.NS",
    "eicher motors":          "EICHERMOT.NS",
    "bajaj auto":             "BAJAJ-AUTO.NS",
    "hero motocorp":          "HEROMOTOCO.NS",
    "balkrishna industries":  "BALKRISIND.NS",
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
    "tata steel":             "TATASTEEL.NS",
    "hindalco":               "HINDALCO.NS",
    "jsw steel":              "JSWSTEEL.NS",
    "vedanta":                "VEDL.NS",
    "nmdc":                   "NMDC.NS",
    "grindwell norton":       "GRINDWELL.NS",
    "ratnamani metals":       "RATNAMANI.NS",
    "larsen & toubro":        "LT.NS",
    "bharat electronics":     "BEL.NS",
    "hindustan aeronautics":  "HAL.NS",
    "mazagon dock":           "MAZDOCK.NS",
    "dlf":                    "DLF.NS",
    "aarti industries":       "AARTIIND.NS",
    "astral":                 "ASTRAL.NS",
    "e.i.d. parry":           "EIDPARRY.NS",
    "indian energy exchange": "IEX.NS",
    "multi commodity exchange": "MCX.NS",
    "central depository":     "CDSL.NS",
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
    "alphabet":               "GOOGL",
    "google":                 "GOOGL",
    "meta platforms":         "META",
    "amazon":                 "AMZN",
    "microsoft":              "MSFT",
    "apple":                  "AAPL",
}

def name_to_ticker(name: str) -> str:
    nm = name.lower().strip()
    for key, ticker in NAME_MAP.items():
        if key in nm:
            return ticker
    cleaned = re.sub(r"[^a-zA-Z0-9]", "", name.split("(")[0]).upper()
    return cleaned + ".NS"


from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

def get_driver():
    options = webdriver.ChromeOptions()
    # options.add_argument("--headless=new")
    options.add_argument("--window-size=1920,1080")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36")
    
    driver = webdriver.Chrome(options=options)
    driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    return driver

def scrape_fund_selenium(driver, fund_id: str, url: str) -> List[Dict[str, Any]]:
    holdings = []
    
    logger.info("Loading %s ...", url)
    driver.get(url)
    time.sleep(3) # Wait for page load
    
    # Scroll down step by step to load lazy elements
    for _ in range(5):
        driver.execute_script("window.scrollBy(0, 800);")
        time.sleep(0.5)
            
    # Locate SEE ALL button and click
    try:
        # Look specifically for SEE ALL button using multiple strategies
        xpath_query = (
            "//button[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'see all')] | "
            "//a[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'see all')] | "
            "//div[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'see all')]| "
            "//span[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'see all')]"
        )
        
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, xpath_query))
        )
        buttons = driver.find_elements(By.XPATH, xpath_query)
        clicked = False
        for btn in buttons:
            if btn.is_displayed():
                logger.info("Clicking 'SEE ALL' button for %s", fund_id)
                driver.execute_script("arguments[0].click();", btn)
                time.sleep(2)
                clicked = True
                break
                
        if not clicked:
            logger.warning("SEE ALL button found but not clickable for %s", fund_id)
    except TimeoutException:
         logger.warning("Timeout waiting for SEE ALL button on %s", fund_id)
    except Exception as e:
        logger.warning("SEE ALL click failed for %s: %s", fund_id, e)

    # Groww uses virtual scrolling for large tables. We need to scroll inside the table container or window down repeatedly.
    extracted_names = set()
    
    for _ in range(15):  # scroll 15 times to ensure all rows render
        rows = driver.find_elements(By.XPATH, "//tr[.//a[contains(@class, 'contentPrimary')]] | //div[contains(@class, 'fs14HoldingsTable')]//tr")
        
        for row in rows:
            try:
                cells = row.find_elements(By.TAG_NAME, "td")
                if len(cells) < 3:
                    continue
                
                # Company name
                name_el = cells[0].find_elements(By.CSS_SELECTOR, "a.contentPrimary span, a.contentPrimary")
                if not name_el:
                    name = cells[0].text.strip()
                else:
                    name = name_el[0].text.strip()
                    
                if not name or name.lower() in ('stock', 'company', 'name', 'instrument') or name in extracted_names:
                    continue

                texts = [c.text.strip() for c in cells]
                
                # Sector
                sector = texts[1] if len(texts) > 1 else ""

                # Weight %
                weight_str = next((t for t in texts if "%" in t), None)
                if not weight_str:
                    continue
                    
                weight = float(re.sub(r"[^0-9.]", "", weight_str)) / 100
                if weight <= 0 or weight > 1.1:
                    continue
                    
                ticker = name_to_ticker(name)
                holdings.append({
                    "symbol":  ticker,
                    "name":    name,
                    "sector":  sector,
                    "weight":  round(weight, 6),
                    "isin":    None,
                    "market_value_cr": None,
                })
                extracted_names.add(name)
            except Exception as e:
                pass
                
        driver.execute_script("window.scrollBy(0, 1000);")
        time.sleep(0.5)

    logger.info("Scraped %d unique holdings for %s", len(holdings), fund_id)
    return holdings

async def scrape_and_save(
    fund_ids: Optional[List[str]] = None,
    save_to_db: bool = True,
    portfolio_date: Optional[str] = None,
) -> List[Dict[str, Any]]:
    if not portfolio_date:
        now = datetime.now()
        if now.month == 1:
            portfolio_date = f"Dec {now.year - 1}"
        else:
            months = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
                      "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
            portfolio_date = f"{months[now.month - 1]} {now.year}"

    funds_to_scrape = fund_ids or list(GROWW_URLS.keys())
    results = []

    # Initialize DB Pool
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

    driver = get_driver()
    try:
        for fund_id in funds_to_scrape:
            url = GROWW_URLS.get(fund_id)
            if not url:
                continue

            t0 = time.time()
            print(f"\n[{fund_id}] Scraping {url}")
            holdings = scrape_fund_selenium(driver, fund_id, url)
            elapsed = time.time() - t0

            if holdings:
                out_path = f"_holdings_{fund_id}.json"
                with open(out_path, "w", encoding="utf-8") as f:
                    json.dump(holdings, f, indent=2)
                print(f"  ✅ {len(holdings)} holdings in {elapsed:.1f}s → {out_path}")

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
            time.sleep(2)  # delay between funds
    finally:
        driver.quit()
        if pool:
            await pool.close()

    return results

def main_sync():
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

    print(f"=== Groww Selenium Holdings Scraper ===")
    print(f"Funds: {fund_ids or 'ALL'}")
    print(f"Save to DB: {save_to_db}\n")

    results = asyncio.run(scrape_and_save(fund_ids, save_to_db))

    print(f"\n{'='*50}")
    print("SUMMARY")
    print(f"{'='*50}")
    for r in results:
        icon = "✅" if r["status"] == "success" else "❌"
        print(f"  {icon} {r['fund_id']:20s}  {r['holdings_count']:3d} holdings  {r['duration_s']}s")

if __name__ == "__main__":
    main_sync()
