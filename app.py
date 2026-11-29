
import os
import hmac
import logging
import psycopg2

from flask import Flask, jsonify, request

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)


def get_db():
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is missing")
    return psycopg2.connect(database_url)


def init_db():
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS connection_requests (
                    id SERIAL PRIMARY KEY,
                    device_name VARCHAR(100) NOT NULL,
                    status VARCHAR(20) NOT NULL DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
        conn.commit()
    finally:
        conn.close()


def admin_required():
    expected = os.environ.get("ADMIN_SECRET", "")
    supplied = request.headers.get("X-Admin-Key", "")

    return bool(expected) and hmac.compare_digest(
        expected.encode(),
        supplied.encode()
    )


@app.route("/")
def home():
    return jsonify({
        "name": "DEVICE HUB BACKEND",
        "status": "online"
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
        return jsonify({"status": "error"}), 503


@app.route("/api/requests", methods=["POST"])
def create_request():
    data = request.get_json(silent=True) or {}
    device_name = str(data.get("device_name", "")).strip()

    if not device_name or len(device_name) > 100:
        return jsonify({
            "error": "A device name (1-100 characters) is required"
        }), 400

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO connection_requests (device_name)
                VALUES (%s)
                RETURNING id, status, created_at
            """, (device_name,))
            row = cur.fetchone()

        conn.commit()

        return jsonify({
            "id": row[0],
            "status": row[1],
            "created_at": row[2].isoformat()
        }), 201
    finally:
        conn.close()


@app.route("/api/admin/requests", methods=["GET"])
def list_requests():
    if not admin_required():
        return jsonify({"error": "Unauthorized"}), 401

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, device_name, status, created_at
                FROM connection_requests
                ORDER BY id DESC
                LIMIT 100
            """)
            rows = cur.fetchall()

        return jsonify({
            "requests": [
                {
                    "id": row[0],
                    "device_name": row[1],
                    "status": row[2],
                    "created_at": row[3].isoformat()
                }
                for row in rows
            ]
        })
    finally:
        conn.close()


@app.route("/api/admin/requests/<int:request_id>/decision",
           methods=["POST"])
def decide_request(request_id):
    if not admin_required():
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json(silent=True) or {}
    decision = data.get("decision")

    if decision not in ("approved", "denied"):
        return jsonify({
            "error": "Decision must be approved or denied"
        }), 400

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE connection_requests
                SET status = %s
                WHERE id = %s AND status = 'pending'
                RETURNING id, status
            """, (decision, request_id))
            row = cur.fetchone()

        conn.commit()

        if row is None:
            return jsonify({
                "error": "Request not found or already decided"
            }), 404

        return jsonify({
            "id": row[0],
            "status": row[1]
        })
    finally:
        conn.close()


try:
    init_db()
    app.logger.info("Database initialized")
except Exception:
    app.logger.exception("Database initialization failed")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
    
