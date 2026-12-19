import requests

HOST = "http://localhost:5000"


def search(topic):
    print(f"Search results for '{topic}':")
    for b in requests.get(f"{HOST}/search/{topic}").json():
        print(f"  [{b['id']}] {b['title']}")


def info(item):
    d = requests.get(f"{HOST}/info/{item}").json()
    print(f"Item {item}: {d['title']}\n  In stock: {d['quantity']}\n  Price:    ${d['price']:.2f}")


def purchase(item):
    r = requests.post(f"{HOST}/purchase/{item}")
    d = r.json()
    print(f"bought book {d['title']}" if r.ok else f"Purchase failed: {d['error']}")


while True:
    line = input("bazar> ").strip()
    if not line:
        continue
    cmd, _, arg = line.partition(" ")
    if cmd == "quit":
        break
    elif cmd == "search" and arg:
        search(arg)
    elif cmd == "info" and arg:
        info(arg)
    elif cmd == "purchase" and arg:
        purchase(arg)
    else:
        print("Commands: search <topic>, info <item>, purchase <item>, quit")