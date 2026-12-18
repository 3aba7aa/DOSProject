import os
import sqlite3
import threading

import requests
from flask import Flask, jsonify, request

app = Flask(__name__)
DB_PATH = os.environ.get("DB_PATH", "data/catalog1.db")
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:5000")
PEER_URL = os.environ.get("PEER_URL", "http://localhost:5003")
lock = threading.Lock()

SEED = [
    (1, "How to get a good grade in DOS in 40 minutes a day", "distributed systems", 10, 50),
    (2, "RPCs for Noobs", "distributed systems", 10, 40),
    (3, "Xen and the Art of Surviving Undergraduate School", "undergraduate school", 10, 30),
    (4, "Cooking for the Impatient Undergrad", "undergraduate school", 10, 25),
    (5, "How to finish Project 3 on time", "undergraduate school", 10, 35),
    (6, "Why theory classes are so hard", "undergraduate school", 10, 20),
    (7, "Spring in the Pioneer Valley", "undergraduate school", 10, 45),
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


def invalidate(item_id):
    requests.post(f"{FRONTEND_URL}/invalidate/{item_id}", timeout=5)


def write(item_id, body, check_stock):
    with lock:
        conn = db()
        row = conn.execute("SELECT quantity, price FROM books WHERE id=?", (item_id,)).fetchone()
        quantity = row["quantity"] + body.get("delta_quantity", 0)
        price = body.get("price", row["price"])
        if check_stock and quantity < 0:
            conn.close()
            return None
        invalidate(item_id)
        conn.execute("UPDATE books SET quantity=?, price=? WHERE id=?", (quantity, price, item_id))
        conn.commit()
        conn.close()
        return quantity, price


@app.get("/search/<topic>")
def search(topic):
    conn = db()
    rows = conn.execute("SELECT id, title FROM books WHERE topic=?", (topic,)).fetchall()
    conn.close()
    result = [dict(r) for r in rows]
    print(f"[{PORT}] search topic='{topic}' -> {len(result)} books", flush=True)
    return jsonify(result)


@app.get("/info/<int:item_id>")
def info(item_id):
    conn = db()
    row = conn.execute("SELECT title, quantity, price FROM books WHERE id=?", (item_id,)).fetchone()
    conn.close()
    print(f"[{PORT}] info item={item_id} -> {dict(row)}", flush=True)
    return jsonify(dict(row))


@app.put("/update/<int:item_id>")
def update(item_id):
    body = request.get_json()
    result = write(item_id, body, check_stock=True)
    if result is None:
        return jsonify({"error": "out of stock"}), 409
    quantity, price = result
    print(f"[{PORT}] update item={item_id} {body} -> quantity={quantity} price={price} "
          f"(cache invalidated, forwarding to peer)", flush=True)
    requests.put(f"{PEER_URL}/replicate/{item_id}", json=body, timeout=5)  # replica sync
    return jsonify({"quantity": quantity, "price": price})


@app.put("/replicate/<int:item_id>")
def replicate(item_id):
    body = request.get_json()
    quantity, price = write(item_id, body, check_stock=False)
    print(f"[{PORT}] replicated write item={item_id} {body} -> quantity={quantity} price={price}",
          flush=True)
    return jsonify({"quantity": quantity, "price": price})


init_db()
PORT = int(os.environ.get("PORT", 5001))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, threaded=True)