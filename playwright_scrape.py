"""
playwright_scrape.py
─────────────────────
Direct Playwright scraper for Moneycontrol fund portfolio pages.
Run this standalone to fetch a fund's complete holdings.

Usage: python playwright_scrape.py
"""
import asyncio, json, re, sys, time
from playwright.async_api import async_playwright

# Map of fund_id → Moneycontrol portfolio URL
FUNDS = {
    "ppfcf":          "https://www.moneycontrol.com/mutual-funds/nav/parag-parikh-flexi-cap-fund-direct-plan/MAF917",
    "mirae_largecap": "https://www.moneycontrol.com/mutual-funds/nav/mirae-asset-large-cap-fund-direct-plan/MMI1030",
    "sbi_bluechip":   "https://www.moneycontrol.com/mutual-funds/nav/sbi-blue-chip-fund-direct-plan/MSD429",
    "axis_bluechip":  "https://www.moneycontrol.com/mutual-funds/nav/axis-bluechip-fund-direct-plan/MAS1034",
    "hdfc_top100":    "https://www.moneycontrol.com/mutual-funds/nav/hdfc-top-100-fund-direct-plan/MHD506",
    "uti_nifty50":    "https://www.moneycontrol.com/mutual-funds/nav/uti-nifty-50-index-fund-direct-plan/MUT536",
    "dsp_midcap":     "https://www.moneycontrol.com/mutual-funds/nav/dsp-midcap-fund-direct-plan/MDP516",
    "kotak_smallcap": "https://www.moneycontrol.com/mutual-funds/nav/kotak-small-cap-fund-direct-plan/MKO507",
}

# NSE ticker lookup by company name (subset — will be expanded)
NAME_TO_TICKER = {
    "hdfc bank": "HDFCBANK.NS", "icici bank": "ICICIBANK.NS",
    "reliance": "RELIANCE.NS", "infosys": "INFY.NS",
    "tata consultancy": "TCS.NS", "power grid": "POWERGRID.NS",
    "coal india": "COALINDIA.NS", "itc": "ITC.NS",
    "bajaj holdings": "BAJAJHLDNG.NS", "kotak mahindra": "KOTAKBANK.NS",
    "mahindra & mahindra": "M&M.NS", "axis bank": "AXISBANK.NS",
    "bharti airtel": "BHARTIARTL.NS", "maruti": "MARUTI.NS",
    "hcl tech": "HCLTECH.NS", "dr. reddy": "DRREDDY.NS",
    "cipla": "CIPLA.NS", "zydus lifesciences": "ZYDUSLIFE.NS",
    "zydus wellness": "ZYDUSWELL.NS", "indian energy exchange": "IEX.NS",
    "balkrishna": "BALKRISIND.NS", "e.i.d. parry": "EIDPARRY.NS",
    "alphabet": "GOOGL", "meta platforms": "META",
    "amazon": "AMZN", "microsoft": "MSFT",
    "larsen": "LT.NS", "state bank": "SBIN.NS",
    "bajaj finance": "BAJFINANCE.NS", "bajaj finserv": "BAJAJFINSV.NS",
    "titan": "TITAN.NS", "asian paints": "ASIANPAINT.NS",
    "hindustan unilever": "HINDUNILVR.NS", "ntpc": "NTPC.NS",
    "sun pharma": "SUNPHARMA.NS", "tata motors": "TATAMOTORS.NS",
    "nestle": "NESTLEIND.NS", "wipro": "WIPRO.NS",
    "persistent": "PERSISTENT.NS", "tata steel": "TATASTEEL.NS",
    "hindalco": "HINDALCO.NS", "dlf": "DLF.NS",
    "punjab national": "PNB.NS", "bank of baroda": "BANKBARODA.NS",
    "jsw steel": "JSWSTEEL.NS", "indus towers": "INDUSTOWER.NS",
    "narayana": "NH.NS", "central depository": "CDSL.NS",
    "multi commodity": "MCX.NS", "icra": "ICRA.NS",
    "zomato": "ZOMATO.NS", "jio financial": "JIOFIN.NS",
    "bharat electronics": "BEL.NS", "indusind": "INDUSINDBK.NS",
    "divi": "DIVISLAB.NS", "eicher": "EICHERMOT.NS",
    "vedanta": "VEDL.NS", "lupin": "LUPIN.NS",
    "nmdc": "NMDC.NS", "hindustan petroleum": "HINDPETRO.NS",
    "shriram finance": "SHRIRAMFIN.NS", "tata consumer": "TATACONSUM.NS",
    "bandhan": "BANDHANBNK.NS", "biocon": "BIOCON.NS",
    "great eastern shipping": "GESHIP.NS", "maharashtra scooters": "MAHSCOOTER.NS",
    "pi industries": "PIIND.NS", "tata communications": "TATACOMM.NS",
    "aurobindo": "AUROPHARMA.NS", "max healthcare": "MAXHEALTH.NS",
    "coforge": "COFORGE.NS", "godrej consumer": "GODREJCP.NS",
    "voltas": "VOLTAS.NS", "mphasis": "MPHASIS.NS",
    "trent": "TRENT.NS", "ltimindtree": "LTIM.NS",
    "crompton": "CROMPTON.NS", "aarti industries": "AARTIIND.NS",
    "sundaram finance": "SUNDARMFIN.NS", "tata elxsi": "TATAELXSI.NS",
    "astral": "ASTRAL.NS", "grindwell": "GRINDWELL.NS",
    "ratnamani": "RATNAMANI.NS", "fine organic": "FINEORG.NS",
    "kpr mill": "KPRMILL.NS", "safari industries": "SAFARI.NS",
    "mazagon": "MAZDOCK.NS", "aptus": "APTUS.NS",
    "uti amc": "UTIAMC.NS", "jk cement": "JKCEMENT.NS",
    "kfin": "KFINTECH.NS", "campus": "CAMPUS.NS",
    "motilal oswal": "MOTILALOFS.NS", "dmart": "DMART.NS",
    "pidilite": "PIDILITIND.NS", "kansai nerolac": "KANSAINER.NS",
    "eid parry": "EIDPARRY.NS",
}

def name_to_ticker(name: str) -> str:
    nm = name.lower().strip()
    for key, ticker in NAME_TO_TICKER.items():
        if key in nm:
            return ticker
    cleaned = re.sub(r"[^a-zA-Z0-9]", "", name.split("(")[0]).upper()
    return cleaned + ".NS"


async def scrape_fund_playwright(fund_id: str, url: str) -> list:
    holdings = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-blink-features=AutomationControlled"]
        )
        ctx = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 800},
        )
        page = await ctx.new_page()

        # Navigate to the fund's portfolio tab
        portfolio_url = url + "#portfolio"
        print(f"  Navigating: {portfolio_url}")
        await page.goto(portfolio_url, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(3000)

        # Click "Portfolio" tab if needed
        try:
            tab = await page.query_selector('a[href*="portfolio"], li:has-text("Portfolio")')
            if tab:
                await tab.click()
                await page.wait_for_timeout(2000)
        except Exception:
            pass

        # Try multiple table selectors
        selectors = [
            "table.mf-portfolio-table",
            "#mf-port-detail table",
            ".stockTable",
            "#portfolioDetailsTab table",
            "table:has(td:has-text('%'))",
            "table",
        ]

        content = await page.content()

        for sel in selectors:
            try:
                rows = await page.query_selector_all(f"{sel} tr")
                if len(rows) < 3:
                    continue
                print(f"  Found table with selector '{sel}': {len(rows)} rows")

                for row in rows[1:]:
                    cells = await row.query_selector_all("td")
                    texts = [await c.inner_text() for c in cells]
                    if len(texts) < 3:
                        continue
                    try:
                        name = texts[0].strip()
                        if not name or name.lower() in ('stock', 'company', 'name', 'instrument'):
                            continue
                        weight_str = next((t for t in texts if '%' in t), None)
                        if not weight_str:
                            continue
                        weight = float(re.sub(r"[^0-9.]", "", weight_str)) / 100
                        if weight <= 0 or weight > 1:
                            continue
                        ticker = name_to_ticker(name)
                        holdings.append({
                            "symbol": ticker, "name": name,
                            "weight": weight, "sector": texts[1].strip() if len(texts) > 2 else "",
                        })
                    except (ValueError, IndexError):
                        continue

                if holdings:
                    break
            except Exception as e:
                continue

        if not holdings:
            # Last resort: dump the page for debug
            with open(f"_debug_{fund_id}.html", "w", encoding="utf-8") as f:
                f.write(content)
            print(f"  No holdings found. Saved HTML to _debug_{fund_id}.html for inspection")

        await browser.close()
    return holdings


async def main():
    fund_id = sys.argv[1] if len(sys.argv) > 1 else "ppfcf"
    url = FUNDS.get(fund_id)
    if not url:
        print(f"Unknown fund: {fund_id}. Choose from: {', '.join(FUNDS)}")
        return

    print(f"\n=== Scraping {fund_id} ===")
    t0 = time.time()
    holdings = await scrape_fund_playwright(fund_id, url)
    elapsed = time.time() - t0

    print(f"\nResult: {len(holdings)} holdings in {elapsed:.1f}s")
    for h in holdings[:10]:
        print(f"  {h['symbol']:20s} {h['weight']*100:.2f}%  {h['name']}")
    if len(holdings) > 10:
        print(f"  ... and {len(holdings)-10} more")

    if holdings:
        with open(f"_holdings_{fund_id}.json", "w") as f:
            json.dump(holdings, f, indent=2)
        print(f"\nSaved to _holdings_{fund_id}.json")

asyncio.run(main())
