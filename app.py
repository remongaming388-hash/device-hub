
import os
import psycopg2
from flask import Flask, jsonify

app = Flask(__name__)

def get_db():
    database_url = os.environ.get("DATABASE_URL")

    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured")

    return psycopg2.connect(database_url)

def init_db():
    conn = get_db()

    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS connection_requests (
                    id SERIAL PRIMARY KEY,
                    device_name VARCHAR(100),
                    status VARCHAR(20) NOT NULL DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
        conn.commit()
    finally:
        conn.close()

@app.route("/")
def home():
    return jsonify({
        "name": "DEVICE HUB BACKEND",
        "status": "online",
        "database": "configured"
    })

@app.route("/health")
def health():
    try:
        conn = get_db()
        conn.close()
        return jsonify({
            "status": "ok",
            "database": "connected"
        })
    except Exception:
        app.logger.exception("Database health check failed")
        return jsonify({
            "status": "error",
            "database": "unavailable"
        }), 503

try:
    init_db()
    app.logger.info("Database table initialized")
except Exception:
    app.logger.exception("Database initialization failed")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
    
