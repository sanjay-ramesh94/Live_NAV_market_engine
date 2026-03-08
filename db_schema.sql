-- ============================================================
--  Fund iNAV Engine — Database Schema
--  Compatible with PostgreSQL 14+ / TimescaleDB
-- ============================================================

-- ── Fund metadata (static info per scheme) ─────────────────
CREATE TABLE IF NOT EXISTS fund_metadata (
    fund_id          TEXT        PRIMARY KEY,
    scheme_code      TEXT,           -- mfapi.in scheme code
    name             TEXT NOT NULL,
    amc              TEXT NOT NULL,
    category         TEXT,
    risk             TEXT,
    expense_ratio    DOUBLE PRECISION DEFAULT 0.0,  -- Annual %, e.g. 0.63
    cash_pct         DOUBLE PRECISION DEFAULT 0.0,  -- Cash % of portfolio
    portfolio_date   TEXT,           -- "Jan 2026"
    isin_growth      TEXT,
    updated_at       TIMESTAMPTZ DEFAULT NOW()
);

-- ── Fund holdings (one row per stock per fund) ──────────────
CREATE TABLE IF NOT EXISTS fund_holdings (
    id               BIGSERIAL   PRIMARY KEY,
    fund_id          TEXT        NOT NULL REFERENCES fund_metadata(fund_id) ON DELETE CASCADE,
    symbol           TEXT        NOT NULL,   -- yfinance ticker, e.g. HDFCBANK.NS or GOOGL
    isin             TEXT,
    name             TEXT,
    sector           TEXT,
    weight           DOUBLE PRECISION NOT NULL,  -- as decimal, e.g. 0.0804 = 8.04%
    market_value_cr  DOUBLE PRECISION,           -- in Crores INR (from AMFI)
    exchange         TEXT DEFAULT 'NSE',         -- NSE / BSE / NASDAQ / NYSE
    portfolio_date   TEXT,                       -- "Jan 2026"
    ingested_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Unique constraint: one holding per fund per symbol per portfolio date
CREATE UNIQUE INDEX IF NOT EXISTS fund_holdings_uniq
    ON fund_holdings (fund_id, symbol, portfolio_date);

-- ── Scrape audit log ────────────────────────────────────────
CREATE TABLE IF NOT EXISTS scrape_log (
    id               BIGSERIAL   PRIMARY KEY,
    run_at           TIMESTAMPTZ DEFAULT NOW(),
    source           TEXT,       -- 'amfi_playwright', 'amc_csv', 'moneycontrol'
    fund_id          TEXT,
    status           TEXT,       -- 'success' | 'fallback' | 'error'
    holdings_found   INTEGER DEFAULT 0,
    error_msg        TEXT,
    duration_ms      INTEGER
);

-- ── Seed fund metadata for 8 known funds ───────────────────
INSERT INTO fund_metadata (fund_id, scheme_code, name, amc, category, risk, expense_ratio, cash_pct, portfolio_date)
VALUES
    ('ppfcf',          '122639', 'Parag Parikh Flexi Cap Fund',      'PPFAS Mutual Fund',              'Flexi Cap',   'High',            0.63, 3.5,  'Jan 2026'),
    ('mirae_largecap', '118834', 'Mirae Asset Large Cap Fund',       'Mirae Asset Mutual Fund',        'Large Cap',   'High',            0.54, 2.0,  'Jan 2026'),
    ('sbi_bluechip',   '125497', 'SBI Blue Chip Fund',               'SBI Funds Management',           'Large Cap',   'Moderately High', 0.85, 2.5,  'Jan 2026'),
    ('axis_bluechip',  '125354', 'Axis Bluechip Fund',               'Axis Mutual Fund',               'Large Cap',   'Moderately High', 0.52, 1.8,  'Jan 2026'),
    ('hdfc_top100',    '100232', 'HDFC Top 100 Fund',                'HDFC Mutual Fund',               'Large Cap',   'High',            0.90, 2.2,  'Jan 2026'),
    ('uti_nifty50',    '120716', 'UTI Nifty 50 Index Fund',          'UTI Mutual Fund',                'Index Fund',  'High',            0.18, 0.5,  'Feb 2026'),
    ('dsp_midcap',     '108000', 'DSP Midcap Fund',                  'DSP Mutual Fund',                'Mid Cap',     'High',            0.78, 3.0,  'Jan 2026'),
    ('kotak_smallcap', '120505', 'Kotak Small Cap Fund',             'Kotak Mahindra Mutual Fund',     'Small Cap',   'Very High',       0.48, 4.0,  'Jan 2026')
ON CONFLICT (fund_id) DO UPDATE SET
    expense_ratio  = EXCLUDED.expense_ratio,
    portfolio_date = EXCLUDED.portfolio_date,
    updated_at     = NOW();
