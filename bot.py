"""Live runner for Arus Balik Perps on predicted.gg (paper markets).

Run outside the make.fun sandbox on the entrant's own machine:

    CT_API_KEY=... COMMIT8=<first 8 of submitted commit> python3 bot.py

Every race order is a crypto perpetual tagged mf1.<commit8>.<n> with a
monotonic counter kept in the state file, so a restart never reuses a tag.
Orders are capped well under the venue's 25%-of-equity rule and sliced
across runs; a no-trade band stops the book churning on noise. The book
trims on the final day and flattens before the deadline so the last
partial daily split cannot swing the score after the race is decided.
"""

import json
import math
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from strategy import COINS, SYMBOLS, target_weights

PREDICTED_API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg")
HYPERLIQUID_API = "https://api.hyperliquid.xyz/info"
DEADLINE = datetime(2027, 1, 2, 23, 48, tzinfo=timezone.utc)
TRIM_AT = datetime(2027, 1, 2, 12, 0, tzinfo=timezone.utc)
FLAT_AT = datetime(2027, 1, 2, 21, 0, tzinfo=timezone.utc)
QTY_STEP = {
    "BTC": 0.00001, "ETH": 0.0001, "SOL": 0.01, "HYPE": 0.01,
    "NEAR": 0.1, "XRP": 1.0, "ZEC": 0.01,
}
MAX_ORDER_NOTIONAL = 6800.0
BAND_FRACTION = 0.0065
DAILY_LOSS_LIMIT = 0.018


def http_json(url, payload=None, api_key=None):
    """JSON over HTTPS via curl when present (some egress proxies truncate
    large urllib responses), else urllib. Retries are safe for orders:
    client_order_id is an idempotency key on predicted.gg."""
    import shutil
    import subprocess

    last_error = None
    for attempt in range(4):
        try:
            if shutil.which("curl"):
                args = ["curl", "-s", "--max-time", "30", "-w", "\n%{http_code}",
                        "-H", "Content-Type: application/json"]
                if api_key:
                    args += ["-H", "Authorization: Bearer " + api_key]
                if payload is not None:
                    args += ["-X", "POST", "-d", json.dumps(payload)]
                args.append(url)
                done = subprocess.run(args, capture_output=True, text=True, timeout=45)
                body, _, code = done.stdout.rpartition("\n")
                return int(code), json.loads(body)
            data = json.dumps(payload).encode() if payload is not None else None
            request = urllib.request.Request(url, data=data, method="POST" if data else "GET")
            request.add_header("Content-Type", "application/json")
            if api_key:
                request.add_header("Authorization", "Bearer " + api_key)
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.status, json.loads(response.read().decode())
        except Exception as error:
            last_error = error
            time.sleep(2.0 * (attempt + 1))
    raise last_error


def daily_closes(coin, now_ms):
    start = now_ms - 95 * 86400000
    body = {"type": "candleSnapshot",
            "req": {"coin": coin, "interval": "1d", "startTime": start, "endTime": now_ms}}
    rows = None
    for attempt in range(5):
        _, rows = http_json(HYPERLIQUID_API, body)
        if rows:
            break
        time.sleep(3.0 * (attempt + 1))
    if not rows:
        raise RuntimeError("no candles returned for %s" % coin)
    today_start = (now_ms // 86400000) * 86400000
    closes = [float(row["c"]) for row in rows if row["t"] < today_start]
    if len(closes) < 45:
        raise RuntimeError("only %d closed daily bars for %s" % (len(closes), coin))
    return closes


def mid_prices():
    _, mids = http_json(HYPERLIQUID_API, {"type": "allMids"})
    return {coin: float(mids[coin]) for coin in COINS}


def load_state(path):
    if os.path.exists(path):
        with open(path) as handle:
            return json.load(handle)
    return {"counter": 0, "peak_equity": 0.0, "day": "", "day_start_equity": 0.0}


def save_state(path, state):
    tmp = path + ".tmp"
    with open(tmp, "w") as handle:
        json.dump(state, handle, indent=1)
    os.replace(tmp, path)


def round_qty(coin, qty):
    step = QTY_STEP[coin]
    rounded = math.floor(abs(qty) / step) * step
    decimals = max(0, -int(math.floor(math.log10(step))))
    return round(rounded, decimals)


def main():
    api_key = os.environ.get("CT_API_KEY", "")
    commit8 = os.environ.get("COMMIT8", "")
    dry_run = os.environ.get("DRY_RUN", "") == "1"
    if not dry_run and (not api_key or len(commit8) != 8):
        print("CT_API_KEY and 8-char COMMIT8 are required")
        return 2
    state_path = os.environ.get("STATE_PATH", os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json"))
    state = load_state(state_path)
    now = datetime.now(timezone.utc)
    if now >= DEADLINE:
        print("race window closed, no orders")
        return 0
    _, account = http_json(PREDICTED_API + "/v1/account", api_key=api_key)
    equity = float(account["equity"])
    _, position_page = http_json(PREDICTED_API + "/v1/positions", api_key=api_key)
    held = {}
    for position in position_page.get("items", []):
        symbol = position["symbol"]
        coin = symbol.split("-PERP")[0]
        value = position.get("market_value")
        if value is None:
            value = float(position["qty"]) * float(position["avg_cost"])
        held[coin] = float(value)
    state["peak_equity"] = max(state.get("peak_equity", 0.0), equity)
    drawdown = 1.0 - equity / state["peak_equity"] if state["peak_equity"] > 0 else 0.0
    today = now.strftime("%Y-%m-%d")
    if state.get("day") != today:
        state["day"] = today
        state["day_start_equity"] = equity
    closes = {coin: daily_closes(coin, int(time.time() * 1000)) for coin in COINS}
    weights = target_weights(closes, equity_drawdown=drawdown)
    flatten = now >= FLAT_AT or equity < state["day_start_equity"] * (1.0 - DAILY_LOSS_LIMIT)
    if flatten:
        weights = {coin: 0.0 for coin in COINS}
    elif now >= TRIM_AT:
        weights = {coin: value * 0.35 for coin, value in weights.items()}
    prices = mid_prices()
    print("equity %.2f drawdown %.4f flatten %s" % (equity, drawdown, flatten))
    print("targets", {coin: round(weights[coin], 4) for coin in COINS})
    print("held", {coin: round(held.get(coin, 0.0), 2) for coin in COINS})
    placed = 0
    for coin in COINS:
        delta = weights[coin] * equity - held.get(coin, 0.0)
        band = max(650.0, BAND_FRACTION * equity)
        if abs(delta) < band and not (flatten and abs(held.get(coin, 0.0)) > 50.0):
            continue
        notional = min(abs(delta), MAX_ORDER_NOTIONAL, 0.20 * equity)
        qty = round_qty(coin, notional / prices[coin])
        if qty <= 0:
            continue
        side = "buy" if delta > 0 else "sell"
        state["counter"] = int(state.get("counter", 0)) + 1
        client_order_id = "mf1.%s.%d" % (commit8, state["counter"])
        body = {
            "client_order_id": client_order_id,
            "symbol": SYMBOLS[coin],
            "asset_class": "crypto",
            "side": side,
            "type": "market",
            "time_in_force": "day",
            "qty": ("%.8f" % qty).rstrip("0").rstrip("."),
        }
        if dry_run:
            print("DRY", body)
            continue
        try:
            status, result = http_json(PREDICTED_API + "/v1/orders", body, api_key=api_key)
            order = result.get("order", {})
            print("order", client_order_id, coin, side, body["qty"],
                  "http", status, "status", order.get("status"),
                  "filled", order.get("filled_qty"))
            placed += 1
        except Exception as error:  # keep the counter; a refused tag is never reused
            print("order failed", client_order_id, coin, repr(error)[:300])
        save_state(state_path, state)
    save_state(state_path, state)
    print("placed", placed, "counter", state["counter"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
