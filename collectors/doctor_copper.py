"""Doctor Copper: move to T-bills when copper falls hard while stocks are still near their highs, come back
when copper recovers. Plan (fixed before results): docs/doctor-copper/PLAN.md. Research only.

    doctor_copper.py run <world-bank CMO-Historical-Data-Monthly.xlsx>

Copper: World Bank monthly LME average 1960-2025 (the file is passed in, not stored), FRED PCOPPUSDM for 2026;
daily check with Yahoo HG=F. Stocks: French US market and T-bill (ff_daily). Output: ~/MarketData/doctor_copper/.
"""

from __future__ import annotations

import io
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path.home() / "MarketData" / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from options_collector import connect, http_get  # noqa: E402
import vol_managed as vm  # noqa: E402

OUT = Path.home() / "MarketData" / "doctor_copper"
# ---- fixed by the plan
PCT, NEAR_HIGH, COST = 0.10, 0.05, 0.0005
M_WIN, M_HIGH, M_MIN_HIST = 3, 12, 120            # months
D_WIN, D_HIGH, D_MIN_HIST = 63, 252, 5 * 252      # trading days
START_M = "1970-01"
NBER_PEAKS = ["1969-12", "1973-11", "1980-01", "1981-07", "1990-07", "2001-03", "2007-12", "2020-02"]


def copper_monthly(xlsx: str) -> tuple[pd.Series, dict]:
    x = pd.read_excel(xlsx, sheet_name="Monthly Prices", header=None)
    r, c = next((i, j) for i in range(10) for j, v in enumerate(x.iloc[i]) if "Copper" in str(v))
    wb = x.iloc[r + 2:, [0, c]].dropna()
    wb = pd.Series(wb.iloc[:, 1].astype(float).values,
                   index=pd.PeriodIndex([s.replace("M", "-") for s in wb.iloc[:, 0]], freq="M"))
    fr = pd.read_csv(io.BytesIO(http_get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=PCOPPUSDM")))
    fr = pd.Series(fr.iloc[:, 1].astype(float).values, index=pd.to_datetime(fr.iloc[:, 0]).dt.to_period("M"))
    both = wb.index.intersection(fr.index)
    gap = (fr[both] / wb[both] - 1)
    check = {"overlap_months_2025": int((both.year == 2025).sum()),
             "avg_gap_2025": round(float(gap[both.year == 2025].mean()), 4),
             "max_abs_gap_2025": round(float(gap[both.year == 2025].abs().max()), 4)}
    return pd.concat([wb, fr[fr.index > wb.index[-1]]]), check


def money(r: pd.Series) -> dict:
    lvl = (1 + r).cumprod()
    yrs = len(r) / (12 if isinstance(r.index, pd.PeriodIndex) else 252)
    return {"$10k_becomes": round(float(10000 * lvl.iloc[-1])), "per_year": round(float(lvl.iloc[-1] ** (1 / yrs) - 1), 4),
            "worst_fall": round(float((lvl / lvl.cummax() - 1).min()), 3)}


def run_rule(cu: pd.Series, mkt: pd.Series, win: int, high: int, min_hist: int) -> pd.Series:
    """1 = in stocks, 0 = in T-bills, decided at the close of each period (applies to the next)."""
    chg = cu / cu.shift(win) - 1
    cut = chg.expanding(min_periods=min_hist).quantile(PCT)       # past and present only
    lvl = (1 + mkt).cumprod()
    near = lvl >= (1 - NEAR_HIGH) * lvl.rolling(high, min_periods=high).max()
    pos, out = [], 1
    for t in chg.index:
        if np.isnan(cut.get(t, np.nan)):
            pos.append(np.nan)
            continue
        if out == 1 and chg[t] <= cut[t] and bool(near.get(t, False)):
            out = 0
        elif out == 0 and chg[t] > 0:
            out = 1
        pos.append(out)
    return pd.Series(pos, index=chg.index)


def strat(pos: pd.Series, R: pd.Series, rf: pd.Series, lag: int = 1) -> pd.Series:
    """lag 1: traded at the close it's decided (month end); lag 2: traded at the next day's close (daily)."""
    w = pos.shift(lag).reindex(R.index).dropna()
    sw = w.diff().abs().fillna(0)
    return (w * R.loc[w.index] + (1 - w) * rf.loc[w.index] - COST * sw)


def signals(pos: pd.Series, R: pd.Series, per6: int) -> list[dict]:
    lvl = (1 + R).cumprod()
    p = pos.dropna()
    out = []
    for t in p.index[(p == 0) & (p.shift(1) == 1)]:
        back = p.loc[t:][p.loc[t:] == 1]
        nxt = lvl.loc[t:].iloc[1:per6 + 1]
        peaks = [pk for pk in NBER_PEAKS if 0 <= (pd.Period(pk, "M") - pd.Period(str(t)[:7], "M")).n <= 12]
        out.append({"sell": str(t)[:10], "back_in": str(back.index[0])[:10] if len(back) else "still out",
                    "stocks_worst_next_6m": round(float(nxt.min() / lvl[t] - 1), 3) if len(nxt) else None,
                    "stocks_while_out": round(float(lvl[back.index[0]] / lvl[t] - 1), 3) if len(back) else None,
                    "recession_began_within_12m": peaks[0] if peaks else ""})
    return out


def run(xlsx: str) -> dict:
    db = connect()
    d = vm.load(db, "us")
    mo = vm.monthly(d)[["R", "rf"]]
    cu, check = copper_monthly(xlsx)
    cu = cu[cu.index <= mo.index[-1]]
    pos = run_rule(cu, mo["R"].reindex(cu.index), M_WIN, M_HIGH, M_MIN_HIST)
    res = {"made": datetime.now().isoformat(timespec="seconds"), "plan": "docs/doctor-copper/PLAN.md",
           "copper_source_check": check, "monthly": {}, "daily_check": {}}
    lvl = (1 + mo["R"]).cumprod()
    t10 = (lvl > lvl.rolling(10).mean()).astype(float).where(lvl.rolling(10).count() == 10)
    for name, a, b in (("1970-2026", START_M, None), ("1970-1999", START_M, "1999-12"), ("2000-2026", "2000-01", None)):
        sl = slice(pd.Period(a, "M"), pd.Period(b, "M") if b else None)
        s = strat(pos, mo["R"], mo["rf"]).loc[sl]
        res["monthly"][name] = {"copper_rule": money(s), "buy_and_hold": money(mo["R"].loc[s.index]),
                                "trend_10m": money(strat(t10, mo["R"], mo["rf"]).loc[s.index]),
                                "share_of_months_out": round(float(1 - pos.shift(1).loc[s.index].mean()), 3)}
    res["monthly_signals"] = signals(pos.loc[START_M:], mo["R"], 6)
    # daily check 2000-2026
    import yfinance as yf
    hg = yf.Ticker("HG=F").history(period="max", auto_adjust=False)["Close"]
    hg.index = pd.to_datetime(hg.index.tz_localize(None).date)
    hg = hg[~hg.index.duplicated()]
    R, rf = d["ex"] + d["rf"], d["rf"]
    days = R.index[R.index >= hg.index[0]]
    cud = hg.reindex(days).ffill()
    posd = run_rule(cud, R.loc[days], D_WIN, D_HIGH, D_MIN_HIST)
    sd = strat(posd, R.loc[days], rf.loc[days], lag=2)
    res["daily_check"] = {"period": f"{sd.index[0].date()} to {sd.index[-1].date()}", "copper_rule": money(sd),
                          "buy_and_hold": money(R.loc[sd.index]),
                          "share_of_days_out": round(float(1 - posd.shift(2).loc[sd.index].mean()), 3),
                          "signals": signals(posd.loc[sd.index[0]:], R.loc[days], 126)}
    m = res["monthly"]
    res["verdict"] = ("pass" if all(m[k]["copper_rule"]["$10k_becomes"] > m[k]["buy_and_hold"]["$10k_becomes"]
                                    for k in ("1970-2026", "1970-1999")) else
                      "safer, not better" if m["1970-2026"]["copper_rule"]["worst_fall"] > m["1970-2026"]["buy_and_hold"]["worst_fall"]
                      else "fail")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"results-{datetime.now().date()}.json").write_text(json.dumps(res, indent=1, default=str))
    return res


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "run":
        raise SystemExit(__doc__)
    print(json.dumps(run(sys.argv[2]), indent=1, default=str))
