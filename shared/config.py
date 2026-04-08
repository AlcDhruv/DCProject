"""
Shared configuration for the Distributed Stock Aggregation System.
"""

STOCK_SYMBOLS = ["AAPL", "TSLA", "GOOGL", "MSFT", "NVDA", "AMZN", "META", "AMD"]

# Base prices (realistic starting points)
BASE_PRICES = {
    "AAPL":  185.00,
    "TSLA":  245.00,
    "GOOGL": 175.00,
    "MSFT":  415.00,
    "NVDA":  875.00,
    "AMZN":  195.00,
    "META":  510.00,
    "AMD":   165.00,
}

# Node definitions
NODES = [
    {"id": "node-alpha",   "port": 8001, "name": "Alpha Feed"},
    {"id": "node-beta",    "port": 8002, "name": "Beta Feed"},
    {"id": "node-gamma",   "port": 8003, "name": "Gamma Feed"},
    {"id": "node-delta",   "port": 8004, "name": "Delta Feed"},
]

AGGREGATOR_PORT = 9000
HISTORY_LIMIT   = 60   # keep last 60 data points per symbol
POLL_INTERVAL   = 2.0  # seconds between aggregator polls
