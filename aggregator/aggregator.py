"""
Aggregator Service — collects prices from all nodes concurrently,
computes statistics, maintains rolling history, and exposes a REST API.
"""

import asyncio
import logging
import sys
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Optional

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shared.config import (AGGREGATOR_PORT, HISTORY_LIMIT, NODES,
                            POLL_INTERVAL, STOCK_SYMBOLS)

# ── Logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("aggregator")

# ── In-memory state ────────────────────────────────────────────────────────────
# { symbol -> deque of {"timestamp", "avg", "min", "max", "node_prices", "sources"} }
history: dict[str, deque] = defaultdict(lambda: deque(maxlen=HISTORY_LIMIT))

# { node_id -> {"status", "last_seen", "latency_ms", "error_count"} }
node_registry: dict[str, dict] = {
    n["id"]: {
        "id":         n["id"],
        "name":       n["name"],
        "port":       n["port"],
        "url":        f"http://localhost:{n['port']}",
        "status":     "unknown",
        "last_seen":  None,
        "latency_ms": None,
        "error_count": 0,
        "tick":       None,
    }
    for n in NODES
}

# Latest aggregated snapshot per symbol
latest_aggregated: dict[str, dict] = {}

# Global stats
_total_polls  = 0
_failed_polls = 0
_start_time   = time.time()


# ── Node polling (async + concurrent) ─────────────────────────────────────────
async def fetch_node(client: httpx.AsyncClient, node: dict) -> Optional[dict]:
    """
    Fetch prices from a single node with timeout.
    Returns None on any failure — fault tolerance at this level.
    """
    url = f"{node['url']}/prices"
    t0  = time.monotonic()
    try:
        resp = await client.get(url, timeout=2.0)
        resp.raise_for_status()
        latency = round((time.monotonic() - t0) * 1000, 1)

        node_registry[node["id"]].update({
            "status":     "online",
            "last_seen":  time.time(),
            "latency_ms": latency,
            "error_count": 0,
        })
        data = resp.json()
        node_registry[node["id"]]["tick"] = data.get("tick")
        return data

    except (httpx.ConnectError, httpx.TimeoutException):
        node_registry[node["id"]]["status"] = "offline"
        node_registry[node["id"]]["error_count"] += 1
        log.warning(f"⚠️  Node {node['id']} is OFFLINE")
        return None

    except Exception as exc:
        node_registry[node["id"]]["status"] = "error"
        node_registry[node["id"]]["error_count"] += 1
        log.error(f"❌ Node {node['id']} error: {exc}")
        return None


async def poll_all_nodes() -> dict[str, list[float]]:
    """
    Concurrently query all nodes and collect prices per symbol.
    Partial failures are tolerated — we aggregate whatever we get.
    """
    async with httpx.AsyncClient() as client:
        tasks = [fetch_node(client, node) for node in node_registry.values()]
        results = await asyncio.gather(*tasks)

    # Build { symbol -> [prices from responding nodes] }
    per_symbol: dict[str, list[float]] = defaultdict(list)
    per_symbol_nodes: dict[str, dict[str, float]] = defaultdict(dict)

    for result in results:
        if result is None:
            continue
        node_id = result["node_id"]
        for symbol, price in result["prices"].items():
            per_symbol[symbol].append(price)
            per_symbol_nodes[symbol][node_id] = price

    return per_symbol, per_symbol_nodes


def aggregate(prices: list[float]) -> dict:
    if not prices:
        return {}
    return {
        "avg":    round(sum(prices) / len(prices), 4),
        "min":    round(min(prices), 4),
        "max":    round(max(prices), 4),
        "spread": round(max(prices) - min(prices), 4),
        "count":  len(prices),
    }


# ── Background polling loop ────────────────────────────────────────────────────
async def polling_loop():
    global _total_polls, _failed_polls

    log.info(f"🔄 Polling loop started (interval={POLL_INTERVAL}s)")
    while True:
        try:
            t0 = time.monotonic()
            per_symbol, per_symbol_nodes = await poll_all_nodes()
            _total_polls += 1

            if not per_symbol:
                _failed_polls += 1
                log.error("💀 All nodes failed — no data this cycle")
                await asyncio.sleep(POLL_INTERVAL)
                continue

            ts = time.time()
            for symbol in STOCK_SYMBOLS:
                prices = per_symbol.get(symbol, [])
                if not prices:
                    continue

                stats = aggregate(prices)
                entry = {
                    "timestamp":   ts,
                    "node_prices": per_symbol_nodes[symbol],
                    "sources":     len(prices),
                    **stats,
                }
                history[symbol].append(entry)
                latest_aggregated[symbol] = entry

            elapsed = round((time.monotonic() - t0) * 1000, 1)
            online  = sum(1 for n in node_registry.values() if n["status"] == "online")
            log.info(f"✅ Poll #{_total_polls} complete in {elapsed}ms "
                     f"({online}/{len(NODES)} nodes online)")

        except Exception as exc:
            _failed_polls += 1
            log.exception(f"Polling loop error: {exc}")

        await asyncio.sleep(POLL_INTERVAL)


# ── FastAPI app ────────────────────────────────────────────────────────────────
app = FastAPI(title="Stock Aggregator", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
async def startup():
    asyncio.create_task(polling_loop())
    log.info(f"🚀 Aggregator running on port {AGGREGATOR_PORT}")


# ── Response models ────────────────────────────────────────────────────────────
class NodeStatus(BaseModel):
    id:          str
    name:        str
    port:        int
    status:      str
    last_seen:   Optional[float]
    latency_ms:  Optional[float]
    error_count: int
    tick:        Optional[int]


class AggregatedPrice(BaseModel):
    symbol:      str
    timestamp:   float
    avg:         float
    min:         float
    max:         float
    spread:      float
    sources:     int
    node_prices: dict[str, float]


# ── Endpoints ──────────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    online = sum(1 for n in node_registry.values() if n["status"] == "online")
    return {
        "status":    "ok" if online > 0 else "degraded",
        "uptime":    round(time.time() - _start_time, 1),
        "nodes_online": online,
        "total_polls":  _total_polls,
        "failed_polls": _failed_polls,
    }


@app.get("/nodes", response_model=list[NodeStatus])
def get_nodes():
    """Status of all registered data nodes."""
    return list(node_registry.values())


@app.get("/prices", response_model=list[AggregatedPrice])
def get_all_prices():
    """Latest aggregated price for every symbol."""
    result = []
    for symbol in STOCK_SYMBOLS:
        if symbol in latest_aggregated:
            entry = latest_aggregated[symbol]
            result.append(AggregatedPrice(
                symbol=symbol,
                timestamp=entry["timestamp"],
                avg=entry["avg"],
                min=entry["min"],
                max=entry["max"],
                spread=entry["spread"],
                sources=entry["sources"],
                node_prices=entry["node_prices"],
            ))
    return result


@app.get("/prices/{symbol}")
def get_price(symbol: str):
    """Latest aggregated price for a single symbol."""
    symbol = symbol.upper()
    if symbol not in STOCK_SYMBOLS:
        raise HTTPException(404, f"Symbol {symbol!r} not tracked")
    if symbol not in latest_aggregated:
        raise HTTPException(503, "No data yet — nodes may be warming up")
    return {"symbol": symbol, **latest_aggregated[symbol]}


@app.get("/history/{symbol}")
def get_history(symbol: str, limit: int = 60):
    """Rolling price history for a symbol (up to HISTORY_LIMIT points)."""
    symbol = symbol.upper()
    if symbol not in STOCK_SYMBOLS:
        raise HTTPException(404, f"Symbol {symbol!r} not tracked")
    data = list(history[symbol])[-limit:]
    return {"symbol": symbol, "count": len(data), "history": data}


@app.get("/summary")
def get_summary():
    """Full market summary — all symbols with their latest stats."""
    market = {}
    for symbol in STOCK_SYMBOLS:
        if symbol in latest_aggregated:
            e = latest_aggregated[symbol]
            hist = list(history[symbol])
            # 24h-style change: compare latest avg vs oldest in history
            change_pct = 0.0
            if len(hist) >= 2:
                old = hist[0]["avg"]
                new = hist[-1]["avg"]
                change_pct = round((new - old) / old * 100, 3)
            market[symbol] = {**e, "change_pct": change_pct}
    return {
        "market":       market,
        "nodes":        list(node_registry.values()),
        "system": {
            "uptime":        round(time.time() - _start_time, 1),
            "total_polls":   _total_polls,
            "failed_polls":  _failed_polls,
            "poll_interval": POLL_INTERVAL,
        }
    }


# ── Entry point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=AGGREGATOR_PORT, log_level="warning")
