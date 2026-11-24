"""A question, not a strategy: what if you'd bought 20%-out-of-the-money NVIDIA calls every day that NVIDIA
closed 20% or more below its close 20 trading days earlier? Write-up: docs/nvda-otm-calls/README.md.

Rules (fixed before running):
- Signal: on day d, NVIDIA's split-adjusted close is at least 20% below its close 20 trading days before.
- Buy on the next trading day, $100 per signal day: the call with the strike closest to 1.2 x the stock price
  and the expiry closest to 30 days out (25-40 allowed), at that day's average traded price plus 3%
  (far-from-the-money options cost more to trade).
- Hold to expiry. Value at expiry = stock price minus strike, or zero (adjusted for the June 2024 split).
- Calls not yet expired are valued at their latest daily traded price (Alpaca), minus 3%.
Real traded prices only: option_bars_daily (Feb 2024 to Nov 17 2026), then Alpaca's daily option bars fetched
live for the days after (contract list from alpaca_contracts). Nothing fetched is stored.

    nvda_otm_calls.py               # hold to expiry
    nvda_otm_calls.py --bracket 0.2 # sell when the call is 20% up or 20% down (owner's follow-up)

Bracket version: from the day after buying, each day's option high/low is checked against +/-20% of the price
paid before costs. A take-profit fills at the target (or the open, if it opened above); a stop fills at the stop
(or the open, if it opened below). If both are touched on the same day, the stop is assumed to come first
(the cautious choice, since daily bars don't show the order). 3% cost on the sale. Untouched calls are held to
expiry as before.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd
import sys

sys.path.insert(0, str(Path.home() / "MarketData" / "app"))
from options_collector import ALPACA_DATA, alpaca, load_keys  # noqa: E402

DB = Path.home() / "MarketData" / "options.db"
OUT = Path.home() / "MarketData" / "nvda_otm_calls"
SYM, LOOK, FALL, OTM, DTE, DTE_LO, DTE_HI, STAKE, COST = "NVDA", 20, 0.20, 1.20, 30, 25, 40, 100.0, 0.03


BRACKET = float(sys.argv[sys.argv.index("--bracket") + 1]) if "--bracket" in sys.argv else None
_ohlc: dict[str, dict[str, tuple]] = {}


def live_bars(symbols: list[str], start: str) -> dict[str, dict[str, float]]:
    """Daily option bars from Alpaca (not stored): {contract: {date: vwap or close}}. Keeps open/high/low too."""
    keys, out = load_keys(), {}
    for i in range(0, len(symbols), 50):
        b = alpaca(ALPACA_DATA, "/v1beta1/options/bars", keys, symbols=",".join(symbols[i:i + 50]), timeframe="1Day", start=start, limit=10000)
        for sym, bars in (b.get("bars") or {}).items():
            out[sym] = {x["t"][:10]: (x.get("vw") or x["c"]) for x in bars}
            _ohlc.setdefault(sym, {}).update({x["t"][:10]: (x["o"], x["h"], x["l"], x["c"]) for x in bars})
    return out


def daily_ohlc(db, contract: str, after: str, opt_last: str) -> list[tuple]:
    """(date, open, high, low) for each day after `after`: stored history, then fetched live."""
    rows = db.execute("SELECT date, open, high, low FROM option_bars_daily WHERE symbol=? AND date>? ORDER BY date",
                      (contract, after)).fetchall()
    if not _ohlc.get(contract):
        live_bars([contract], opt_last)
    rows += [(d, o, h, l) for d, (o, h, l, c) in sorted(_ohlc.get(contract, {}).items()) if d > max(after, opt_last)]
    return rows


def bracket_exit(db, contract: str, entry_day: str, base: float, expiry: str, opt_last: str):
    up, down = base * (1 + BRACKET), base * (1 - BRACKET)
    for d, o, h, l in daily_ohlc(db, contract, entry_day, opt_last):
        if d > expiry:
            break
        if l is not None and l <= down:
            return d, min(down, o if o is not None else down), "stop -20%"
        if h is not None and h >= up:
            return d, max(up, o if o is not None else up), "target +20%"
    return None


def main() -> None:
    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    s = lambda t: pd.read_sql(f"SELECT date, close FROM {t} WHERE symbol=? ORDER BY date", db, params=(SYM,), index_col="date")["close"]  # noqa: E731
    adj, raw = s("stock_bars_split_adj"), s("stock_bars_daily")
    adj.index, raw.index = pd.to_datetime(adj.index), pd.to_datetime(raw.index)
    raw = raw.reindex(adj.index)
    days = adj.index
    opt_last = pd.Timestamp(db.execute("SELECT max(date) FROM option_bars_daily WHERE underlying=?", (SYM,)).fetchone()[0])
    snap = db.execute("SELECT max(run_id), max(ts) FROM stock_snapshots WHERE symbol=?", (SYM,)).fetchone()
    rows = []
    for i in range(LOOK, len(days) - 1):
        d = days[i]
        if adj.iloc[i] > (1 - FALL) * adj.iloc[i - LOOK]:
            continue
        e = days[i + 1]
        r = {"signal": d.date(), "buy_day": e.date(), "fall_20d": round(adj.iloc[i] / adj.iloc[i - LOOK] - 1, 3), "stock": raw[e]}
        if e > opt_last:   # after the stored trade history: candidates from the contract list, prices fetched live
            cand = pd.read_sql("""SELECT symbol, expiration, strike FROM alpaca_contracts WHERE underlying=? AND type='call'
                                  AND fetch_date=(SELECT max(fetch_date) FROM alpaca_contracts)""", db, params=(SYM,))
            cand["dte"] = (pd.to_datetime(cand["expiration"]) - e).dt.days
            cand = cand[(cand["dte"] >= DTE_LO) & (cand["dte"] <= DTE_HI)]
            cand = cand[(cand["strike"] / (OTM * raw[e]) - 1).abs() <= 0.04]
            got = live_bars(list(cand["symbol"]), e.strftime("%Y-%m-%d"))
            cand["vwap"] = [got.get(x, {}).get(e.strftime("%Y-%m-%d")) for x in cand["symbol"]]
            c = cand[cand["vwap"].notna()].copy()
        else:
            c = pd.read_sql("""SELECT symbol, expiration, strike, vwap FROM option_bars_daily
                               WHERE underlying=? AND date=? AND type='call' AND vwap > 0""", db, params=(SYM, e.strftime("%Y-%m-%d")))
        c["dte"] = (pd.to_datetime(c["expiration"]) - e).dt.days
        c = c[(c["dte"] >= DTE_LO) & (c["dte"] <= DTE_HI)]
        if c.empty:
            r["status"] = "no traded call that day"
            rows.append(r)
            continue
        exp = c.loc[(c["dte"] - DTE).abs().idxmin(), "expiration"]
        c = c[c["expiration"] == exp]
        k = c.loc[(c["strike"] - OTM * raw[e]).abs().idxmin()]
        paid = float(k["vwap"]) * (1 + COST)
        exp_ts = pd.Timestamp(exp)
        r.update({"contract": k["symbol"], "strike": float(k["strike"]), "expiry": exp, "dte": int(k["dte"]),
                  "otm": round(float(k["strike"]) / raw[e] - 1, 3), "paid": round(paid, 3)})
        hit = bracket_exit(db, k["symbol"], e.strftime("%Y-%m-%d"), float(k["vwap"]), exp, opt_last.strftime("%Y-%m-%d")) if BRACKET else None
        if hit:
            r.update({"status": f"sold {hit[0]}: {hit[2]}", "value": round(hit[1] * (1 - COST), 3)})
        elif exp_ts <= days[-1]:
            last = days[days <= exp_ts][-1]
            s_equiv = adj[last] * (raw[e] / adj[e])          # stock at expiry, in entry-date (pre-split) dollars
            value = max(s_equiv - float(k["strike"]), 0.0)
            r.update({"status": "expired", "stock_at_expiry": round(s_equiv, 2), "value": round(value, 3)})
        else:
            hist = live_bars([k["symbol"]], e.strftime("%Y-%m-%d")).get(k["symbol"], {})
            last_day = max(hist) if hist else None
            value = float(hist[last_day]) * (1 - COST) if last_day else None
            r.update({"status": f"open, valued at {last_day}'s traded price" if value is not None else "open, no trades", "value": value})
        if r.get("value") is not None:
            r["multiple"] = round(r["value"] / paid, 3)
            r["profit"] = round(STAKE * (r["value"] / paid - 1), 2)
        rows.append(r)
    t = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    t.to_csv(OUT / ("trades-bracket.csv" if BRACKET else "trades.csv"), index=False)
    priced = t[t["profit"].notna()] if "profit" in t else t.iloc[0:0]
    summary = {"signal_days": len(t), "priced": len(priced), "invested": STAKE * len(priced),
               "returned": round(float((priced["multiple"] * STAKE).sum()), 2), "profit": round(float(priced["profit"].sum()), 2),
               "made_money": int((priced["profit"] > 0).sum()), "expired_worthless": int((priced["value"] == 0).sum()),
               "status": t["status"].value_counts().to_dict()}
    print(json.dumps(summary, indent=1, default=str))
    cols = [c for c in ("signal", "buy_day", "fall_20d", "stock", "strike", "otm", "expiry", "paid", "value", "multiple", "profit", "status") if c in t]
    print(t[cols].to_string())


if __name__ == "__main__":
    main()
