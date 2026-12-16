#!/usr/bin/env python3
"""Command-line client.  Usage:
    python3 client.py search "distributed systems"
    python3 client.py info 2
    python3 client.py purchase 2
"""
import sys

import requests

HOST = "http://localhost:5000"
cmd, arg = sys.argv[1], sys.argv[2]

if cmd == "search":
    print(f"Search results for '{arg}':")
    for b in requests.get(f"{HOST}/search/{arg}").json():
        print(f"  [{b['id']}] {b['title']}")
elif cmd == "info":
    d = requests.get(f"{HOST}/info/{arg}").json()
    print(f"Item {arg}: {d['title']}\n  In stock: {d['quantity']}\n  Price:    ${d['price']:.2f}")
elif cmd == "purchase":
    r = requests.post(f"{HOST}/purchase/{arg}")
    d = r.json()
    print(f"bought book {d['title']}" if r.ok else f"Purchase failed: {d['error']}")
