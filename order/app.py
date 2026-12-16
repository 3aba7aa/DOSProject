"""Order microservice: purchase(item_number).

Queries the catalog to verify the item is in stock, decrements the stock by one
via the catalog's update call, and records the order in a persistent CSV file.
REST API:
    POST /purchase/<item_id>
"""
import csv
import os
import threading

import requests
from flask import Flask, jsonify

app = Flask(__name__)
CATALOG_URL = os.environ.get("CATALOG_URL", "http://localhost:5001")
ORDER_LOG = os.environ.get("ORDER_LOG", "data/orders.csv")
lock = threading.Lock()


@app.post("/purchase/<int:item_id>")
def purchase(item_id):
    item = requests.get(f"{CATALOG_URL}/info/{item_id}").json()   # query catalog
    if item["quantity"] <= 0:
        print(f"purchase failed: '{item['title']}' is out of stock", flush=True)
        return jsonify({"success": False, "error": "out of stock"}), 409

    r = requests.put(f"{CATALOG_URL}/update/{item_id}", json={"delta_quantity": -1})  # update catalog
    if r.status_code != 200:
        print(f"purchase failed: '{item['title']}' is out of stock", flush=True)
        return jsonify({"success": False, "error": "out of stock"}), 409

    with lock:  # append the order to the persistent log
        os.makedirs(os.path.dirname(ORDER_LOG) or ".", exist_ok=True)
        with open(ORDER_LOG, "a", newline="") as f:
            csv.writer(f).writerow([item_id, item["title"]])
    print(f"bought book {item['title']}", flush=True)
    return jsonify({"success": True, "title": item["title"]})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5002)), threaded=True)
