from flask import Flask, jsonify, request, session
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "temporary-local-key")
@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "http://127.0.0.1:5500"
    response.headers["Access-Control-Allow-Credentials"] = "true"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    return response
def get_db():
    conn = sqlite3.connect("foodsaver.db")
    conn.row_factory = sqlite3.Row
    return conn

def create_database():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS foods (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            expiry_date TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS donations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            food_name TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            location TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)
    food_columns = [row["name"] for row in conn.execute("PRAGMA table_info(foods)").fetchall()]
    donation_columns = [row["name"] for row in conn.execute("PRAGMA table_info(donations)").fetchall()]

    if "user_id" not in food_columns:
        conn.execute("ALTER TABLE foods ADD COLUMN user_id INTEGER REFERENCES users(id)")

    if "user_id" not in donation_columns:
        conn.execute("ALTER TABLE donations ADD COLUMN user_id INTEGER REFERENCES users(id)")

    conn.execute("UPDATE foods SET user_id = (SELECT id FROM users ORDER BY id LIMIT 1) WHERE user_id IS NULL")
    conn.execute("UPDATE donations SET user_id = (SELECT id FROM users ORDER BY id LIMIT 1) WHERE user_id IS NULL")

    conn.commit()
    conn.close()
create_database()
def login_required(function):
    from functools import wraps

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
    conn = get_db()
    foods = conn.execute(
        "SELECT * FROM foods WHERE user_id = ?",
        (session["user_id"],)
    ).fetchall()
    conn.close()
    return jsonify([dict(food) for food in foods])
@app.route("/foods", methods=["POST"])
@login_required
def add_food():
    data = request.get_json()
    if not data or not data.get("name") or not data.get("expiryDate"):
        return jsonify({"error": "Missing food details"}), 400

    try:
        quantity = int(data["quantity"])
        if quantity <= 0:
            raise ValueError()
    except (ValueError, TypeError):
        return jsonify({"error": "Quantity must be a positive number"}), 400

    conn = get_db()
    conn.execute(
    "INSERT INTO foods (name, quantity, expiry_date, user_id) VALUES (?, ?, ?, ?)",
    (data["name"], quantity, data["expiryDate"], session["user_id"])
)
    conn.commit()
    conn.close()
    return jsonify({"message": "Food added successfully"}), 201

@app.route("/foods/<int:food_id>", methods=["PUT"])
@login_required
def update_food(food_id):
    data = request.get_json()
    if not data or not data.get("name") or not data.get("expiryDate"):
        return jsonify({"error": "Missing food details"}), 400

    try:
        quantity = int(data["quantity"])
        if quantity <= 0:
            raise ValueError()
    except (ValueError, TypeError):
        return jsonify({"error": "Quantity must be a positive number"}), 400

    conn = get_db()
    result = conn.execute(
       "UPDATE foods SET name=?, quantity=?, expiry_date=? WHERE id=? AND user_id=?",
(data["name"], quantity, data["expiryDate"], food_id, session["user_id"])
    )
    conn.commit()
    conn.close()

    if result.rowcount == 0:
        return jsonify({"error": "Food not found"}), 404
    return jsonify({"message": "Food updated successfully"})

@app.route("/foods/<int:food_id>", methods=["DELETE"])
@login_required
def delete_food(food_id):
    conn = get_db()
    result = conn.execute(
    "DELETE FROM foods WHERE id=? AND user_id=?",
    (food_id, session["user_id"])
)
    conn.commit()
    conn.close()

    if result.rowcount == 0:
        return jsonify({"error": "Food not found"}), 404
    return jsonify({"message": "Food deleted successfully"})
@app.route("/donations", methods=["GET"])
@login_required
def get_donations():
    conn = get_db()
    donations = conn.execute(
    "SELECT * FROM donations WHERE user_id = ?",
    (session["user_id"],)
).fetchall()
    conn.close()
    return jsonify([dict(donation) for donation in donations])


@app.route("/donations", methods=["POST"])
@login_required
def add_donation():
    data = request.get_json()

    if not data or not data.get("foodName") or not data.get("location"):
        return jsonify({"error": "Missing donation details"}), 400

    try:
        quantity = int(data["quantity"])
        if quantity <= 0:
            raise ValueError()
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid quantity"}), 400

    conn = get_db()
    conn.execute(
    "INSERT INTO donations (food_name, quantity, location, user_id) VALUES (?, ?, ?, ?)",
    (data["foodName"], quantity, data["location"], session["user_id"])
)
    conn.commit()
    conn.close()

    return jsonify({"message": "Donation saved successfully"}), 201

@app.route("/signup", methods=["POST"])
def signup():
    data = request.get_json()

    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not name or not email or len(password) < 8:
        return jsonify({"error": "Enter all details. Password must be at least 8 characters."}), 400

    hashed_password = generate_password_hash(password)

    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
            (name, email, hashed_password)
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"error": "Email already registered"}), 409

    conn.close()
    return jsonify({"message": "Account created successfully"}), 201


@app.route("/login", methods=["POST"])
def login():
    data = request.get_json()

    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    conn = get_db()
    user = conn.execute(
        "SELECT * FROM users WHERE email = ?", (email,)
    ).fetchone()
    conn.close()

    if user is None or not check_password_hash(user["password"], password):
        return jsonify({"error": "Invalid email or password"}), 401

    session["user_id"] = user["id"]
    session["user_name"] = user["name"]

    return jsonify({"message": "Login successful", "name": user["name"]})


if __name__ == "__main__":
    app.run(debug=False, port=5001)
