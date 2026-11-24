"""Megacap crash ladder: when a $500B+ stock falls 25% in 30 days, buy a ladder of at-the-money calls
(1, 2, 3, 6 months), sell all when the stock is 15% above entry. Plan: docs/megacap-crash-ladder/PLAN.md.
Calls are priced with Black-Scholes at the stock's own at-the-money implied volatility (see the plan).

    crash_ladder.py run
"""

from __future__ import annotations

import json
import math
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

DB = Path.home() / "MarketData" / "options.db"
OUT = Path.home() / "MarketData" / "crash_ladder"
SHARES = Path.home() / "MarketData" / "correction_calls" / "shares.csv"
# ---- fixed by the plan
CAP_MIN, FALL, WINDOW = 500e9, 0.25, "30D"
LEGS = {"1m": 30, "2m": 61, "3m": 91, "6m": 182}
STAKE_PER_LEG, COST, GAIN, RATE = 250.0, 0.015, 0.15, 0.04


def ncdf(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def bs_call(S: float, K: float, days: float, vol: float) -> float:
    if days <= 0:
        return max(S - K, 0.0)
    t = days / 365.0
    d1 = (math.log(S / K) + (RATE + vol * vol / 2) * t) / (vol * math.sqrt(t))
    return S * ncdf(d1) - K * math.exp(-RATE * t) * ncdf(d1 - vol * math.sqrt(t))


def load():
    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    sh = pd.read_csv(SHARES, index_col=0)["shares"]
    q = ",".join("?" * len(sh))
    adj = pd.read_sql(f"SELECT symbol, date, close FROM stock_bars_split_adj WHERE symbol IN ({q})", db, params=list(sh.index))
    raw = pd.read_sql(f"SELECT symbol, date, close FROM stock_bars_daily WHERE symbol IN ({q})", db, params=list(sh.index))
    iv = pd.read_sql("SELECT underlying AS symbol, date, cvol FROM direction_iv_daily WHERE min_trades = 5", db)
    piv = lambda d, c: d.pivot(index="date", columns="symbol", values=c).sort_index()   # noqa: E731
    adj, raw, iv = piv(adj, "close"), piv(raw, "close"), piv(iv, "cvol")
    for f in (adj, raw, iv):
        f.index = pd.to_datetime(f.index)
    raw = raw.reindex(adj.index)
    iv = iv.reindex(adj.index).ffill(limit=10)        # carry the last volatility up to 10 trading days
    return db, sh, adj, raw, iv


def real_price(db, sym: str, day: pd.Timestamp, strike_hint: float, target_days: int):
    """Real traded call price nearest to the modelled 1-month leg, for the check."""
    r = pd.read_sql("""SELECT expiration, strike, vwap FROM option_bars_daily WHERE underlying=? AND date=? AND type='call'
                       AND vwap > 0""", db, params=(sym, day.strftime("%Y-%m-%d")))
    if r.empty:
        return None
    r["dte"] = (pd.to_datetime(r["expiration"]) - day).dt.days
    r = r[(r["dte"] - target_days).abs() <= 7]
    if r.empty:
        return None
    row = r.loc[((r["strike"] - strike_hint).abs() + (r["dte"] - target_days).abs() * 0.01).idxmin()]
    return {"strike": float(row["strike"]), "dte": int(row["dte"]), "price": float(row["vwap"])}


def run() -> dict:
    db, sh, adj, raw, iv = load()
    cap = adj * sh.reindex(adj.columns)
    fall = adj / adj.rolling(WINDOW).max() - 1
    days = adj.index
    cases, busy_until = [], {}
    for i, d in enumerate(days[:-1]):
        for s in adj.columns:
            if busy_until.get(s) is not None and d <= busy_until[s]:
                continue
            if not (fall.at[d, s] <= -FALL and cap.at[d, s] >= CAP_MIN):
                continue
            c = trade(db, s, i, days, adj, raw, iv)
            cases.append(c)
            busy_until[s] = c.get("exit_date_ts") or days[-1]
    for c in cases:
        c.pop("exit_date_ts", None)
    t = pd.DataFrame([c for c in cases if c.get("ladder_ret") is not None])
    res = {"made": datetime.now(ZoneInfo("America/New_York")).isoformat(timespec="seconds"),
           "plan": "docs/megacap-crash-ladder/PLAN.md", "cases": cases}
    if not t.empty:
        res["totals"] = {"cases": len(t), "ladder_profit_per_1000": round(float(t["ladder_ret"].sum() * 1000)),
                         "stock_profit_per_1000": round(float(t["stock_ret"].sum() * 1000)),
                         "ladder_made_money": int((t["ladder_ret"] > 0).sum()),
                         **{f"{k}_profit_per_1000": round(float(t[f"{k}_ret"].sum() * 1000)) for k in LEGS}}
        closed = t[t["status"] != "open at data end"]
        res["totals_closed_only"] = {"cases": len(closed), "ladder_profit_per_1000": round(float(closed["ladder_ret"].sum() * 1000)),
                                     "stock_profit_per_1000": round(float(closed["stock_ret"].sum() * 1000))}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"results-{datetime.now().date()}.json").write_text(json.dumps(res, indent=1, default=str))
    return res


def trade(db, s, i, days, adj, raw, iv) -> dict:
    sig, e = days[i], i + 1
    d0 = days[e]
    out = {"stock": s, "signal": str(sig.date()), "entry": str(d0.date()), "fall_30d": round(float(adj.at[sig, s] / adj[s].loc[sig - pd.Timedelta(days=30):sig].max() - 1), 3)}
    S0, A0, v0 = raw.at[d0, s], adj.at[d0, s], iv.at[d0, s]
    if pd.isna(v0) or pd.isna(S0):
        out.update({"status": "no volatility data", "ladder_ret": None})
        return out
    K, split = S0, S0 / A0                                         # strike in raw dollars; raw/adjusted ratio at entry
    target = A0 * (1 + GAIN)
    exit_j, status = None, "open at data end"
    for j in range(e + 1, len(days)):
        if (days[j] - d0).days > max(LEGS.values()):
            exit_j, status = j, "all legs expired"
            break
        if adj.at[days[j - 1], s] >= target and j - 1 > e - 1:
            exit_j, status = j, "up 15%, sold"
            break
    if exit_j is None:
        exit_j = len(days) - 1
    dx = days[exit_j]
    legs, total_in, total_out = {}, 0.0, 0.0
    for name, life in LEGS.items():
        p0 = bs_call(S0, K, life, v0) * (1 + COST)
        expiry = d0 + pd.Timedelta(days=life)
        if dx >= expiry:                                            # expired before the exit: settle at expiry
            k = days[days <= expiry][-1]
            S_exp = adj.at[k, s] * split
            p1 = max(S_exp - K, 0.0) * (1 - COST if S_exp > K else 1)
        else:
            vx = iv.at[dx, s] if not pd.isna(iv.at[dx, s]) else v0
            p1 = bs_call(adj.at[dx, s] * split, K, (expiry - dx).days, vx) * (1 - COST)
        legs[name] = round(p1 / p0 - 1, 4)
        total_in += STAKE_PER_LEG
        total_out += STAKE_PER_LEG * (p1 / p0)
    check = real_price(db, s, d0, K, LEGS["1m"])
    out.update({"exit": str(dx.date()), "days_held": int(exit_j - e), "status": status,
                "stock_ret": round(float(adj.at[dx, s] / A0 - 1), 4), "ladder_ret": round(total_out / total_in - 1, 4),
                **{f"{k}_ret": v for k, v in legs.items()}, "iv_at_entry": round(float(v0), 3),
                "model_vs_real_1m": None if not check else round(bs_call(S0, check["strike"], check["dte"], v0) / check["price"] - 1, 3),
                "exit_date_ts": dx})
    return out


if __name__ == "__main__":
    if sys.argv[1:] != ["run"]:
        raise SystemExit(__doc__)
    r = run()
    print(json.dumps({k: v for k, v in r.items() if k != "cases"}, indent=1, default=str))
    print(pd.DataFrame(r["cases"]).drop(columns=["exit_date_ts"], errors="ignore").to_string())
