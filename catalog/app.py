"""Catalog microservice: stores the four books (title, topic, stock, price) in SQLite.

REST API:
    GET /search/<topic>   -> [{"id":..,"title":..}, ...]   (query-by-subject)
    GET /info/<item_id>   -> {"title","quantity","price"}  (query-by-item)
    PUT /update/<item_id> -> body {"price":..} and/or {"delta_quantity":..}
"""
import os
import sqlite3
import threading
from flask import Flask, jsonify, request

app = Flask(__name__)
DB_PATH = os.environ.get("DB_PATH", "data/catalog.db")
lock = threading.Lock()  # serialises updates so concurrent requests stay consistent

SEED = [
    (1, "How to get a good grade in DOS in 40 minutes a day", "distributed systems", 10, 50),
    (2, "RPCs for Noobs", "distributed systems", 10, 40),
    (3, "Xen and the Art of Surviving Undergraduate School", "undergraduate school", 10, 30),
    (4, "Cooking for the Impatient Undergrad", "undergraduate school", 10, 25),
]


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    conn = db()
    conn.execute("CREATE TABLE IF NOT EXISTS books (id INTEGER PRIMARY KEY, title TEXT, "
                 "topic TEXT, quantity INTEGER, price REAL)")
    if conn.execute("SELECT COUNT(*) FROM books").fetchone()[0] == 0:
        conn.executemany("INSERT INTO books VALUES (?,?,?,?,?)", SEED)
    conn.commit()
    conn.close()


@app.get("/search/<topic>")
def search(topic):
    conn = db()
    rows = conn.execute("SELECT id, title FROM books WHERE topic=?", (topic,)).fetchall()
    conn.close()
    result = [dict(r) for r in rows]
    print(f"search topic='{topic}' -> {result}", flush=True)
    return jsonify(result)


@app.get("/info/<int:item_id>")
def info(item_id):
    conn = db()
    row = conn.execute("SELECT title, quantity, price FROM books WHERE id=?", (item_id,)).fetchone()
    conn.close()
    print(f"info item={item_id} -> {dict(row)}", flush=True)
    return jsonify(dict(row))


@app.put("/update/<int:item_id>")
def update(item_id):
    body = request.get_json()
    with lock:
        conn = db()
        row = conn.execute("SELECT quantity, price FROM books WHERE id=?", (item_id,)).fetchone()
        quantity = row["quantity"] + body.get("delta_quantity", 0)
        price = body.get("price", row["price"])
        if quantity < 0:  # stock cannot go below zero (out of stock)
            conn.close()
            return jsonify({"error": "out of stock"}), 409
        conn.execute("UPDATE books SET quantity=?, price=? WHERE id=?", (quantity, price, item_id))
        conn.commit()
        conn.close()
    print(f"update item={item_id} -> quantity={quantity} price={price}", flush=True)
    return jsonify({"quantity": quantity, "price": price})


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5001)), threaded=True)
