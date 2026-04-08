"""
Real-Time Stock Aggregation Dashboard — Streamlit UI
Run: streamlit run dashboard/dashboard.py
"""

import time
from datetime import datetime

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
from plotly.subplots import make_subplots

AGGREGATOR_URL = "http://localhost:9000"

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="DistributedFeed · Live Markets",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS — dark financial terminal aesthetic ─────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500;700&display=swap');

/* ── Root ── */
html, body, [class*="css"] {
    font-family: 'Space Grotesk', sans-serif;
    background-color: #080c14;
    color: #c8d8f0;
}
.stApp { background: #080c14; }

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background: #0d1420;
    border-right: 1px solid #1a2540;
}
[data-testid="stSidebar"] .stMarkdown { color: #7a9cc0; }

/* ── Headers ── */
h1 { font-family: 'JetBrains Mono', monospace !important;
     color: #00d4ff !important; letter-spacing: -0.5px; }
h2 { color: #80b4e0 !important; font-weight: 500 !important; font-size: 0.95rem !important;
     text-transform: uppercase; letter-spacing: 2px; }
h3 { color: #c8d8f0 !important; font-weight: 600 !important; }

/* ── Metric cards ── */
[data-testid="metric-container"] {
    background: #0d1828;
    border: 1px solid #1a2e50;
    border-radius: 8px;
    padding: 12px 16px;
    box-shadow: 0 0 20px rgba(0, 180, 255, 0.04);
}
[data-testid="metric-container"] label { color: #5080a0 !important; font-size: 0.72rem !important;
    font-family: 'JetBrains Mono', monospace !important; letter-spacing: 1.5px; }
[data-testid="metric-container"] [data-testid="stMetricValue"] {
    font-family: 'JetBrains Mono', monospace !important;
    color: #e8f4ff !important; font-size: 1.4rem !important; font-weight: 700 !important;
}
[data-testid="stMetricDelta"] { font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.78rem !important; }

/* ── Selectbox ── */
.stSelectbox > div > div {
    background: #0d1828 !important; border: 1px solid #1a2e50 !important; color: #c8d8f0 !important;
}

/* ── Tabs ── */
.stTabs [data-baseweb="tab-list"] {
    background: transparent; border-bottom: 1px solid #1a2540; gap: 4px;
}
.stTabs [data-baseweb="tab"] {
    background: transparent; border: none; color: #5080a0;
    font-family: 'JetBrains Mono', monospace; font-size: 0.78rem; letter-spacing: 1px;
    text-transform: uppercase; padding: 8px 16px; border-radius: 4px 4px 0 0;
}
.stTabs [aria-selected="true"] {
    background: #0d1828 !important; color: #00d4ff !important; border-bottom: 2px solid #00d4ff !important;
}

/* ── Dataframe ── */
.stDataFrame { border: 1px solid #1a2540 !important; border-radius: 8px !important; }

/* ── Buttons ── */
.stButton > button {
    background: #0d1828; border: 1px solid #1a2e50; color: #80b4e0;
    font-family: 'JetBrains Mono', monospace; font-size: 0.75rem; letter-spacing: 1px;
    border-radius: 4px; transition: all 0.2s ease;
}
.stButton > button:hover { border-color: #00d4ff; color: #00d4ff; background: #0a1520; }

/* ── Status badges ── */
.badge-online  { background:#00303a; color:#00e5b0; border:1px solid #00a07a;
    padding:2px 8px; border-radius:4px; font-family:'JetBrains Mono',monospace;
    font-size:0.7rem; letter-spacing:1px; }
.badge-offline { background:#2a0808; color:#ff5060; border:1px solid #a01010;
    padding:2px 8px; border-radius:4px; font-family:'JetBrains Mono',monospace;
    font-size:0.7rem; letter-spacing:1px; }
.badge-unknown { background:#1a1a2a; color:#8090a0; border:1px solid #303048;
    padding:2px 8px; border-radius:4px; font-family:'JetBrains Mono',monospace;
    font-size:0.7rem; letter-spacing:1px; }

/* ── Ticker header ── */
.ticker-sym  { font-family:'JetBrains Mono',monospace; font-size:1.1rem; font-weight:700;
    color:#e8f4ff; }
.ticker-price{ font-family:'JetBrains Mono',monospace; font-size:1.3rem; font-weight:700;
    color:#00d4ff; }
.up   { color: #00e5b0; }
.down { color: #ff4858; }

/* ── Scrollbar ── */
::-webkit-scrollbar { width: 4px; background: #080c14; }
::-webkit-scrollbar-thumb { background: #1a2e50; border-radius: 2px; }

/* ── Divider ── */
hr { border-color: #1a2540 !important; }
</style>
""", unsafe_allow_html=True)

# ── Plotly theme ───────────────────────────────────────────────────────────────
CHART_THEME = dict(
    plot_bgcolor   = "#080c14",
    paper_bgcolor  = "#0a1220",
    font_family    = "JetBrains Mono",
    font_color     = "#7a9cc0",
    xaxis = dict(gridcolor="#131e30", showgrid=True, zeroline=False,
                 tickfont=dict(size=10)),
    yaxis = dict(gridcolor="#131e30", showgrid=True, zeroline=False,
                 tickfont=dict(size=10)),
)

COLOR_AVG    = "#00d4ff"
COLOR_MIN    = "#ff9040"
COLOR_MAX    = "#00e5b0"
COLOR_SPREAD = "#a060ff"
NODE_COLORS  = ["#00d4ff", "#ff9040", "#00e5b0", "#a060ff",
                "#ff4858", "#ffd060", "#60c0ff"]


# ── Data fetchers ──────────────────────────────────────────────────────────────
def fetch(endpoint: str, timeout: float = 3.0):
    try:
        r = requests.get(f"{AGGREGATOR_URL}{endpoint}", timeout=timeout)
        r.raise_for_status()
        return r.json()
    except Exception:
        return None


def fetch_summary():   return fetch("/summary")
def fetch_nodes():     return fetch("/nodes")
def fetch_history(s):  return fetch(f"/history/{s}?limit=60")


# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 📡 DistributedFeed")
    st.markdown("---")

    refresh_rate = st.slider("Refresh (sec)", 1, 10, 2)
    auto_refresh = st.toggle("Auto-refresh", value=True)

    st.markdown("---")
    st.markdown("### System")
    health = fetch("/health")
    if health:
        uptime_min = round(health["uptime"] / 60, 1)
        st.metric("Uptime",        f"{uptime_min} min")
        st.metric("Total Polls",   health["total_polls"])
        st.metric("Failed Polls",  health["failed_polls"])
        st.metric("Nodes Online",  health["nodes_online"])
        syst = "🟢 OPERATIONAL" if health["nodes_online"] > 0 else "🔴 DEGRADED"
        st.markdown(f"**Status:** {syst}")
    else:
        st.error("❌ Aggregator unreachable")

    st.markdown("---")
    st.markdown("### Node Registry")
    nodes = fetch_nodes()
    if nodes:
        for n in nodes:
            badge_class = {"online": "badge-online",
                           "offline": "badge-offline"}.get(n["status"], "badge-unknown")
            lat = f"{n['latency_ms']}ms" if n["latency_ms"] else "—"
            st.markdown(
                f"<b>{n['name']}</b> &nbsp;"
                f"<span class='{badge_class}'>{n['status'].upper()}</span><br>"
                f"<small style='color:#4060a0'>:{n['port']} · {lat} · err:{n['error_count']}</small>",
                unsafe_allow_html=True
            )
            st.markdown("")

    st.markdown("---")
    st.caption(f"Last render: {datetime.now().strftime('%H:%M:%S')}")

    if st.button("⟳ Force Refresh"):
        st.rerun()


# ── Main area ──────────────────────────────────────────────────────────────────
st.markdown("# 📡 Distributed Real-Time Stock Aggregation")
st.markdown(f"<small style='color:#4060a0;font-family:JetBrains Mono'>"
            f"Aggregator → {AGGREGATOR_URL} &nbsp;|&nbsp; "
            f"{datetime.now().strftime('%A %d %b %Y · %H:%M:%S')}</small>",
            unsafe_allow_html=True)
st.markdown("---")

summary = fetch_summary()
if not summary:
    st.error("⚠️ Cannot reach aggregator. Ensure all services are running.")
    st.code("# Terminal 1-4: start nodes\n"
            "python nodes/node.py --port 8001 --node-id node-alpha\n"
            "python nodes/node.py --port 8002 --node-id node-beta\n"
            "python nodes/node.py --port 8003 --node-id node-gamma\n"
            "python nodes/node.py --port 8004 --node-id node-delta\n\n"
            "# Terminal 5: start aggregator\n"
            "python aggregator/aggregator.py\n\n"
            "# Terminal 6: this dashboard\n"
            "streamlit run dashboard/dashboard.py")
    st.stop()

market = summary.get("market", {})

# ── Symbol selector ────────────────────────────────────────────────────────────
symbols_available = [s for s in market.keys()]
col_sel, col_info = st.columns([3, 7])
with col_sel:
    selected_symbol = st.selectbox("Focus Symbol", symbols_available, index=0)

tab_overview, tab_focus, tab_topology, tab_about = st.tabs(
    ["MARKET OVERVIEW", "SYMBOL DEEP DIVE", "NETWORK TOPOLOGY", "ABOUT"]
)

# ──────────────────────────────────────────────────────────────────────────────
# TAB 1 — Market Overview
# ──────────────────────────────────────────────────────────────────────────────
with tab_overview:
    st.markdown("## Live Market Prices")

    # Metric cards — 4 per row
    syms = list(market.items())
    for i in range(0, len(syms), 4):
        cols = st.columns(4)
        for j, (sym, data) in enumerate(syms[i:i+4]):
            with cols[j]:
                chg = data.get("change_pct", 0)
                arrow = "▲" if chg >= 0 else "▼"
                color = "up" if chg >= 0 else "down"
                st.metric(
                    label=sym,
                    value=f"${data['avg']:,.2f}",
                    delta=f"{arrow} {abs(chg):.2f}%",
                    delta_color="normal" if chg >= 0 else "inverse",
                )

    st.markdown("---")
    st.markdown("## Aggregated Statistics Table")

    rows = []
    for sym, data in market.items():
        chg = data.get("change_pct", 0)
        rows.append({
            "Symbol":   sym,
            "Avg ($)":  f"{data['avg']:,.4f}",
            "Min ($)":  f"{data['min']:,.4f}",
            "Max ($)":  f"{data['max']:,.4f}",
            "Spread":   f"{data['spread']:,.4f}",
            "Sources":  data["sources"],
            "Change":   f"{'▲' if chg>=0 else '▼'} {abs(chg):.3f}%",
        })

    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, hide_index=True)

    st.markdown("---")
    st.markdown("## Spread Comparison (Node Disagreement)")

    spreads = {sym: data["spread"] for sym, data in market.items()}
    fig_spread = go.Figure(go.Bar(
        x=list(spreads.keys()),
        y=list(spreads.values()),
        marker=dict(
            color=list(spreads.values()),
            colorscale=[[0, "#0a2040"], [0.5, "#0060a0"], [1, "#00d4ff"]],
            showscale=False,
        ),
        text=[f"${v:.4f}" for v in spreads.values()],
        textposition="outside",
        textfont=dict(family="JetBrains Mono", size=10, color="#7a9cc0"),
    ))
    fig_spread.update_layout(
        **CHART_THEME,
        height=280,
        margin=dict(l=20, r=20, t=20, b=30),
        showlegend=False,
        yaxis_title="Price Spread ($)",
    )
    st.plotly_chart(fig_spread, use_container_width=True)


# ──────────────────────────────────────────────────────────────────────────────
# TAB 2 — Symbol Deep Dive
# ──────────────────────────────────────────────────────────────────────────────
with tab_focus:
    sym = selected_symbol
    hist_data = fetch_history(sym)

    if not hist_data or not hist_data.get("history"):
        st.info(f"Waiting for history data on {sym}…")
    else:
        records = hist_data["history"]
        df_h = pd.DataFrame(records)
        df_h["time"] = pd.to_datetime(df_h["timestamp"], unit="s")

        # KPI strip
        latest = records[-1]
        oldest = records[0]
        chg    = (latest["avg"] - oldest["avg"]) / oldest["avg"] * 100

        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("AVG PRICE",    f"${latest['avg']:,.4f}")
        k2.metric("SESSION MIN",  f"${df_h['min'].min():,.4f}")
        k3.metric("SESSION MAX",  f"${df_h['max'].max():,.4f}")
        k4.metric("LIVE SPREAD",  f"${latest['spread']:,.4f}")
        k5.metric("TREND",        f"{'▲' if chg>=0 else '▼'} {abs(chg):.3f}%",
                  delta_color="normal" if chg >= 0 else "inverse")

        st.markdown("---")

        # ── Price history chart ──
        st.markdown(f"## {sym} · Price History")
        fig = go.Figure()

        # Min/Max band
        fig.add_trace(go.Scatter(
            x=pd.concat([df_h["time"], df_h["time"][::-1]]),
            y=pd.concat([df_h["max"], df_h["min"][::-1]]),
            fill="toself",
            fillcolor="rgba(0,180,255,0.06)",
            line=dict(color="rgba(0,0,0,0)"),
            name="Min–Max Band",
            hoverinfo="skip",
        ))
        # Max line
        fig.add_trace(go.Scatter(
            x=df_h["time"], y=df_h["max"],
            mode="lines", line=dict(color=COLOR_MAX, width=1, dash="dot"),
            name="Max",
        ))
        # Min line
        fig.add_trace(go.Scatter(
            x=df_h["time"], y=df_h["min"],
            mode="lines", line=dict(color=COLOR_MIN, width=1, dash="dot"),
            name="Min",
        ))
        # Avg line (main)
        fig.add_trace(go.Scatter(
            x=df_h["time"], y=df_h["avg"],
            mode="lines+markers",
            line=dict(color=COLOR_AVG, width=2.5),
            marker=dict(size=3, color=COLOR_AVG),
            name="Avg",
        ))

        fig.update_layout(
            **CHART_THEME,
            height=380,
            margin=dict(l=20, r=20, t=20, b=40),
            legend=dict(orientation="h", yanchor="bottom", y=1.02,
                        xanchor="right", x=1, font=dict(size=10)),
            hovermode="x unified",
        )
        st.plotly_chart(fig, use_container_width=True)

        # ── Per-node prices ──
        st.markdown(f"## {sym} · Node Price Divergence")

        node_traces = {}
        for rec in records:
            for node_id, price in rec.get("node_prices", {}).items():
                node_traces.setdefault(node_id, {"times": [], "prices": []})
                node_traces[node_id]["times"].append(
                    pd.to_datetime(rec["timestamp"], unit="s"))
                node_traces[node_id]["prices"].append(price)

        fig2 = go.Figure()
        for idx, (node_id, trace) in enumerate(node_traces.items()):
            fig2.add_trace(go.Scatter(
                x=trace["times"], y=trace["prices"],
                mode="lines",
                line=dict(color=NODE_COLORS[idx % len(NODE_COLORS)], width=1.5),
                name=node_id,
            ))

        fig2.update_layout(
            **CHART_THEME,
            height=280,
            margin=dict(l=20, r=20, t=20, b=40),
            legend=dict(orientation="h", yanchor="bottom", y=1.02,
                        xanchor="right", x=1, font=dict(size=10)),
            hovermode="x unified",
        )
        st.plotly_chart(fig2, use_container_width=True)

        # ── Spread over time ──
        st.markdown(f"## {sym} · Spread Over Time (Node Disagreement)")
        fig3 = go.Figure(go.Scatter(
            x=df_h["time"], y=df_h["spread"],
            mode="lines",
            line=dict(color=COLOR_SPREAD, width=2),
            fill="tozeroy",
            fillcolor="rgba(160,96,255,0.08)",
            name="Spread",
        ))
        fig3.update_layout(
            **CHART_THEME,
            height=200,
            margin=dict(l=20, r=20, t=10, b=40),
            showlegend=False,
            yaxis_title="$ Spread",
        )
        st.plotly_chart(fig3, use_container_width=True)


# ──────────────────────────────────────────────────────────────────────────────
# TAB 3 — Network Topology
# ──────────────────────────────────────────────────────────────────────────────
with tab_topology:
    st.markdown("## Distributed System Architecture")

    nodes_info = fetch_nodes() or []

    # Node cards
    cols = st.columns(len(nodes_info) if nodes_info else 1)
    for i, node in enumerate(nodes_info):
        with cols[i]:
            status = node["status"]
            badge  = {"online": "badge-online", "offline": "badge-offline"}.get(
                status, "badge-unknown")
            icon   = "🟢" if status == "online" else ("🔴" if status == "offline" else "⚪")
            lat    = f"{node['latency_ms']}ms" if node["latency_ms"] else "—"
            last   = (datetime.fromtimestamp(node["last_seen"]).strftime("%H:%M:%S")
                      if node["last_seen"] else "never")
            st.markdown(f"""
<div style='background:#0d1828;border:1px solid #1a2e50;border-radius:8px;padding:16px;text-align:center'>
  <div style='font-size:2rem'>{icon}</div>
  <div style='font-family:JetBrains Mono;font-size:0.9rem;color:#e8f4ff;margin:6px 0'>{node['name']}</div>
  <div style='font-family:JetBrains Mono;font-size:0.7rem;color:#5080a0'>:{node['port']}</div>
  <div style='margin:8px 0'><span class='{badge}'>{status.upper()}</span></div>
  <div style='font-family:JetBrains Mono;font-size:0.7rem;color:#5080a0'>
    latency: {lat}<br>errors: {node['error_count']}<br>last seen: {last}
  </div>
</div>
""", unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("## Latency Comparison")

    lat_nodes  = [n["name"] for n in nodes_info if n["latency_ms"]]
    lat_values = [n["latency_ms"] for n in nodes_info if n["latency_ms"]]

    if lat_nodes:
        fig_lat = go.Figure(go.Bar(
            x=lat_nodes, y=lat_values,
            marker_color=NODE_COLORS[:len(lat_nodes)],
            text=[f"{v}ms" for v in lat_values],
            textposition="outside",
            textfont=dict(family="JetBrains Mono", size=11, color="#c8d8f0"),
        ))
        fig_lat.update_layout(
            **CHART_THEME,
            height=260,
            margin=dict(l=20, r=20, t=20, b=40),
            showlegend=False,
            yaxis_title="Latency (ms)",
        )
        st.plotly_chart(fig_lat, use_container_width=True)
    else:
        st.info("Latency data will appear once nodes respond.")

    st.markdown("---")
    st.markdown("## Architecture Diagram")
    st.code("""
  ┌──────────────────────────────────────────────────────────────────┐
  │                  Distributed Stock Feed System                   │
  └──────────────────────────────────────────────────────────────────┘

  [node-alpha :8001]  ──┐
  [node-beta  :8002]  ──┤──▶  [Aggregator :9000]  ──▶  [Dashboard]
  [node-gamma :8003]  ──┤         ▲
  [node-delta :8004]  ──┘         │
                              asyncio gather()
                           (concurrent HTTP polls)

  Each node:  FastAPI + GBM price engine (independent random walk)
  Aggregator: httpx async + fault-tolerance + rolling history
  Dashboard:  Streamlit + Plotly (auto-refreshes every N seconds)
    """, language="text")


# ──────────────────────────────────────────────────────────────────────────────
# TAB 4 — About
# ──────────────────────────────────────────────────────────────────────────────
with tab_about:
    st.markdown("## About This System")
    st.markdown("""
This project demonstrates core **Distributed Systems** concepts using only
Python, FastAPI, httpx, and Streamlit — no external brokers or orchestration tools.

### Concepts Demonstrated

| Concept | Implementation |
|---|---|
| **Distributed Nodes** | 4 independent FastAPI services on separate ports |
| **RPC** | HTTP GET calls from aggregator to each node |
| **Concurrency** | `asyncio.gather()` polls all nodes in parallel |
| **Fault Tolerance** | Node failures caught individually; system continues with partial data |
| **Partial Failures** | If 1–3 nodes are down, aggregation uses remaining live nodes |
| **Eventual Consistency** | History converges over time; stale nodes catch up when restored |
| **Price Simulation** | Geometric Brownian Motion + mean reversion + jump events |
| **Scalability** | Add more nodes by appending to `NODES` in `shared/config.py` |

### Price Engine (GBM + Extras)

```
new_price = old_price × (1 + drift + GBM_shock + mean_reversion + jump + intraday_wave)
```

- **drift**: slow directional bias (randomly flipped ~2% of ticks)
- **GBM shock**: `N(0, σ)` where σ = volatility factor
- **mean reversion**: pulls price back when deviation > 15% from base
- **jump event**: 0.5% chance of ±1–3% instantaneous shock
- **intraday wave**: `sin(tick/30)` cosmetic oscillation
    """)

    st.markdown("### Tech Stack")
    cols = st.columns(4)
    with cols[0]: st.info("**FastAPI**\nNode & aggregator REST APIs")
    with cols[1]: st.info("**httpx async**\nConcurrent node polling")
    with cols[2]: st.info("**Streamlit**\nReal-time dashboard")
    with cols[3]: st.info("**Plotly**\nInteractive charts")


# ── Auto-refresh ───────────────────────────────────────────────────────────────
if auto_refresh:
    time.sleep(refresh_rate)
    st.rerun()
