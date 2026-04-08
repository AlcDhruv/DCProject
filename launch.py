#!/usr/bin/env python3
"""
launch.py — Start all nodes + aggregator in parallel subprocesses.
Usage:  python launch.py
Stop:   Ctrl+C (all subprocesses are terminated cleanly)

The Streamlit dashboard must be started separately:
    streamlit run dashboard/dashboard.py
"""

import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent

SERVICES = [
    # (label, args)
    ("node-alpha", [sys.executable, "nodes/node.py", "--port", "8001", "--node-id", "node-alpha"]),
    ("node-beta",  [sys.executable, "nodes/node.py", "--port", "8002", "--node-id", "node-beta",  "--volatility", "0.005"]),
    ("node-gamma", [sys.executable, "nodes/node.py", "--port", "8003", "--node-id", "node-gamma", "--volatility", "0.003"]),
    ("node-delta", [sys.executable, "nodes/node.py", "--port", "8004", "--node-id", "node-delta", "--volatility", "0.006"]),
    ("aggregator", [sys.executable, "aggregator/aggregator.py"]),
]

procs: list[tuple[str, subprocess.Popen]] = []


def start_all():
    for label, cmd in SERVICES:
        print(f"🚀 Starting {label}…")
        p = subprocess.Popen(cmd, cwd=ROOT)
        procs.append((label, p))
        time.sleep(0.4)   # stagger startup slightly
    print("\n✅ All services started.")
    print("📊 Now run:  streamlit run dashboard/dashboard.py\n")


def stop_all(sig=None, frame=None):
    print("\n🛑 Shutting down all services…")
    for label, p in procs:
        p.terminate()
        print(f"   stopped {label}")
    sys.exit(0)


if __name__ == "__main__":
    signal.signal(signal.SIGINT,  stop_all)
    signal.signal(signal.SIGTERM, stop_all)
    start_all()

    # Keep alive — monitor child processes
    while True:
        for label, p in procs:
            if p.poll() is not None:
                print(f"⚠️  {label} exited with code {p.returncode} — restarting…")
                idx = next(i for i, (l, _) in enumerate(procs) if l == label)
                _, cmd = SERVICES[idx]
                new_p = subprocess.Popen(cmd, cwd=ROOT)
                procs[idx] = (label, new_p)
        time.sleep(3)
