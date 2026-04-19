from flask import Flask, jsonify, request
import sqlite3
from scraper import scrape
from database import init_db, insert_item, get_items, get_stats, log_scrape

app = Flask(__name__)

db_path = "opportunities.db"
conn = init_db(db_path)

@app.route("/api/opportunities", methods=["GET"])
def get_opportunities():
    city = request.args.get("city")
    limit = int(request.args.get("limit", 50))
    sort_by = request.args.get("sort_by", "recent")
    try:
        items = get_items(conn, city, limit, sort_by)
        return jsonify([dict(item) for item in items])
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/stats", methods=["GET"])
def get_stats_api():
    try:
        stats = get_stats(conn)
        return jsonify(stats)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/scrape", methods=["POST"])
def scrape_api():
    try:
        started_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        new_items = 0
        total_items = 0
        items = scrape()
        for item in items:
            insert_item(conn, item)
            new_items += 1
            total_items += 1
        finished_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_scrape(conn, started_at, finished_at, new_items, total_items, "success")
        return jsonify({"message": "Scrape completed successfully"})
    except Exception as e:
        log_scrape(conn, started_at, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), 0, 0, "failed")
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(debug=True)