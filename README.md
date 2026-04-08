# 📡 Distributed Real-Time Stock Price Aggregation System

A fully working distributed computing project in pure Python — no Docker, no Redis, no RabbitMQ.

---

## Architecture

```
  ┌──────────────────────────────────────────────────────────────────┐
  │                  Distributed Stock Feed System                   │
  └──────────────────────────────────────────────────────────────────┘

  [node-alpha :8001]  ──┐
  [node-beta  :8002]  ──┤──▶  [Aggregator :9000]  ──▶  [Streamlit Dashboard]
  [node-gamma :8003]  ──┤         ▲
  [node-delta :8004]  ──┘         │
                              asyncio.gather()
                           (concurrent HTTP polls, 2s interval)
```

### Components

| Component | File | Role |
|---|---|---|
| Data Nodes (×4) | `nodes/node.py` | Simulate stock price feeds independently |
| Aggregator | `aggregator/aggregator.py` | Collect, compute, and cache aggregated prices |
| Dashboard | `dashboard/dashboard.py` | Real-time Streamlit visualization |
| Config | `shared/config.py` | Shared symbols, ports, tuning params |
| Launcher | `launch.py` | One-command startup for all backend services |

---

## Quickstart

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Option A — One-command launch (recommended)

```bash
# Terminal 1: start all nodes + aggregator
python launch.py

# Terminal 2: start the dashboard
streamlit run dashboard/dashboard.py
```

### 2. Option B — Manual launch (for full visibility)

```bash
# Terminal 1
python nodes/node.py --port 8001 --node-id node-alpha

# Terminal 2
python nodes/node.py --port 8002 --node-id node-beta --volatility 0.005

# Terminal 3
python nodes/node.py --port 8003 --node-id node-gamma --volatility 0.003

# Terminal 4
python nodes/node.py --port 8004 --node-id node-delta --volatility 0.006

# Terminal 5
python aggregator/aggregator.py

# Terminal 6
streamlit run dashboard/dashboard.py
```

Open your browser: **http://localhost:8501**

---

## API Reference

### Node endpoints (e.g. :8001)

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Node liveness check |
| GET | `/prices` | All symbols with current prices |
| GET | `/prices/{symbol}` | Single symbol price |
| GET | `/info` | Node metadata |

### Aggregator endpoints (:9000)

| Method | Path | Description |
|---|---|---|
| GET | `/health` | System health + uptime |
| GET | `/nodes` | All node statuses + latencies |
| GET | `/prices` | Latest aggregated prices (all symbols) |
| GET | `/prices/{symbol}` | Latest aggregated price for one symbol |
| GET | `/history/{symbol}?limit=60` | Rolling history (avg/min/max) |
| GET | `/summary` | Full market snapshot + node statuses + system stats |

---

## Price Engine — GBM + Extras

Each node runs an independent price engine:

```
new_price = old_price × (1 + drift + shock + mean_reversion + jump + intraday_wave)
```

| Component | Description |
|---|---|
| `drift` | Slow directional bias; randomly reverses ~2% of ticks |
| `shock` | `N(0, σ)` Gaussian noise; `σ` = volatility arg |
| `mean_reversion` | Pulls price toward base when deviation exceeds 15% |
| `jump` | 0.5% chance of ±1–3% instantaneous shock (news/earnings sim) |
| `intraday_wave` | `sin(tick/30)` oscillation for cosmetic realism |

Each node has a **different volatility** setting, so they produce slightly different prices — creating observable spread in the aggregator.

---

## Concepts Demonstrated

| Concept | Where |
|---|---|
| **Distributed Nodes** | 4 FastAPI services on separate ports |
| **RPC (HTTP-based)** | Aggregator → nodes via `httpx` HTTP GET |
| **Concurrency** | `asyncio.gather()` polls all nodes simultaneously |
| **Fault Tolerance** | Per-node try/except; failed nodes return `None` |
| **Partial Failures** | If 1–3 nodes are down, system aggregates from survivors |
| **Eventual Consistency** | History re-converges when a node comes back online |
| **Scalability** | Add nodes by editing `NODES` list in `shared/config.py` |
| **Observability** | Per-node latency, error count, last-seen timestamp |
| **Rolling History** | `deque(maxlen=60)` per symbol in aggregator memory |

---

## Fault Tolerance Demo

Kill any node mid-run to observe graceful degradation:

```bash
# Find the PID of node-beta
lsof -i :8002

# Kill it
kill <PID>
```

Watch the dashboard — node-beta goes **OFFLINE**, spreads narrow (fewer sources), 
but the system keeps running with the remaining nodes. Restart node-beta and it 
rejoins automatically on the next poll.

---

## Customization

**Add a new node:**
```python
# shared/config.py
NODES = [
    ...
    {"id": "node-epsilon", "port": 8005, "name": "Epsilon Feed"},
]
```
Then: `python nodes/node.py --port 8005 --node-id node-epsilon`

**Add a new stock symbol:**
```python
# shared/config.py
STOCK_SYMBOLS = [..., "NFLX"]
BASE_PRICES   = {..., "NFLX": 680.00}
```

**Tune the system:**
```python
HISTORY_LIMIT = 60    # rolling window size
POLL_INTERVAL = 2.0   # seconds between aggregator polls
```

---

## File Structure

```
stock_aggregator/
├── shared/
│   ├── __init__.py
│   └── config.py          # symbols, ports, tuning
├── nodes/
│   └── node.py            # FastAPI data node (run N times on different ports)
├── aggregator/
│   └── aggregator.py      # Central aggregator service
├── dashboard/
│   └── dashboard.py       # Streamlit real-time dashboard
├── launch.py              # One-command launcher + auto-restart
├── requirements.txt
└── README.md
```
