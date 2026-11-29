import os
import hmac
import secrets
import logging
import psycopg2

from flask import Flask, jsonify, request, session
from datetime import timedelta

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

SESSION_SECRET = os.environ.get("SESSION_SECRET")
if not SESSION_SECRET:
    raise RuntimeError("SESSION_SECRET is missing")

app.secret_key = SESSION_SECRET

FRONTEND_ORIGIN = "https://device-hub-qrhv.onrender.com"

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_SAMESITE="None",
    SESSION_COOKIE_NAME="device_hub_session",
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
    MAX_CONTENT_LENGTH=16 * 1024
)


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
                    consent BOOLEAN NOT NULL DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            cur.execute("""
                ALTER TABLE connection_requests
                ADD COLUMN IF NOT EXISTS consent
                BOOLEAN NOT NULL DEFAULT FALSE
            """)

        conn.commit()

    finally:
        conn.close()


@app.after_request
def add_cors(response):
    origin = request.headers.get("Origin")

    if origin == FRONTEND_ORIGIN:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Allow-Headers"] = (
            "Content-Type, X-CSRF-Token"
        )
        response.headers["Access-Control-Allow-Methods"] = (
            "GET, POST, OPTIONS"
        )
        response.headers["Vary"] = "Origin"

    return response


def valid_origin():
    return request.headers.get("Origin") == FRONTEND_ORIGIN


def admin_required():
    return session.get("admin_authenticated") is True


def csrf_required():
    supplied = request.headers.get("X-CSRF-Token", "")
    expected = session.get("csrf_token", "")

    return bool(expected) and hmac.compare_digest(
        supplied.encode(),
        expected.encode()
    )


@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "name": "DEVICE HUB BACKEND",
        "status": "online"
    })


@app.route("/health", methods=["GET"])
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


@app.route("/api/requests", methods=["POST", "OPTIONS"])
def create_request():

    if request.method == "OPTIONS":
        return "", 204

    if not valid_origin():
        return jsonify({"error": "Invalid origin"}), 403

    data = request.get_json(silent=True) or {}

    device_name = str(
        data.get("device_name", "")
    ).strip()

    consent = data.get("consent")

    if not device_name or len(device_name) > 100:
        return jsonify({
            "error": "Device name must be 1-100 characters"
        }), 400

    if consent is not True:
        return jsonify({
            "error": "Device owner consent is required"
        }), 400

    conn = get_db()

    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO connection_requests
                (device_name, consent)
                VALUES (%s, %s)
                RETURNING id, status, created_at
            """, (device_name, True))

            row = cur.fetchone()

        conn.commit()

        return jsonify({
            "id": row[0],
            "status": row[1],
            "created_at": row[2].isoformat()
        }), 201

    finally:
        conn.close()


@app.route("/api/admin/login", methods=["POST", "OPTIONS"])
def admin_login():

    if request.method == "OPTIONS":
        return "", 204

    if not valid_origin():
        return jsonify({"error": "Invalid origin"}), 403

    data = request.get_json(silent=True) or {}

    supplied = str(data.get("secret", ""))
    expected = os.environ.get("ADMIN_SECRET", "")

    if not expected or not hmac.compare_digest(
        supplied.encode(),
        expected.encode()
    ):
        return jsonify({
            "error": "Invalid credentials"
        }), 401

    session.clear()

    session["admin_authenticated"] = True
    session["csrf_token"] = secrets.token_urlsafe(32)
    session.permanent = True

    return jsonify({
        "status": "logged_in",
        "csrf_token": session["csrf_token"]
    })


@app.route("/api/admin/requests", methods=["GET", "OPTIONS"])
def list_requests():

    if request.method == "OPTIONS":
        return "", 204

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


@app.route(
    "/api/admin/requests/<int:request_id>/decision",
    methods=["POST", "OPTIONS"]
)
def decide_request(request_id):

    if request.method == "OPTIONS":
        return "", 204

    if not valid_origin():
        return jsonify({"error": "Invalid origin"}), 403

    if not admin_required() or not csrf_required():
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json(silent=True) or {}
    decision = data.get("decision")

    if decision not in ("approved", "denied"):
        return jsonify({
            "error": "Invalid decision"
        }), 400

    conn = get_db()

    try:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE connection_requests
                SET status = %s
                WHERE id = %s
                AND status = 'pending'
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


@app.route("/api/admin/logout", methods=["POST", "OPTIONS"])
def admin_logout():

    if request.method == "OPTIONS":
        return "", 204

    if not valid_origin():
        return jsonify({"error": "Invalid origin"}), 403

    if not admin_required() or not csrf_required():
        return jsonify({"error": "Unauthorized"}), 401

    session.clear()

    return jsonify({
        "status": "logged_out"
    })


try:
    init_db()
    app.logger.info("Database initialized successfully")

except Exception:
    app.logger.exception("Database initialization failed")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
    
