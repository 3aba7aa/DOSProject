# Bazar.com Lab 2: Replication, Caching and Consistency

## 1. Overall design
Bazar.com is a multi-tier system of Flask microservices. The components communicate only through HTTP REST calls with JSON bodies.

```
client -> FRONT END (:5000, not replicated, in-memory cache, round-robin load balancer)
             |-- search / info (cache miss) --> CATALOG replica 1 (:5001) <--sync--> CATALOG replica 2 (:5003)
             |-- purchase ------------------> ORDER replica 1 (:5002)   <--sync--> ORDER replica 2 (:5004)
CATALOG replicas --invalidate (before every write)--> front end cache
ORDER replicas --info / update--> CATALOG replicas (round-robin)
```

- **Front end (`frontend/app.py`):** the single entry point, not replicated. It exposes `search`, `info` and `purchase`,
  load-balances requests over the replicas, and holds the in-memory cache of `info` results. The cache is part of the
  front-end process, so using it is a function call rather than a REST call.
- **Catalog replicas (`catalog/app.py`, 2 copies):** the same code runs twice, each with its own SQLite file. They hold
  7 books (title, topic, stock, price) and support query-by-subject, query-by-item and update. The three new books are
  listed under "undergraduate school". Their prices and the starting stock of 10 copies per book are my own choices,
  because the lab does not specify them.
- **Order replicas (`order/app.py`, 2 copies):** the same code runs twice, each with its own CSV order log. `purchase`
  verifies stock with a catalog replica, decrements it, and records the order.
- **Client (`client.py`):** an interactive command-line client with the commands `search <topic>`, `info <item>`,
  `purchase <item>` and `quit`.
- **Evaluation (`evaluate.py`):** runs the experiments described in section 7.

### REST interface
| Service | Endpoint | Purpose |
|---|---|---|
| front end | `GET /search/<topic>` | list the books of a topic |
| front end | `GET /info/<id>` | title, stock and price (cached) |
| front end | `POST /purchase/<id>` | buy one copy |
| front end | `POST /invalidate/<id>` | called by catalog replicas: remove an item from the cache |
| catalog | `GET /search/<topic>`, `GET /info/<id>` | queries |
| catalog | `PUT /update/<id>` | set the price and/or add or remove stock |
| catalog | `PUT /replicate/<id>` | internal: apply a write forwarded by the peer replica |
| order | `POST /purchase/<id>` | check stock, decrement it, log the order |
| order | `POST /replicate` | internal: append an order forwarded by the peer replica |

## 2. How it works
- **Load balancing:** the front end sends each request to the next replica in round-robin order: catalog replicas for
  `search` and `info`, order replicas for `purchase`. Each order replica also round-robins over the catalog replicas.
- **Caching:** an `info(item)` request first checks the cache. On a hit the answer comes from memory. On a miss the front end
  queries a catalog replica and stores the result. Purchases and updates are writes and are never served from the cache.
- **Cache consistency (server-push invalidation):** before a catalog replica writes to its database (a purchase decrement,
  arrival of new stock, or a price change), it sends `POST /invalidate/<id>` to the front end, which removes that item
  from the cache. The next query for the item therefore misses and reads the new value.
- **Replica sync:** a catalog replica that receives a write (1) invalidates the cache, (2) writes to its own database, and
  (3) forwards the same write to its peer with `PUT /replicate/<id>`. The peer also invalidates the cache before it
  applies the write. An order replica that logs an order forwards it to its peer with `POST /replicate`, so both order
  logs stay identical.
- **Purchase flow:** the order replica reads the book from a catalog replica; if the stock is 0 the purchase fails.
  Otherwise it sends an update of -1 to the same replica, writes the order to its log, forwards it to the peer, and prints
  `bought book <name>`. The catalog also refuses any update that would make the stock negative.
- **Persistence:** the catalog is stored in SQLite and the orders in a CSV file, one copy per replica.
- **Concurrency:** Flask runs in threaded mode, and locks protect the cache, the database writes and the order log.
- **Logging:** every service prints what it does (cache HIT or MISS, INVALIDATE, replicated write, bought book), and these
  logs are in `docs/output.txt` and `docs/output_docker.txt`.

## 3. Design tradeoffs
- **Cache inside the front end:** faster and simpler than a separate cache service because there is no extra network hop.
  The cost is that the cache is lost when the front end restarts and cannot be shared with other processes.
- **Per-request round-robin:** stateless and simple, but it ignores the load and speed of each replica.
- **Synchronous invalidation and replication:** this gives strong consistency, but every write waits for the invalidate call
  and for the peer replica, so writes are slower (see the results).
- **Writes forwarded as deltas** (`delta_quantity`): two replicas applying the same stock changes in different orders
  still end with the same quantity.
- **Only `info` is cached:** the lab describes caching lookup queries of stock and price. `search` results are not cached.
- **SQLite and CSV:** lightweight storage, as the lab asks, instead of a full database server.
- **Separate no-cache front end:** a second copy of the front end with `CACHE_ENABLED=0` makes the "without caching"
  measurement possible without changing the code.

## 4. Known limitations
- A query that misses between the invalidate message and the database write could re-cache the old value (a small window).
- Two replicas selling the last copy at the same instant could oversell it.
- Concurrent price updates at different replicas may end with different values, because the last write wins on each replica.
- There is no failure handling: if a replica or the front end is down, writes fail, and a restarted replica is not resynchronised.
- The cache has no size limit and no replacement policy (optional in the lab).
- Unknown item numbers are not handled and cause an error.

## 5. Possible improvements
- Add a size limit and an LRU replacement policy to the cache.
- Make one replica the primary that orders all writes, which removes the oversell and price-conflict cases.
- Add failure detection with retries, and resynchronise a replica when it restarts.
- Use least-loaded balancing, and run the services under gunicorn instead of the Flask development server.
- Validate inputs and return clear errors for unknown items.

## 6. How to run

### With Docker (Part II)
Requires Docker with Compose. From the project root:
```
docker compose down -v
docker compose up --build
```
This starts six containers: the front end (port 5000), a front end without cache for the measurements (port 5010),
the catalog replicas (ports 5001 and 5003) and the order replicas (ports 5002 and 5004). Each replica has its own data volume.
In a second terminal:
```
pip install requests
python3 client.py
```
and type commands at the `bazar>` prompt:
```
search undergraduate school
info 5
purchase 5
quit
```
To run the measurements, start from a fresh state (`docker compose down -v`, then `docker compose up --build`) and run:
```
python3 evaluate.py
```
Save the container logs with `docker compose logs --no-color > docs/output_docker.txt`, and stop with `docker compose down`.

### Without Docker (Part I)
Requires Python 3 and `pip install flask requests`. Delete any `data/` folder first so the databases start with the 7 books.
Start six processes from the project root, each in its own terminal, with these variables set in all of them:
`FRONTEND_URL=http://localhost:5000`, `CATALOG_URLS=http://localhost:5001,http://localhost:5003` and
`ORDER_URLS=http://localhost:5002,http://localhost:5004`:
```
PORT=5001 DB_PATH=data/catalog1.db PEER_URL=http://localhost:5003 python3 catalog/app.py
PORT=5003 DB_PATH=data/catalog2.db PEER_URL=http://localhost:5001 python3 catalog/app.py
PORT=5002 ORDER_LOG=data/orders1.csv PEER_URL=http://localhost:5004 python3 order/app.py
PORT=5004 ORDER_LOG=data/orders2.csv PEER_URL=http://localhost:5002 python3 order/app.py
PORT=5000 CACHE_ENABLED=1 python3 frontend/app.py
PORT=5010 CACHE_ENABLED=0 python3 frontend/app.py
```