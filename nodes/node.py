"""
Data Node Service — simulates a stock price feed.
Launch with:  python node.py --port 8001 --node-id node-alpha
"""

import argparse
import logging
import math
import random
import sys
import time
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Allow imports from parent package when run directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shared.config import BASE_PRICES, STOCK_SYMBOLS

# ── Logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)

# ── Argument parsing ───────────────────────────────────────────────────────────
parser = argparse.ArgumentParser(description="Stock Price Data Node")
parser.add_argument("--port",    type=int, default=8001)
parser.add_argument("--node-id", type=str, default="node-alpha")
parser.add_argument("--volatility", type=float, default=0.004,
                    help="Price volatility factor (default 0.4%%)")
args = parser.parse_args()

NODE_ID    = args.node_id
PORT       = args.port
VOLATILITY = args.volatility

log = logging.getLogger(NODE_ID)

# ── Price engine ───────────────────────────────────────────────────────────────
class PriceEngine:
    """
    Simulates realistic price movements using:
    - Geometric Brownian Motion (GBM) drift
    - Mean-reversion pull towards base price
    - Random micro-noise
    - Occasional jump events (earnings / news shock)
    """

    def __init__(self, symbols: list[str], volatility: float):
        self.volatility  = volatility
        self.prices: dict[str, float] = {s: BASE_PRICES[s] * random.uniform(0.98, 1.02)
                                          for s in symbols}
        self.trends: dict[str, float] = {s: random.choice([-1, 1]) * random.uniform(0.0001, 0.0005)
                                          for s in symbols}
        self.tick = 0

    def step(self) -> dict[str, float]:
        self.tick += 1
        snapshot: dict[str, float] = {}

        for symbol in self.prices:
            price = self.prices[symbol]
            base  = BASE_PRICES[symbol]

            # GBM drift + volatility
            drift   = self.trends[symbol]
            shock   = random.gauss(0, self.volatility)

            # Mean-reversion: gentle pull back when price drifts > 15% from base
            reversion_strength = 0.002
            deviation = (price - base) / base
            reversion = -reversion_strength * deviation

            # Occasionally flip trend
            if random.random() < 0.02:
                self.trends[symbol] *= -1

            # Rare jump event (±1–3%)
            jump = 0.0
            if random.random() < 0.005:
                jump = random.uniform(-0.03, 0.03)
                log.info(f"💥 Jump event on {symbol}: {jump:+.2%}")

            # Sinusoidal intra-day pattern (cosmetic realism)
            intraday = 0.0003 * math.sin(self.tick / 30)

            new_price = price * (1 + drift + shock + reversion + jump + intraday)
            new_price = max(new_price, 1.0)  # floor at $1

            self.prices[symbol] = new_price
            snapshot[symbol]    = round(new_price, 4)

        return snapshot


engine = PriceEngine(STOCK_SYMBOLS, VOLATILITY)
_last_snapshot: dict[str, float] = engine.step()
_snapshot_time: float = time.time()

# ── FastAPI app ────────────────────────────────────────────────────────────────
app = FastAPI(title=f"Stock Node — {NODE_ID}", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])


class PriceResponse(BaseModel):
    node_id:   str
    timestamp: float
    prices:    dict[str, float]
    tick:      int


@app.get("/health")
def health():
    return {"status": "ok", "node_id": NODE_ID, "port": PORT}


@app.get("/prices", response_model=PriceResponse)
def get_prices():
    """Return the latest simulated prices for all symbols."""
    global _last_snapshot, _snapshot_time

    # Step the engine on every request so each node evolves independently
    _last_snapshot = engine.step()
    _snapshot_time = time.time()

    log.debug(f"Serving tick {engine.tick}: {_last_snapshot}")
    return PriceResponse(
        node_id=NODE_ID,
        timestamp=_snapshot_time,
        prices=_last_snapshot,
        tick=engine.tick,
    )


@app.get("/prices/{symbol}")
def get_price_for_symbol(symbol: str):
    """Return the latest price for a single symbol."""
    symbol = symbol.upper()
    if symbol not in BASE_PRICES:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"Symbol {symbol!r} not found")
    snapshot = engine.step()
    return {"node_id": NODE_ID, "symbol": symbol,
            "price": snapshot[symbol], "timestamp": time.time()}


@app.get("/info")
def node_info():
    return {
        "node_id":    NODE_ID,
        "port":       PORT,
        "volatility": VOLATILITY,
        "symbols":    STOCK_SYMBOLS,
        "tick":       engine.tick,
        "uptime":     round(time.time() - _snapshot_time, 2),
    }


# ── Entry point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    log.info(f"🚀 Starting {NODE_ID} on port {PORT} (volatility={VOLATILITY})")
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="warning")
