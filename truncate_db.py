import asyncio
import asyncpg
import os

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASS", "sanjay"),
    "database": os.getenv("DB_NAME", "postgres"),
}

async def run():
    conn = await asyncpg.connect(**DB_CONFIG)
    await conn.execute("TRUNCATE TABLE fund_metadata, fund_holdings CASCADE;")
    print("Tables truncated")
    await conn.close()

asyncio.run(run())
