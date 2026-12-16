"""Credit spread decompression: are stock selloffs more likely once tight corporate bond spreads start widening fast?
Plan (fixed before results): docs/credit-decompression/PLAN.md. Research only.

    credit_decompression.py check     sanity checks only (no results shown)
    credit_decompression.py run

Test A: Moody's BAA - AAA (FRED, monthly, 1919-). Test B: the Fed's GZ spread (ebp_csv.csv, monthly, 1973-).
Stocks: French US market and T-bill (ff_daily). Output: ~/MarketData/credit_decompression/.
Spread files are downloaded by hand into its inputs/ folder (FRED BAA.csv and AAA.csv; federalreserve.gov ebp_csv.csv).
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path.home() / "MarketData" / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from options_collector import connect  # noqa: E402
import vol_managed as vm  # noqa: E402

OUT = Path.home() / "MarketData" / "credit_decompression"
# ---- fixed by the plan
TESTS = {   # tight = lowest share of the past `win` months; taken out = the owner's own examples (test B only)
    "A_baa_aaa": {"win": 240, "tight": 0.10, "start": "1940-04", "split": "1980-01", "drop": []},
    "B_gz": {"win": 120, "tight": 0.20, "start": "1984-01", "split": "2005-01",
             "drop": [("2007-07", "2008-03"), ("2018-11", "2020-05")]}}
WIDE, CHG, RECENT = 0.20, 3, 12         # widening: 3-month change in the top 20%; tight within the previous 12 months
FALL, AHEAD, COST = 0.10, 12, 0.0005    # a 10% fall within 12 months; cost per switch
P_MAX = 0.025                           # two main tests
MIN_SHIFT = 12                          # smallest slide in the luck test, months


def read(name: str, col: str) -> pd.Series:
    x = pd.read_csv(OUT / "inputs" / name)
    return pd.Series(x[col].astype(float).values, index=pd.to_datetime(x.iloc[:, 0]).dt.to_period("M"))


def signal(sp: pd.Series, win: int, pct: float, need_tight: bool = True) -> tuple[pd.Series, pd.Series]:
    """(signal on, 3-month change). Past data only."""
    roll = lambda x, f: x.rolling(win + 1).apply(f, raw=True)
    tight = roll(sp, lambda w: (w < w[-1]).mean())
    tight = (tight < pct).astype(float).where(tight.notna())
    chg = sp - sp.shift(CHG)
    rank = roll(chg, lambda w: (w < w[-1]).mean())
    wide = (chg > 0) & (rank >= 1 - WIDE)
    was_tight = tight.shift(1).rolling(RECENT).max()              # the previous 12 months, not this one
    ok = rank.notna() & was_tight.notna()
    on = wide & (was_tight == 1) if need_tight else wide
    return on[ok].astype(int), chg


def position(on: pd.Series, chg: pd.Series) -> pd.Series:
    """1 = stocks, 0 = T-bills. Out when the signal comes on, back when the 3-month change is zero or below."""
    pos, p = [], 1
    for t, v in on.items():
        p = 0 if v else (1 if p == 0 and chg[t] <= 0 else p)
        pos.append(p)
    return pd.Series(pos, index=on.index)


def worst_ahead(lvl: pd.Series, t: pd.Period, ahead: int = AHEAD) -> float:
    """Worst daily close in the next `ahead` months against this month-end's close."""
    base = lvl[:t.end_time].iloc[-1]
    nxt = lvl[(lvl.index > t.end_time) & (lvl.index <= (t + ahead).end_time)]
    return float(nxt.min() / base - 1)


def warn(on: pd.Series, worst: pd.Series) -> dict:
    """How often a selloff followed, signal months against the rest, with the sliding test for luck."""
    idx = on.index.intersection(worst.index)
    s, y = on[idx].values, (worst[idx] <= -FALL).values.astype(float)
    if s.sum() in (0, len(s)):
        return {"months": len(s), "signal_months": int(s.sum())}
    gap = lambda z: y[z == 1].mean() - y[z == 0].mean()
    slides = np.array([gap(np.roll(s, k)) for k in range(MIN_SHIFT, len(s) - MIN_SHIFT + 1)])
    return {"months": len(s), "signal_months": int(s.sum()),
            "selloff_after_signal": round(float(y[s == 1].mean()), 4),
            "selloff_after_others": round(float(y[s == 0].mean()), 4),
            "gap": round(float(gap(s)), 4), "p_luck": round(float((1 + (slides >= gap(s)).sum()) / (1 + len(slides))), 4),
            "avg_worst_fall_signal": round(float(worst[idx].values[s == 1].mean()), 4),
            "avg_worst_fall_others": round(float(worst[idx].values[s == 0].mean()), 4)}


def money(r: pd.Series) -> dict:
    lvl = pd.concat([pd.Series([1.0]), (1 + r).cumprod()])
    return {"$10k_becomes": round(float(10000 * lvl.iloc[-1])), "per_year": round(float(lvl.iloc[-1] ** (12 / len(r)) - 1), 4),
            "worst_fall": round(float((lvl / lvl.cummax() - 1).min()), 3)}


def strat(pos: pd.Series, R: pd.Series, rf: pd.Series) -> pd.Series:
    """Position decided at a month end earns the next month's return."""
    w = pos.shift(1).reindex(R.index).dropna()
    return w * R[w.index] + (1 - w) * rf[w.index] - COST * w.diff().abs().fillna(0)


def episodes(on: pd.Series, lvl: pd.Series, R: pd.Series) -> list[dict]:
    """Signal months less than a year apart count as one period."""
    eps, k0 = [], None
    for k, (t, v) in enumerate(on.items()):
        if v:
            if k0 is None or k - k0 > 12:
                eps.append([t, t, 1])
            else:
                eps[-1][1], eps[-1][2] = t, eps[-1][2] + 1
            k0 = k
    out = []
    for a, b, n in eps:
        if a > R.index[-1]:
            continue
        path = lvl[(lvl.index > a.start_time) & (lvl.index <= (b + AHEAD).end_time)]
        from_first = lvl[lvl.index > a.end_time]
        base = lvl[:a.end_time].iloc[-1]
        hit = from_first[from_first <= (1 - FALL) * base]
        dd = path / path.cummax() - 1
        out.append({"first": str(a), "last": str(b), "months_on": n, "worst_12m_after_first": round(worst_ahead(lvl, a), 3),
                    "worst_12m_after_last": round(worst_ahead(lvl, b), 3) if b < R.index[-1] else None, "last_has_full_12m": bool(b + AHEAD <= R.index[-1]),
                    "already_below_12m_high_at_first": round(float(base / lvl[(lvl.index > (a - 12).end_time) & (lvl.index <= a.end_time)].max() - 1), 3),
                    "stocks_first_to_last": round(float(lvl[:b.end_time].iloc[-1] / base - 1), 3),
                    "deepest_fall_from_a_high_first_to_last_plus_12m": round(float(dd.min()), 3), "bottom": str(dd.idxmin().date()),
                    "first_day_10pct_below_first_signal": str(hit.index[0].date()) if len(hit) else None})
    return out


def selloffs(lvl: pd.Series, on: pd.Series, start: str) -> list[dict]:
    """Falls of 10%+ from a record high, peaks a year or more after the first possible signal, and whether the signal was on in the 12 months to the peak."""
    out, hi = [], lvl.cummax()
    grp = (lvl == hi).cumsum()
    for _, g in lvl.groupby(grp):
        d = g / g.iloc[0] - 1
        p = g.index[0].to_period("M")
        if d.min() <= -FALL and p >= pd.Period(start, "M") + 12:
            w = on[(on.index < p) & (on.index >= p - 12)]
            out.append({"peak": str(g.index[0].date()), "bottom": str(d.idxmin().date()), "fall": round(float(d.min()), 3),
                        "signal_months_in_year_before": int(w.sum())})
    return out


def load():
    d = vm.load(connect(), "us")
    return (1 + d["ex"] + d["rf"]).cumprod(), vm.monthly(d)[["R", "rf"]], {
        "A_baa_aaa": (read("BAA.csv", "BAA") - read("AAA.csv", "AAA")).dropna(), "B_gz": read("ebp_csv.csv", "gz_spread")}


def check() -> None:
    lvl, mo, spreads = load()
    for k, sp in spreads.items():
        c = TESTS[k]
        on, _ = signal(sp, c["win"], c["tight"])
        on = on[c["start"]:]
        print(k, "starts", on.index[0], "| months on", int(on[:"2026-11"].sum()), "of", len(on[:"2026-11"]))
        assert len(pd.period_range(sp.index[0], sp.index[-1], freq="M")) == len(sp), "no missing months"
        assert signal(sp[:"2008-04"], c["win"], c["tight"])[0][c["start"]:].equals(on[:"2008-04"]), "no future data"
    R, rf = mo["R"], mo["rf"]
    full = strat(pd.Series(1, index=mo.index), R, rf)
    assert np.allclose(full, R[full.index]) and np.allclose(strat(pd.Series(0, index=mo.index), R, rf), rf.iloc[1:])
    assert abs(worst_ahead(lvl, pd.Period("1987-09", "M")) + 0.31) < 0.05, "1987 crash shows up"
    i = pd.period_range("1900-01", periods=1000, freq="M")
    y = pd.Series(np.where(np.arange(1000) % 200 < 30, -.2, 0.), index=i)
    assert warn((y < 0).astype(int), y)["gap"] == 1, "a planted signal is found"
    i = i[:6]
    assert list(position(pd.Series([0, 1, 0, 0, 0, 1], i), pd.Series([1, 1, 1, 0, 1, 1], i))) == [1, 0, 0, 1, 1, 0]
    print("checks passed")


def one(c: dict, sp: pd.Series, lvl: pd.Series, mo: pd.DataFrame) -> dict:
    R, rf, a, split = mo["R"], mo["rf"], c["start"], c["split"]
    on, chg = signal(sp, c["win"], c["tight"])
    on = on[a:]
    pos = position(on, chg)
    before = str(pd.Period(split, "M") - 1)
    ahead = lambda n: pd.Series({t: worst_ahead(lvl, t, n) for t in pd.period_range(a, R.index[-1] - n, freq="M")})
    worst = ahead(AHEAD)
    split_up = lambda s: {"full": warn(s, worst), f"{a[:4]}-{before[:4]}": warn(s[:before], worst),
                          f"{split[:4]}-2025": warn(s[split:], worst)}
    q1 = split_up(on)
    if c["drop"]:
        keep = pd.Series(True, index=on.index)
        for x, y in c["drop"]:
            keep[(on.index >= x) & (on.index <= y) & (on == 1)] = False
        q1["without_owner_examples"] = warn(on[keep], worst)
        q1["without_owner_examples"]["p_luck"] = None             # gaps in time: no sliding test, sign only
    ml = (1 + R).cumprod()
    tr = (ml > ml.rolling(10).mean()).astype(float).where(ml.rolling(10).count() == 10)
    q2 = {}
    for name, x, y in (("full", a, None), ("first_half", a, before), ("second_half", split, None)):
        s = strat(pos, R, rf)[x:y]
        late = strat(pos.shift(1), R, rf).reindex(s.index).fillna(R)
        q2[name] = {"first_month": str(s.index[0]), "last_month": str(s.index[-1]), "rule": money(s),
                    "buy_and_hold": money(R[s.index]), "trend_10m": money(strat(tr, R, rf)[s.index]),
                    "acted_on_a_month_later_info": money(late),
                    "share_of_months_out": round(float(1 - pos.shift(1)[s.index].mean()), 3)}
    trades = []
    for t in pos.index[(pos == 0) & (pos.shift(1, fill_value=1) == 1)]:
        back = pos[t:][pos[t:] == 1]
        if t < R.index[-1]:
            end = back.index[0] if len(back) else R.index[-1]
            trades.append({"sold": str(t), "back_in": str(end) if len(back) else "still out",
                           "stocks_while_out": round(float(ml[:end].iloc[-1] / ml[t] - 1), 3)})
    money_up = all(q2[k]["rule"]["$10k_becomes"] > q2[k]["buy_and_hold"]["$10k_becomes"] for k in ("full", "second_half"))
    safer = q2["full"]["rule"]["worst_fall"] > q2["full"]["buy_and_hold"]["worst_fall"]
    return {"verdict_warning": "pass" if all(v["gap"] > 0 for v in q1.values()) and q1["full"]["p_luck"] < P_MAX else "fail",
            "verdict_money": "pass" if money_up else "safer, not better" if safer else "fail",
            "question1": q1, "question2": q2, "trades": trades, "periods": episodes(on, lvl, R),
            "selloffs": selloffs(lvl, on, a),
            "info_3_and_6_months": {n: warn(on, ahead(n)) for n in (3, 6)},
            "info_known_a_month_later": warn(on.shift(1).dropna().astype(int), worst),
            "info_any_fast_widening": split_up(signal(sp, c["win"], c["tight"], need_tight=False)[0][a:]),
            "now": {str(t): {"spread": round(float(sp[t]), 2), "signal": int(on[t])} for t in on.index[-3:]}}


def run() -> dict:
    lvl, mo, spreads = load()
    res = {"made": datetime.now().isoformat(timespec="seconds"), "plan": "docs/credit-decompression/PLAN.md"}
    res |= {k: one(TESTS[k], sp, lvl, mo) for k, sp in spreads.items()}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"results-{datetime.now().date()}.json").write_text(json.dumps(res, indent=1))
    return res


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        check()
    elif sys.argv[1:] == ["run"]:
        print(json.dumps(run(), indent=1))
    else:
        raise SystemExit(__doc__)
