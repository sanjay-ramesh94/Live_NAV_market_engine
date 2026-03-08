"""
dashboard.py — Live Fund iNAV Dashboard (FastAPI)
──────────────────────────────────────────────────
Routes:
  GET  /api/funds              → list all funds (DB or static fallback)
  GET  /api/funds/search?q=   → search funds by name/amc
  GET  /api/nav/{fund_id}     → live iNAV with full portfolio breakdown + expense ratio
  POST /admin/reload           → trigger amfi_scraper for specified funds
  POST /admin/reload-schema    → apply db_schema.sql (first-time setup)
"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from typing import List, Optional

import asyncpg
from fastapi import FastAPI, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from live_nav import get_live_inav, list_all_funds, search_funds, set_db_pool

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("Dashboard")

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", 5432)),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASS", "sanjay"),
    "database": os.getenv("DB_NAME", "postgres"),
}

_pool: Optional[asyncpg.Pool] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Open DB pool at startup, close at shutdown."""
    global _pool
    try:
        _pool = await asyncpg.create_pool(**DB_CONFIG, min_size=2, max_size=8)
        set_db_pool(_pool)
        logger.info("DB pool ready (%s:%s)", DB_CONFIG["host"], DB_CONFIG["port"])
    except Exception as exc:
        logger.warning("DB unavailable (%s) — running with static fund data only", exc)
        _pool = None
    yield
    if _pool:
        await _pool.close()
        logger.info("DB pool closed.")


app = FastAPI(title="Live Fund iNAV Dashboard", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# ── API ───────────────────────────────────────────────────────────────────────

@app.get("/api/funds")
async def list_funds_endpoint():
    """Return summary list of all funds (DB if available, else static)."""
    funds = await list_all_funds()
    return JSONResponse(funds)


@app.get("/api/funds/search")
async def search_endpoint(q: str = Query(default="")):
    matches = search_funds(q)
    return JSONResponse([
        {"id": f["id"], "name": f["name"], "amc": f["amc"],
         "category": f["category"], "risk": f["risk"]}
        for f in matches
    ])


@app.get("/api/nav/{fund_id}")
async def live_nav_endpoint(fund_id: str):
    """Compute and return live iNAV with full portfolio breakdown + expense ratio."""
    result = await get_live_inav(fund_id)
    return JSONResponse(result)


@app.get("/api/overlap")
async def overlap_endpoint(funds: str = Query(..., description="Comma-separated list of fund IDs")):
    """Calculate and return the portfolio overlap between multiple funds."""
    from live_nav import calculate_portfolio_overlap
    fund_ids = [fid.strip() for fid in funds.split(",") if fid.strip()]
    if len(fund_ids) < 2:
        return JSONResponse({"error": "Please provide at least 2 fund IDs separated by commas"}, status_code=400)
    
    result = await calculate_portfolio_overlap(fund_ids)
    if "error" in result:
        return JSONResponse(result, status_code=400)
    return JSONResponse(result)


@app.post("/admin/reload")
async def admin_reload(fund_ids: List[str] = Body(default=[])):
    """
    Trigger amfi_scraper to re-fetch holdings for specified funds.
    Called by N8N monthly workflow after DB schema is ready.
    If fund_ids is empty, scrapes all funds.
    """
    if _pool is None:
        return JSONResponse({"error": "DB not connected"}, status_code=503)

    from amfi_scraper import scrape_all_funds
    results = await scrape_all_funds(fund_ids if fund_ids else None)
    return JSONResponse({"results": results, "reloaded": len(results)})


@app.post("/admin/reload-schema")
async def admin_reload_schema():
    """
    Apply db_schema.sql to the connected database.
    Run once on first setup, safe to re-run (all DDL is IF NOT EXISTS).
    """
    if _pool is None:
        return JSONResponse({"error": "DB not connected"}, status_code=503)

    schema_path = os.path.join(os.path.dirname(__file__), "db_schema.sql")
    try:
        with open(schema_path, "r") as f:
            sql = f.read()
        async with _pool.acquire() as conn:
            await conn.execute(sql)
        logger.info("Schema applied from %s", schema_path)
        return JSONResponse({"status": "ok", "message": "Schema applied successfully"})
    except Exception as exc:
        logger.error("Schema apply failed: %s", exc)
        return JSONResponse({"error": str(exc)}, status_code=500)


@app.get("/api/scrape-log")
async def scrape_log_endpoint(limit: int = 50):
    """Return recent scrape audit log entries."""
    if _pool is None:
        return JSONResponse({"error": "DB not connected"}, status_code=503)
    async with _pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT * FROM scrape_log ORDER BY run_at DESC LIMIT $1", limit
        )
    return JSONResponse([dict(r) for r in rows])


# ── Serve frontend ─────────────────────────────────────────────────────────────
app.mount("/", StaticFiles(directory="static", html=True), name="static")
