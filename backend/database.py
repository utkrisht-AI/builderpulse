"""
SQLite database layer for BuilderPulse opportunity tracker.
"""

import sqlite3
import logging
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent.parent / "opportunities.db"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS opportunities (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id       TEXT UNIQUE NOT NULL,
                source        TEXT,
                title         TEXT,
                summary       TEXT,
                url           TEXT,
                city          TEXT,
                published_at  TEXT,
                scraped_at    TEXT,
                relevance_score REAL,
                query_tag     TEXT
            );
            CREATE TABLE IF NOT EXISTS scrape_log (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at  TEXT,
                finished_at TEXT,
                new_items   INTEGER,
                total_items INTEGER,
                status      TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_city            ON opportunities (city);
            CREATE INDEX IF NOT EXISTS idx_published_at    ON opportunities (published_at);
            CREATE INDEX IF NOT EXISTS idx_relevance_score ON opportunities (relevance_score);
        """)
    logger.info("Database initialized.")


def insert_item(item_id, source, title, summary, url, city,
                published_at, relevance_score, query_tag, **_) -> bool:
    scraped_at = datetime.now(timezone.utc).isoformat()
    try:
        with get_conn() as conn:
            conn.execute(
                """INSERT OR IGNORE INTO opportunities
                   (item_id, source, title, summary, url, city,
                    published_at, scraped_at, relevance_score, query_tag)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (item_id, source, title, summary, url, city,
                 published_at, scraped_at, relevance_score, query_tag),
            )
            return conn.execute(
                "SELECT changes()"
            ).fetchone()[0] > 0
    except Exception as e:
        logger.error(f"insert_item error: {e}")
        return False


def get_items(city: str = "all", limit: int = 50, sort_by: str = "recent") -> list:
    order_col = "published_at" if sort_by == "recent" else "relevance_score"
    with get_conn() as conn:
        if city and city != "all":
            rows = conn.execute(
                f"SELECT * FROM opportunities WHERE city=? ORDER BY {order_col} DESC LIMIT ?",
                (city, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                f"SELECT * FROM opportunities ORDER BY {order_col} DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return [dict(r) for r in rows]


def get_stats() -> dict:
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM opportunities").fetchone()[0]
        by_city = {
            row[0]: row[1]
            for row in conn.execute(
                "SELECT city, COUNT(*) FROM opportunities GROUP BY city ORDER BY COUNT(*) DESC"
            ).fetchall()
        }
        last_log = conn.execute(
            "SELECT finished_at FROM scrape_log ORDER BY id DESC LIMIT 1"
        ).fetchone()
        history = conn.execute(
            "SELECT started_at, finished_at, new_items, total_items, status "
            "FROM scrape_log ORDER BY id DESC LIMIT 5"
        ).fetchall()
    return {
        "total": total,
        "by_city": by_city,
        "last_scraped": last_log[0] if last_log else None,
        "scrape_history": [dict(r) for r in history],
    }


def log_scrape(started_at: str, finished_at: str, new_items: int,
               total_items: int, status: str):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO scrape_log (started_at, finished_at, new_items, total_items, status) "
            "VALUES (?,?,?,?,?)",
            (started_at, finished_at, new_items, total_items, status),
        )
