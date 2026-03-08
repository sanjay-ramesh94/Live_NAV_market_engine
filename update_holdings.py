"""
update_holdings.py
───────────────────
Asks Groq for the latest holdings of ALL funds and writes them
directly into fund_universe.py — replacing the hardcoded weights.

Run once a month (or automate with n8n / Task Scheduler):
    python update_holdings.py
    python update_holdings.py --fund ppfcf        # single fund only
"""

from __future__ import annotations

import argparse
import ast
import logging
import textwrap
import time
from datetime import datetime
from typing import Any, Dict, List

from gemini_scraper import FUND_NAMES, scrape_fund_gemini_sync

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger("UpdateHoldings")

FUND_UNIVERSE_PATH = "fund_universe.py"


def holdings_to_python(holdings: List[Dict[str, Any]], indent: int = 12) -> str:
    """Convert a holdings list to formatted Python source code."""
    pad = " " * indent
    lines = ["[\n"]
    for h in sorted(holdings, key=lambda x: x["weight"], reverse=True):
        symbol = h["symbol"]
        name   = h.get("name", symbol.replace(".NS", ""))
        weight = h["weight"]
        lines.append(
            f'{pad}    {{"symbol": "{symbol:<20}", '
            f'"name": "{name}", '
            f'"weight": {weight:.4f}}},\n'
        )
    lines.append(f"{pad}]")
    return "".join(lines)


def update_fund_in_source(fund_id: str, holdings: List[Dict], portfolio_date: str) -> bool:
    """
    Read fund_universe.py, find the holdings list for `fund_id`,
    replace it with the new data, and write back.
    Returns True if the file was modified.
    """
    with open(FUND_UNIVERSE_PATH, "r", encoding="utf-8") as f:
        source = f.read()

    # Find the block for this fund by id
    id_marker = f'"id":            "{fund_id}"'
    start_idx = source.find(id_marker)
    if start_idx == -1:
        logger.error("Could not find fund id='%s' in fund_universe.py", fund_id)
        return False

    # Find "portfolio_date" field and update it
    date_pattern = '"portfolio_date": "'
    date_start = source.find(date_pattern, start_idx)
    if date_start != -1:
        date_end = source.find('"', date_start + len(date_pattern))
        source = (
            source[:date_start + len(date_pattern)]
            + portfolio_date
            + source[date_end:]
        )

    # Find the opening of the "holdings": [ block for this fund
    holdings_marker = '"holdings": ['
    h_start = source.find(holdings_marker, start_idx)
    if h_start == -1:
        logger.error("Could not find holdings block for '%s'", fund_id)
        return False

    # Find the matching closing bracket (handles nested brackets)
    bracket_pos = h_start + len(holdings_marker) - 1  # position of '['
    depth = 0
    i = bracket_pos
    while i < len(source):
        if source[i] == "[":
            depth += 1
        elif source[i] == "]":
            depth -= 1
            if depth == 0:
                h_end = i + 1
                break
        i += 1
    else:
        logger.error("Unbalanced brackets in holdings for '%s'", fund_id)
        return False

    # Build replacement block
    new_holdings_src = holdings_to_python(holdings, indent=12)
    new_block = '"holdings": ' + new_holdings_src

    source = source[:h_start] + new_block + source[h_end:]

    with open(FUND_UNIVERSE_PATH, "w", encoding="utf-8") as f:
        f.write(source)

    logger.info("✅ Updated %s — %d holdings written to fund_universe.py", fund_id, len(holdings))
    return True


def run(fund_ids: List[str]):
    portfolio_date = datetime.now().strftime("%b %Y")   # e.g. "Feb 2026"
    results = []

    for fund_id in fund_ids:
        print(f"\n{'─'*55}")
        print(f"  Fetching: {FUND_NAMES[fund_id]}")
        print(f"{'─'*55}")
        try:
            holdings = scrape_fund_gemini_sync(fund_id)
            ok = update_fund_in_source(fund_id, holdings, portfolio_date)
            results.append((fund_id, len(holdings), "✅" if ok else "⚠️"))
        except Exception as exc:
            logger.error("Failed for %s: %s", fund_id, exc)
            results.append((fund_id, 0, "❌"))
        time.sleep(1)   # polite delay between Groq calls

    # Summary
    print(f"\n{'═'*55}")
    print(f"  UPDATE SUMMARY — {portfolio_date}")
    print(f"{'═'*55}")
    for fund_id, count, status in results:
        name = FUND_NAMES[fund_id][:40]
        print(f"  {status}  {name:<42} {count:>3} holdings")
    print(f"{'═'*55}")
    print(f"\n  fund_universe.py has been updated!")
    print(f"  Restart the dashboard to see live changes.\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Update fund holdings in fund_universe.py using Groq"
    )
    parser.add_argument(
        "--fund", "-f",
        default=None,
        help=f"Single fund to update. Options: {list(FUND_NAMES)}. Default: all",
    )
    args = parser.parse_args()

    funds_to_update = [args.fund] if args.fund else list(FUND_NAMES.keys())
    run(funds_to_update)
