"""
BuilderPulse — FastAPI backend for South India real estate opportunity tracker.
"""

import logging
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from apscheduler.schedulers.background import BackgroundScheduler

from backend.database import init_db, insert_item, get_items, get_stats, log_scrape
from backend.scraper import run_scraper

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("main")

FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
START_TIME = datetime.now(timezone.utc)

scheduler = BackgroundScheduler()


def do_scrape():
    started = datetime.now(timezone.utc).isoformat()
    try:
        new_count = run_scraper(insert_item)
        total = get_stats()["total"]
        log_scrape(started, datetime.now(timezone.utc).isoformat(), new_count, total, "success")
    except Exception as e:
        logger.error(f"Scrape failed: {e}")
        log_scrape(started, datetime.now(timezone.utc).isoformat(), 0, 0, "error")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    scheduler.add_job(do_scrape, "interval", minutes=30, id="scrape")
    scheduler.start()
    logger.info("Scheduler started — scraping every 30 minutes.")
    threading.Thread(target=do_scrape, daemon=True).start()
    logger.info("Initial scrape launched in background.")
    yield
    scheduler.shutdown(wait=False)


app = FastAPI(title="BuilderPulse", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def index():
    return FileResponse(str(FRONTEND_DIR / "index.html"))


@app.get("/api/opportunities")
def opportunities(city: str = "all", limit: int = 100, sort: str = "recent"):
    items = get_items(city=city, limit=limit, sort_by=sort)
    # Map DB fields to what the frontend app.js expects
    mapped = []
    for item in items:
        mapped.append({
            "username": item.get("source", ""),
            "content": item.get("title", "") + (
                (" — " + item["summary"]) if item.get("summary") else ""
            ),
            "url": item.get("url", ""),
            "city": item.get("city", ""),
            "timestamp": item.get("published_at", item.get("scraped_at", "")),
            "relevance_score": item.get("relevance_score", 0),
            "scraped_at": item.get("scraped_at", ""),
        })
    return {"opportunities": mapped, "count": len(mapped)}


@app.get("/api/stats")
def stats():
    return get_stats()


@app.post("/api/scrape")
def trigger_scrape():
    threading.Thread(target=do_scrape, daemon=True).start()
    return {"status": "started", "message": "Scrape started in background."}


@app.get("/api/health")
def health():
    uptime = (datetime.now(timezone.utc) - START_TIME).total_seconds()
    return {
        "status": "ok",
        "db_count": get_stats()["total"],
        "uptime_seconds": round(uptime),
    }


if __name__ == "__main__":
    import os
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("backend.main:app", host="0.0.0.0", port=port, reload=False)
