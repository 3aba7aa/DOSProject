"""Front-end microservice: search(topic), info(item_number), purchase(item_number).
search/info are forwarded to the catalog server, purchase to the order server."""
import os

import requests
from flask import Flask, jsonify

app = Flask(__name__)
CATALOG_URL = os.environ.get("CATALOG_URL", "http://localhost:5001")
ORDER_URL = os.environ.get("ORDER_URL", "http://localhost:5002")


@app.get("/search/<topic>")
def search(topic):
    r = requests.get(f"{CATALOG_URL}/search/{topic}")
    print(f"search({topic}) -> {r.json()}", flush=True)
    return jsonify(r.json()), r.status_code


@app.get("/info/<int:item_id>")
def info(item_id):
    r = requests.get(f"{CATALOG_URL}/info/{item_id}")
    print(f"info({item_id}) -> {r.json()}", flush=True)
    return jsonify(r.json()), r.status_code


@app.post("/purchase/<int:item_id>")
def purchase(item_id):
    r = requests.post(f"{ORDER_URL}/purchase/{item_id}")
    print(f"purchase({item_id}) -> {r.json()}", flush=True)
    return jsonify(r.json()), r.status_code


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), threaded=True)
