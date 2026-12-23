# Buy calls on 10% corrections in the 20 largest S&P 500 stocks; hold until the stock is back at its
# pre-correction high. Plan fixed first: docs/correction-calls/PLAN.md. Research only.
#
#     correction_calls.py shares    # today's total share counts from Yahoo (cached)
#     correction_calls.py run       # the backtest, once

from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

DB = Path.home() / "MarketData" / "options.db"
OUT = Path.home() / "MarketData" / "correction_calls"
SP100 = Path(__file__).resolve().parent.parent / "shared" / "sp100.json"
# ---- fixed by the plan
TOP_N, DROP, LOOKBACK = 20, 0.10, 63
DTE_TARGET, DTE_MIN, DTE_MAX, ROLL_AT = 40, 25, 49, 7
COST, STAKE, MAX_HOLD = 0.015, 1000.0, 126
OPT_END = "2026-11-17"
DRAWS, SEED = 5000, 3


def shares() -> pd.Series:
    path = OUT / "shares.csv"
    if path.exists():
        return pd.read_csv(path, index_col=0)["shares"]
    import yfinance as yf
    out = {}
    for t in json.loads(SP100.read_text())["stocks"]:
        try:
            fi = yf.Ticker(t.replace(".", "-")).fast_info
            out[t] = fi["market_cap"] / fi["last_price"]
        except Exception as e:
            print("no shares for", t, e)
    OUT.mkdir(parents=True, exist_ok=True)
    s = pd.Series(out, name="shares")
    s.to_csv(path)
    return s


def load():
    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    names = list(json.loads(SP100.read_text())["stocks"]) + ["SPY"]
    q = ",".join("?" * len(names))
    adj = pd.read_sql(f"SELECT symbol, date, close FROM stock_bars_split_adj WHERE symbol IN ({q})", db, params=names)
    raw = pd.read_sql(f"SELECT symbol, date, close FROM stock_bars_daily WHERE symbol IN ({q})", db, params=names)
    adj = adj.pivot(index="date", columns="symbol", values="close").sort_index()
    raw = raw.pivot(index="date", columns="symbol", values="close").sort_index().reindex(adj.index)
    return db, adj, raw


def calls_on(db, sym: str, day: str) -> pd.DataFrame:
    return pd.read_sql("""SELECT symbol, expiration, strike, vwap, close, volume FROM option_bars_daily
                          WHERE underlying = ? AND date = ? AND type = 'call'""", db, params=(sym, day))


def pick_call(db, sym: str, day: str, spot: float):
    c = calls_on(db, sym, day)
    if c.empty:
        return None
    c["dte"] = (pd.to_datetime(c["expiration"]) - pd.Timestamp(day)).dt.days
    c = c[(c["dte"] >= DTE_MIN) & (c["dte"] <= DTE_MAX) & (c["volume"] > 0)]
    if c.empty:
        return None
    exp = c.loc[(c["dte"] - DTE_TARGET).abs().idxmin(), "expiration"]
    c = c[c["expiration"] == exp]
    row = c.loc[(c["strike"] - spot).abs().idxmin()]
    price = row["vwap"] if row["vwap"] and row["vwap"] > 0 else row["close"]
    return {"contract": row["symbol"], "expiration": exp, "strike": float(row["strike"]), "price": float(price)}


def price_of(db, contract: str, day: str, last: float) -> tuple[float, bool]:
    r = db.execute("SELECT vwap, close FROM option_bars_daily WHERE symbol = ? AND date = ?", (contract, day)).fetchone()
    if r and ((r[0] or 0) > 0 or (r[1] or 0) > 0):
        return float(r[0] if r[0] and r[0] > 0 else r[1]), True
    return last, False


def top20(adj: pd.DataFrame, sh: pd.Series) -> pd.DataFrame:
    cols = [c for c in adj.columns if c in sh.index]
    cap = adj[cols] * sh[cols]
    rank = cap.rank(axis=1, ascending=False)
    return rank <= TOP_N


def run() -> dict:
    sh = shares()
    db, adj, raw = load()
    days = list(adj.index)
    top = top20(adj, sh)
    hi = adj.shift(1).rolling(LOOKBACK, min_periods=LOOKBACK).max()
    opt_end = days.index(max(d for d in days if d <= OPT_END))
    trades, armed = [], {s: True for s in top.columns}
    for i in range(LOOKBACK, opt_end):
        d = days[i]
        for s in top.columns:
            px, h = adj.at[d, s], hi.at[d, s]
            if pd.isna(px) or pd.isna(h):
                continue
            if not armed[s]:
                if px >= trades_last_H(trades, s):
                    armed[s] = True
                continue
            if top.at[d, s] and px <= (1 - DROP) * h:
                armed[s] = False
                trades.append(simulate(db, s, i, float(h), days, adj, raw, opt_end))
    res = summarize([t for t in trades if t])
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([t for t in trades if t]).to_csv(OUT / "trades.csv", index=False)
    (OUT / f"results-{datetime.now().date()}.json").write_text(json.dumps(res, indent=1, default=str))
    return res


def trades_last_H(trades, s):
    for t in reversed(trades):
        if t and t["stock"] == s:
            return t["H"]
    return float("inf")


def simulate(db, s, i, H, days, adj, raw, opt_end):
    entry_i = i + 1
    if entry_i > opt_end:
        return None
    d0 = days[entry_i]
    spot = raw.at[d0, s]
    leg = pick_call(db, s, d0, spot)
    if not leg:
        return {"stock": s, "signal": days[i], "H": H, "status": "no option data", "call_ret": None}
    cash = STAKE / (leg["price"] * (1 + COST))          # contracts-worth (in option-price units)
    units, last, contract, exp, rolls, stale = cash, leg["price"], leg["contract"], leg["expiration"], 0, 0
    exit_status, j = "open at data end", entry_i
    for j in range(entry_i + 1, opt_end + 1):
        d = days[j]
        p, ok = price_of(db, contract, d, last)
        stale += not ok
        last = p
        # the stock closed back at H on the previous day -> sell today
        if adj.at[days[j - 1], s] >= H and j - 1 > entry_i - 1 and j - 1 >= entry_i:
            exit_status = "back at H"
            break
        if j - entry_i >= MAX_HOLD:
            exit_status = "gave up after 6 months"
            break
        if (pd.Timestamp(exp) - pd.Timestamp(d)).days <= ROLL_AT:
            value = units * p * (1 - COST)
            new = pick_call(db, s, d, raw.at[d, s])
            if not new:
                exit_status = "no option to roll into"
                break
            units, last, contract, exp = value / (new["price"] * (1 + COST)), new["price"], new["contract"], new["expiration"]
            rolls += 1
    d_exit = days[j]
    value = units * last * (1 - COST)
    stock_ret = adj.at[d_exit, s] / adj.at[d0, s] - 1
    spy_ret = adj.at[d_exit, "SPY"] / adj.at[d0, "SPY"] - 1
    return {"stock": s, "signal": days[i], "entry": d0, "exit": d_exit, "H": H, "status": exit_status,
            "days_held": j - entry_i, "rolls": rolls, "stale_prices": stale,
            "call_ret": value / STAKE - 1, "stock_ret": stock_ret, "spy_ret": spy_ret,
            "first_contract": leg["contract"], "entry_option_price": leg["price"]}


def boot(x: np.ndarray) -> list[float]:
    rng = np.random.default_rng(SEED)
    m = x[rng.integers(0, len(x), size=(DRAWS, len(x)))].mean(axis=1)
    return [round(float(v), 4) for v in np.percentile(m, [2.5, 97.5])]


def summarize(ts: list[dict]) -> dict:
    t = pd.DataFrame([x for x in ts if x.get("call_ret") is not None])
    out = {"made": datetime.now(ZoneInfo("America/New_York")).isoformat(timespec="seconds"), "plan": "docs/correction-calls/PLAN.md",
           "signals": len(ts), "traded": len(t), "no_option_data": sum(1 for x in ts if x.get("status") == "no option data")}
    if t.empty:
        return out

    def block(x):
        return {"trades": len(x), "made_money": round(float((x["call_ret"] > 0).mean()), 3),
                "avg_call": round(float(x["call_ret"].mean()), 4), "median_call": round(float(x["call_ret"].median()), 4),
                "worst_call": round(float(x["call_ret"].min()), 4), "best_call": round(float(x["call_ret"].max()), 4),
                "total_profit_calls": round(float(x["call_ret"].sum() * STAKE)),
                "avg_stock": round(float(x["stock_ret"].mean()), 4), "total_profit_stock": round(float(x["stock_ret"].sum() * STAKE)),
                "avg_spy": round(float(x["spy_ret"].mean()), 4), "avg_days": round(float(x["days_held"].mean()), 1)}
    out["all"] = block(t)
    out["all"]["avg_call_95"] = boot(t["call_ret"].values)
    out["status"] = t["status"].value_counts().to_dict()
    early, late = t[t["signal"] < "2026-01-01"], t[t["signal"] >= "2026-01-01"]
    out["2024-2025"] = block(early) if len(early) else {}
    out["2026"] = block(late) if len(late) else {}
    out["by_stock"] = t.groupby("stock")["call_ret"].agg(["count", "mean"]).round(3).to_dict("index")
    out["pass"] = bool(out["all"]["avg_call_95"][0] > 0 and out["2024-2025"].get("avg_call", -1) > 0
                       and out["2026"].get("avg_call", -1) > 0
                       and out["all"]["total_profit_calls"] > out["all"]["total_profit_stock"])
    return out


if __name__ == "__main__":
    cmd = sys.argv[1:2]
    if cmd == ["shares"]:
        print(shares().sort_values(ascending=False).head(25))
    elif cmd == ["run"]:
        print(json.dumps(run(), indent=1, default=str))
    else:
        raise SystemExit("usage:\n  correction_calls.py shares    # today's total share counts from Yahoo (cached)\n  correction_calls.py run       # the backtest, once")
