import os
from functools import wraps

import psycopg
from psycopg.rows import dict_row
from psycopg.errors import UniqueViolation
from flask import Flask, jsonify, request, session
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)

# Set SECRET_KEY in Render's Environment settings before deploying.
secret_key = os.environ.get("SECRET_KEY")
if not secret_key:
    raise RuntimeError("SECRET_KEY is not set. Add a strong secret in Render Environment settings.")
app.secret_key = secret_key

# Set FRONTEND_ORIGIN to the deployed frontend URL in Render.
FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", "http://127.0.0.1:5500")

# Flask session cookies must be secure for the hosted HTTPS website.
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_SAMESITE="None",
)

@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = FRONTEND_ORIGIN
    response.headers["Access-Control-Allow-Credentials"] = "true"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    response.headers["Vary"] = "Origin"
    return response


def get_db():
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not set. Add your Render PostgreSQL URL to Environment.")
    return psycopg.connect(database_url, row_factory=dict_row)


def create_database():
    # This creates the tables in the Render PostgreSQL database.
    # It does not copy the old local SQLite records.
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id BIGSERIAL PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS foods (
                id BIGSERIAL PRIMARY KEY,
                name TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                expiry_date TEXT NOT NULL,
                user_id BIGINT REFERENCES users(id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS donations (
                id BIGSERIAL PRIMARY KEY,
                food_name TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                location TEXT NOT NULL,
                user_id BIGINT REFERENCES users(id)
            )
        """)


create_database()


def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Please login first"}), 401
        return function(*args, **kwargs)
    return wrapper


@app.route("/")
def home():
    return "FoodSaver Backend is Running!"


@app.route("/foods", methods=["GET"])
@login_required
def get_foods():
    with get_db() as conn:
        foods = conn.execute(
            "SELECT * FROM foods WHERE user_id = %s ORDER BY id",
            (session["user_id"],)
        ).fetchall()
    return jsonify(foods)


@app.route("/foods", methods=["POST"])
@login_required
def add_food():
    data = request.get_json(silent=True) or {}
    if not data.get("name") or not data.get("expiryDate"):
        return jsonify({"error": "Missing food details"}), 400

    try:
        quantity = int(data.get("quantity"))
        if quantity <= 0:
            raise ValueError()
    except (ValueError, TypeError):
        return jsonify({"error": "Quantity must be a positive number"}), 400

    with get_db() as conn:
        conn.execute(
            """INSERT INTO foods (name, quantity, expiry_date, user_id)
               VALUES (%s, %s, %s, %s)""",
            (data["name"], quantity, data["expiryDate"], session["user_id"])
        )
    return jsonify({"message": "Food added successfully"}), 201


@app.route("/foods/<int:food_id>", methods=["PUT"])
@login_required
def update_food(food_id):
    data = request.get_json(silent=True) or {}
    if not data.get("name") or not data.get("expiryDate"):
        return jsonify({"error": "Missing food details"}), 400

    try:
        quantity = int(data.get("quantity"))
        if quantity <= 0:
            raise ValueError()
    except (ValueError, TypeError):
        return jsonify({"error": "Quantity must be a positive number"}), 400

    with get_db() as conn:
        result = conn.execute(
            """UPDATE foods SET name = %s, quantity = %s, expiry_date = %s
               WHERE id = %s AND user_id = %s""",
            (data["name"], quantity, data["expiryDate"], food_id, session["user_id"])
        )

    if result.rowcount == 0:
        return jsonify({"error": "Food not found"}), 404
    return jsonify({"message": "Food updated successfully"})


@app.route("/foods/<int:food_id>", methods=["DELETE"])
@login_required
def delete_food(food_id):
    with get_db() as conn:
        result = conn.execute(
            "DELETE FROM foods WHERE id = %s AND user_id = %s",
            (food_id, session["user_id"])
        )

    if result.rowcount == 0:
        return jsonify({"error": "Food not found"}), 404
    return jsonify({"message": "Food deleted successfully"})


@app.route("/donations", methods=["GET"])
@login_required
def get_donations():
    with get_db() as conn:
        donations = conn.execute(
            "SELECT * FROM donations WHERE user_id = %s ORDER BY id",
            (session["user_id"],)
        ).fetchall()
    return jsonify(donations)


@app.route("/donations", methods=["POST"])
@login_required
def add_donation():
    data = request.get_json(silent=True) or {}
    if not data.get("foodName") or not data.get("location"):
        return jsonify({"error": "Missing donation details"}), 400

    try:
        quantity = int(data.get("quantity"))
        if quantity <= 0:
            raise ValueError()
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid quantity"}), 400

    with get_db() as conn:
        conn.execute(
            """INSERT INTO donations (food_name, quantity, location, user_id)
               VALUES (%s, %s, %s, %s)""",
            (data["foodName"], quantity, data["location"], session["user_id"])
        )

    return jsonify({"message": "Donation saved successfully"}), 201


@app.route("/signup", methods=["POST"])
def signup():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not name or not email or len(password) < 8:
        return jsonify({
            "error": "Enter all details. Password must be at least 8 characters."
        }), 400

    hashed_password = generate_password_hash(password)

    try:
        with get_db() as conn:
            conn.execute(
                "INSERT INTO users (name, email, password) VALUES (%s, %s, %s)",
                (name, email, hashed_password)
            )
    except UniqueViolation:
        return jsonify({"error": "Email already registered"}), 409

    return jsonify({"message": "Account created successfully"}), 201


@app.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    with get_db() as conn:
        user = conn.execute(
            "SELECT * FROM users WHERE email = %s",
            (email,)
        ).fetchone()

    if user is None or not check_password_hash(user["password"], password):
        return jsonify({"error": "Invalid email or password"}), 401

    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    return jsonify({"message": "Login successful", "name": user["name"]})


if __name__ == "__main__":
    app.run(debug=False, port=5001)
