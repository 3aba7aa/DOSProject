import csv
import itertools
import os
import threading

import requests
from flask import Flask, jsonify, request

app = Flask(__name__)
PORT = int(os.environ.get("PORT", 5002))
CATALOG_URLS = os.environ.get("CATALOG_URLS", "http://localhost:5001,http://localhost:5003").split(",")
PEER_URL = os.environ.get("PEER_URL", "http://localhost:5004")
ORDER_LOG = os.environ.get("ORDER_LOG", "data/orders1.csv")
lock = threading.Lock()
_rr = itertools.cycle(CATALOG_URLS)


def next_catalog():
    with lock:
        return next(_rr)


def log_order(item_id, title):
    with lock:
        os.makedirs(os.path.dirname(ORDER_LOG) or ".", exist_ok=True)
        with open(ORDER_LOG, "a", newline="") as f:
            csv.writer(f).writerow([item_id, title])


@app.post("/purchase/<int:item_id>")
def purchase(item_id):
    catalog = next_catalog()  # load-balance over catalog replicas
    item = requests.get(f"{catalog}/info/{item_id}").json()
    if item["quantity"] <= 0:
        print(f"[{PORT}] purchase failed: '{item['title']}' out of stock", flush=True)
        return jsonify({"success": False, "error": "out of stock"}), 409
    r = requests.put(f"{catalog}/update/{item_id}", json={"delta_quantity": -1})
    if r.status_code != 200:
        print(f"[{PORT}] purchase failed: '{item['title']}' out of stock", flush=True)
        return jsonify({"success": False, "error": "out of stock"}), 409
    log_order(item_id, item["title"])
    requests.post(f"{PEER_URL}/replicate", json={"item_id": item_id, "title": item["title"]})
    print(f"[{PORT}] bought book {item['title']} (via catalog {catalog})", flush=True)
    return jsonify({"success": True, "title": item["title"]})


@app.post("/replicate")
def replicate():
    body = request.get_json()
    log_order(body["item_id"], body["title"])
    print(f"[{PORT}] replicated order: {body['title']}", flush=True)
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, threaded=True)
