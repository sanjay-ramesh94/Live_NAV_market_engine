"""
gemini_scraper.py  (now powered by Groq)
──────────────────────────────────────────
Asks Groq's LLaMA model for mutual fund portfolio holdings.
No URL fetching, no scraping — just a direct knowledge query.
Groq free tier: 30 RPM, ~14,400 req/day. Very fast (~1s response).

Usage
─────
    python gemini_scraper.py ppfcf
    python gemini_scraper.py mirae_largecap
    python gemini_scraper.py all
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from typing import Any, Dict, List

logger = logging.getLogger("GroqScraper")

# ── Fund → full name mapping ──────────────────────────────────────────────────
FUND_NAMES: Dict[str, str] = {
    "ppfcf":          "Parag Parikh Flexi Cap Fund Direct Plan Growth",
    "mirae_largecap": "Mirae Asset Large Cap Fund Direct Plan Growth",
    "sbi_bluechip":   "SBI Blue Chip Fund Direct Plan Growth",
    "axis_bluechip":  "Axis Bluechip Fund Direct Plan Growth",
    "hdfc_top100":    "HDFC Top 100 Fund Direct Plan Growth",
    "uti_nifty50":    "UTI Nifty 50 Index Fund Direct Plan Growth",
    "dsp_midcap":     "DSP Midcap Fund Direct Plan Growth",
    "kotak_smallcap": "Kotak Small Cap Fund Direct Plan Growth",
}


def _load_api_key() -> str:
    """Read GROQ_API_KEY from env or .env file."""
    key = os.environ.get("GROQ_API_KEY", "")
    if not key:
        env_path = os.path.join(os.path.dirname(__file__), ".env")
        if os.path.exists(env_path):
            for line in open(env_path):
                line = line.strip()
                if line.startswith("GROQ_API_KEY="):
                    key = line.split("=", 1)[1].strip().strip('"').strip("'")
                    break
    if not key:
        raise EnvironmentError(
            "GROQ_API_KEY not set.\n"
            "  1. Get a free key at: https://console.groq.com/keys\n"
            "  2. Add to .env:  GROQ_API_KEY=your_key_here"
        )
    return key


def _ask_groq(fund_name: str) -> str:
    """Send a plain question to Groq and return the raw response text."""
    from groq import Groq

    client = Groq(api_key=_load_api_key())

    question = (
        f"Give me the complete list of all stocks held in {fund_name} "
        f"as of the latest available data.\n\n"
        f"For each stock return:\n"
        f"- name: company name\n"
        f"- symbol: NSE ticker with .NS suffix (e.g. HDFCBANK.NS). "
        f"  For US-listed stocks like Alphabet/Google, Meta, Amazon, Microsoft "
        f"  use their Nasdaq ticker WITHOUT .NS (GOOGL, META, AMZN, MSFT)\n"
        f"- sector: sector or industry\n"
        f"- weight: percentage of assets as a DECIMAL "
        f"  (e.g. 8.42% → 0.0842, NOT 8.42)\n\n"
        f"Return ONLY a raw JSON array. "
        f"No explanation, no markdown, no code fences. "
        f"Start directly with [ and end with ]."
    )

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",   # smartest free model on Groq
        messages=[{"role": "user", "content": question}],
        temperature=0,
        max_tokens=4096,
    )
    return response.choices[0].message.content


def _parse(raw: str) -> List[Dict[str, Any]]:
    """Parse JSON from Groq's response, tolerating minor formatting issues."""
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    raw = raw.strip()
    raw = re.sub(r",\s*([\]}])", r"\1", raw)   # fix trailing commas
    return json.loads(raw)


def scrape_fund_gemini_sync(fund_id: str) -> List[Dict[str, Any]]:
    """
    Ask Groq for holdings of a given fund.
    Returns list of {name, symbol, sector, weight}
    (kept function name as scrape_fund_gemini_sync for compatibility)
    """
    fund_name = FUND_NAMES.get(fund_id)
    if not fund_name:
        raise ValueError(f"Unknown fund_id '{fund_id}'. Available: {list(FUND_NAMES)}")

    logger.info("Asking Groq about: %s", fund_name)
    raw = _ask_groq(fund_name)

    holdings = _parse(raw)

    # Normalise: if Groq returned percentages (8.42) instead of decimal (0.0842)
    for h in holdings:
        w = float(h.get("weight", 0))
        if w > 1.0:
            h["weight"] = round(w / 100, 6)
        else:
            h["weight"] = round(w, 6)
        # Ensure required fields exist
        h.setdefault("sector", None)
        h.setdefault("isin", None)
        h.setdefault("quantity", None)
        h.setdefault("market_value_cr", None)

    logger.info("Groq returned %d holdings for %s", len(holdings), fund_id)
    return holdings


async def scrape_fund_gemini(fund_id: str, **_kwargs) -> List[Dict[str, Any]]:
    """Async wrapper — used by amfi_scraper priority chain."""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, scrape_fund_gemini_sync, fund_id)


# ── CLI ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import argparse

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    )

    parser = argparse.ArgumentParser(description="Ask Groq LLaMA for fund holdings")
    parser.add_argument(
        "fund_id", nargs="?", default="ppfcf",
        help=f"Fund ID or 'all'. Options: {list(FUND_NAMES)}",
    )
    args = parser.parse_args()

    funds_to_run = list(FUND_NAMES.keys()) if args.fund_id == "all" else [args.fund_id]

    for fid in funds_to_run:
        holdings = scrape_fund_gemini_sync(fid)

        print(f"\n{'─'*62}")
        print(f"  {FUND_NAMES[fid]}")
        print(f"  {len(holdings)} holdings found")
        print(f"{'─'*62}")
        print(f"  {'Symbol':<22} {'Weight':>7}  Sector")
        print(f"{'─'*62}")
        for h in sorted(holdings, key=lambda x: x["weight"], reverse=True):
            print(f"  {h['symbol']:<22} {h['weight']*100:>6.2f}%  {h.get('sector') or 'N/A'}")
        print(f"{'─'*62}")
        print(f"  Total covered: {sum(h['weight'] for h in holdings)*100:.1f}%")
