# Bazar.com – Design Document

## 1. Overall design
Bazar.com is a two-tier system built from three Flask microservices. Each runs as its own process
(its own Docker container) and they communicate only through HTTP REST calls that return JSON.

- **Front end (port 5000):** `GET /search/<topic>`, `GET /info/<id>`, `POST /purchase/<id>`.
  It forwards search/info to the catalog server and purchase to the order server.
- **Catalog server (port 5001):** keeps title, topic, stock and price for the four books in SQLite.
  `GET /search/<topic>` (query-by-subject), `GET /info/<id>` (query-by-item), `PUT /update/<id>`
  (change price and/or add or subtract stock via `{"price":..}` / `{"delta_quantity":..}`).
- **Order server (port 5002):** `POST /purchase/<id>`. Keeps the order log in a CSV file.

```
client -> front end --search/info--> catalog
                    --purchase-----> order --query/update--> catalog
```

## 2. How it works
- **search / info:** the front end calls the catalog, which reads SQLite and returns JSON
  (`[{"id","title"}]` for search, `{"title","quantity","price"}` for info).
- **purchase:** the order server queries the catalog (`/info/<id>`); if stock is 0 the purchase fails
  ("out of stock"). Otherwise it calls the catalog `update` with `delta_quantity = -1`, appends the order
  to `orders.csv`, and prints `bought book <name>`.
- **Concurrency:** Flask runs threaded, so requests are served concurrently without explicit thread code.
  Catalog updates are serialised with a lock, and stock can never go below zero.
- **Persistence:** the catalog is stored in SQLite and orders in a CSV file, each on a Docker volume.
  The four books (10 copies each) are inserted on first start.
- **Logging:** each service prints what it does; the client prints results in a formatted way.
  See `docs/output.txt`.

## 3. Design tradeoffs
- Lightweight Flask and REST instead of a heavyweight framework, as the lab asks.
- SQLite for the catalog (updates are read-modify-write) and a plain CSV for the append-only order log
  instead of a heavyweight database.
- The order server checks stock first, then decrements (as the spec describes). Because another buyer could
  take the last copy between those two steps, the catalog also refuses an update that would make stock negative.
- Synchronous HTTP calls keep the design simple, at the cost of extra latency per purchase.

## 4. Known limitations
- The stock decrement and the order-log write are not one atomic operation; a crash between them would lose a record.
- There is no error handling for unknown item numbers or for a backend service being down.
- Use only a single instance of each service (the locks are per process).

## 5. Possible improvements
- Replicate services behind a load balancer using a shared database with transactions.
- Add input validation and error responses, and retries when a service is unreachable.
- Cache search/info results in the front end.

## 6. How to run
```
docker compose up --build            # starts front end :5000, catalog :5001, order :5002
python3 client.py search "distributed systems"
python3 client.py info 2
python3 client.py purchase 2
docker compose down                  # stop
```
To run on different machines, set the `CATALOG_URL` / `ORDER_URL` environment variables
(see `docker-compose.yml`).
