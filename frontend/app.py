import itertools
import os
import threading

import requests
from flask import Flask, jsonify

app = Flask(__name__)
PORT = int(os.environ.get("PORT", 5000))
CATALOG_URLS = os.environ.get("CATALOG_URLS", "http://localhost:5001,http://localhost:5003").split(",")
ORDER_URLS = os.environ.get("ORDER_URLS", "http://localhost:5002,http://localhost:5004").split(",")
CACHE_ENABLED = os.environ.get("CACHE_ENABLED", "1") == "1"

cache = {}
cache_lock = threading.Lock()


class RoundRobin:
    """Per-request round-robin load balancer."""
    def __init__(self, urls):
        self.cycle, self.lock = itertools.cycle(urls), threading.Lock()

    def next(self):
        with self.lock:
            return next(self.cycle)


catalog_lb, order_lb = RoundRobin(CATALOG_URLS), RoundRobin(ORDER_URLS)


@app.get("/search/<topic>")
def search(topic):
    server = catalog_lb.next()
    r = requests.get(f"{server}/search/{topic}")
    print(f"[{PORT}] search({topic}) -> catalog {server}: {r.json()}", flush=True)
    return jsonify(r.json()), r.status_code


@app.get("/info/<int:item_id>")
def info(item_id):
    if CACHE_ENABLED:
        with cache_lock:
            hit = cache.get(item_id)
        if hit is not None:
            print(f"[{PORT}] info({item_id}) cache HIT -> {hit}", flush=True)
            return jsonify(hit)
    server = catalog_lb.next()
    r = requests.get(f"{server}/info/{item_id}")
    data = r.json()
    if CACHE_ENABLED and r.status_code == 200:
        with cache_lock:
            cache[item_id] = data
    print(f"[{PORT}] info({item_id}) cache MISS -> catalog {server}: {data}", flush=True)
    return jsonify(data), r.status_code


@app.post("/purchase/<int:item_id>")
def purchase(item_id):
    server = order_lb.next()
    r = requests.post(f"{server}/purchase/{item_id}")
    print(f"[{PORT}] purchase({item_id}) -> order {server}: {r.json()}", flush=True)
    return jsonify(r.json()), r.status_code


@app.post("/invalidate/<int:item_id>")
def invalidate(item_id):
    with cache_lock:
        removed = cache.pop(item_id, None) is not None
    print(f"[{PORT}] INVALIDATE item={item_id} (was cached: {removed})", flush=True)
    return jsonify({"invalidated": item_id})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, threaded=True)
