#!/usr/bin/env python3

import statistics as st
import time

import requests

CACHED, NOCACHE = "http://localhost:5000", "http://localhost:5010"
CAT1, CAT2 = "http://localhost:5001", "http://localhost:5003"
N = 200


def ms(fn):
    t = time.perf_counter()
    r = fn()
    return (time.perf_counter() - t) * 1000, r


def avg(xs):
    return round(st.mean(xs), 2)


out = []
def say(s=""):
    print(s)
    out.append(s)


# restock so that purchases never run out during the experiments
for i in range(1, 8):
    requests.put(f"{CAT1}/update/{i}", json={"delta_quantity": 1000})

# ---------------- Experiment 1: response time with / without caching ----------------
say("## Experiment 1: average response time (ms), %d requests each" % N)
res = {}
for name, url in (("with cache", CACHED), ("without cache", NOCACHE)):
    requests.post(f"{CACHED}/invalidate/1")  # start the cached run cold
    q = [ms(lambda i=i: requests.get(f"{url}/info/{i % 7 + 1}"))[0] for i in range(N)]
    b = [ms(lambda i=i: requests.post(f"{url}/purchase/{i % 7 + 1}"))[0] for i in range(N)]
    res[name] = (avg(q), avg(b))
say("")
say("| Configuration | query (info) | buy (purchase) |")
say("|---|---|---|")
for k, (q, b) in res.items():
    say(f"| {k} | {q} | {b} |")
gain = round((1 - res["with cache"][0] / res["without cache"][0]) * 100, 1)
say("")
say(f"Caching reduces average query latency by {gain}%. Buy requests are writes and are never served "
    "from the cache, so they are unaffected.")

# ---------------- Experiment 2: cache consistency tests ----------------
say("")
say("## Experiment 2: cache consistency tests")
checks = []


def check(name, ok):
    checks.append(ok)
    say(f"- {'PASS' if ok else 'FAIL'}: {name}")


info = lambda url, i: requests.get(f"{url}/info/{i}").json()
before = info(CACHED, 1)  # fills the cache
check("repeat query is served from cache and unchanged", info(CACHED, 1) == before)
requests.post(f"{CACHED}/purchase/1")
after = info(CACHED, 1)
check("after a buy, cached item was invalidated and shows stock-1", after["quantity"] == before["quantity"] - 1)
info(CACHED, 1)
requests.put(f"{CAT1}/update/1", json={"price": 99})
check("price update at replica 1 invalidates the cache", info(CACHED, 1)["price"] == 99)
info(CACHED, 1)
requests.put(f"{CAT2}/update/1", json={"delta_quantity": 5})
check("new-stock arrival at replica 2 invalidates the cache", info(CACHED, 1)["quantity"] == after["quantity"] + 5)
check("both catalog replicas hold identical data for all items",
      all(info(CAT1, i) == info(CAT2, i) for i in range(1, 8)))

# overhead of the consistency operations
T = 100
hit, miss, inval, write, read = [], [], [], [], []
requests.put(f"{CAT1}/update/2", json={"price": 40})
info(CACHED, 2)
for _ in range(T):
    hit.append(ms(lambda: info(CACHED, 2))[0])
for _ in range(T):
    inval.append(ms(lambda: requests.post(f"{CACHED}/invalidate/2"))[0])
    miss.append(ms(lambda: info(CACHED, 2))[0])  # first request after invalidation
for _ in range(T):
    read.append(ms(lambda: requests.get(f"{CAT1}/info/2"))[0])
    write.append(ms(lambda: requests.put(f"{CAT1}/update/2", json={"price": 40}))[0])
say("")
say("| Operation | avg latency (ms) |")
say("|---|---|")
rows = [("query, cache hit", hit), ("query, cache miss (after invalidation)", miss),
        ("invalidate request (front end)", inval),
        ("catalog read (no consistency work)", read),
        ("catalog write (invalidate + local write + replicate to peer)", write)]
for k, v in rows:
    say(f"| {k} | {avg(v)} |")
say("")
say(f"Miss penalty vs hit: +{round(avg(miss) - avg(hit), 2)} ms. "
    f"Consistency overhead of a write vs a read: +{round(avg(write) - avg(read), 2)} ms.")
say("")
say("All consistency checks passed." if all(checks) else "SOME CHECKS FAILED.")

open("docs/results.md", "w").write("# Measurement results\n\n" + "\n".join(out) + "\n")