"""Climb tab, rock model v2 (2026-12-15): is there still water on the rock? Replaces "drying hours owed per inch".

A heat-and-water balance on a vertical wall, hour by hour (10-minute steps). Nothing is weighted by hand: sun, wind,
warmth and dry air act through physics, so their influence changes with conditions.
  - WATER on the face (mm): rain and snowmelt fill it up to `rock_water_mm` (what rock and cracks can hold); anything
    beyond that runs off, so a big storm needs no more drying than a moderate one. Evaporation empties it; humid air
    on cold rock adds to it (condensation). Dry = under DRY_MM.
  - EVAPORATION = h / gamma x (vapour pressure at the ROCK's temperature - vapour pressure of the air).
  - WIND: h = 1.4 + 6.5 v when it blows onto the wall, 1.4 + 4.4 v on a sheltered (leeward) wall, v in m/s at the rock
    (published building-wall fits, University of Debrecen). Airport/model wind is cut by `wind_at_rock` (trees, hillside).
  - SUN: the sun's height and bearing for that date, hour and place; the direct beam counts by the angle at which it
    hits the wall, light from the sky and ground separately. `sun_open` is the share that trees and terrain let through.
  - ROCK TEMPERATURE: about 10 cm of granite warmed by sun, cooled by wind, evaporation and the night sky, and tied to
    the last days' average air temperature deeper in. Below 32F the water is ice, which evaporates much more slowly;
    a cold wind gets it there faster.
  - SEEPS count only where they are known (seepage HIGH: rain and melt over weeks), or, elsewhere, while snow lies on
    the ground and is melting (owner's rule, 2026-12-15).

Probability = share of runs in which the rock is dry at midday of the climbing window and no real rain falls in it.
Runs = every member of the American and European ensembles (each model counts half) x `draws` settings picked evenly
across the unknowns' ranges. Chances for days further out are vaguer because the members spread out.
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np

VERSION = "rock-v2"
TZ = ZoneInfo("America/New_York")
FIELDS = ("rain", "t", "td", "wind", "dir", "dni", "dhi", "ghi", "cloud")  # mm, C, C, m/s, deg, W/m2 x3, 0-1
COMPASS = {n: i * 22.5 for i, n in enumerate(
    ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"))}
DRY_MM = 0.05
GAMMA = 0.066            # kPa/K
SIGMA = 5.67e-8
HEAT = 2650 * 790 * 0.10  # J/K per m2: 10 cm of granite
DEEP = 2.8 / 0.5          # W/m2K: conduction to rock half a metre in
ABSORB = 0.7              # share of sunlight wet granite absorbs
STEPS = 6                 # per hour


def sun_position(when: datetime, lat: float, lon: float) -> tuple[float, float]:
    """(height above the horizon, compass bearing) of the sun, degrees (NOAA's short formulas)."""
    u = when.astimezone(timezone.utc)
    g = 2 * math.pi / 365 * (u.timetuple().tm_yday - 1 + (u.hour + u.minute / 60 - 12) / 24)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g)
                    - 0.040849 * math.sin(2 * g))
    dec = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
           + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    ha = math.radians((u.hour * 60 + u.minute + eqt + 4 * lon) / 4 - 180)
    la = math.radians(lat)
    alt = math.asin(math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(ha))
    az = math.atan2(-math.sin(ha), math.tan(dec) * math.cos(la) - math.sin(la) * math.cos(ha))
    return math.degrees(alt), math.degrees(az) % 360


def vapour(t):
    """Saturation vapour pressure, kPa: over water above freezing, over ice below."""
    return np.where(t >= 0, 0.6108 * np.exp(17.27 * t / (t + 237.3)), 0.6108 * np.exp(21.875 * t / (t + 265.5)))


def draws(crag: dict, S: dict) -> dict[str, np.ndarray]:
    """Settings for each run: evenly spread over each unknown's range, shuffled with a fixed seed."""
    n, rng = S["draws"], np.random.default_rng(7)
    spread = lambda: (rng.permutation(n) + 0.5) / n  # noqa: E731
    between = lambda r: r[0] + (r[1] - r[0]) * spread()  # noqa: E731
    lo, hi = S["rock_water_mm"]
    water = lo * (hi / lo) ** spread()
    wind, opn, seep = between(S["wind_at_rock"]), between(S["sun_open"]), between(S["seep_spread"])
    known = COMPASS.get(crag.get("aspect"))
    if known is None:  # unknown direction: all eight, so the odds carry that doubt
        face = np.floor(spread() * 8) * 45.0
    else:
        face = known + between((-20, 20))  # walls wander
    return {"water": water, "wind": wind, "open": opn, "seep": seep, "face": face % 360}


def advance(st: dict, P: dict, w: dict, alt: float, az: float, S: dict, known_seep: bool) -> dict:
    """One hour. st: water (mm), rock temp, deep temp, snowpack / seep index / 24 h melt (inches of water)."""
    rain, t, td = w["rain"], w["t"], w["td"]
    ea = vapour(np.minimum(td, t))
    snow = np.where(t <= (S["rain_snow_f"] - 32) / 1.8, rain, 0.0)
    liquid = rain - snow
    swe = st["swe"] + snow / 25.4
    melt = np.minimum(swe, S["melt_in_per_f_day"] * np.maximum(t, 0) * 1.8 / 24)
    swe = swe - melt
    store = np.minimum(P["water"], st["store"] + liquid + melt * 25.4)
    seep = st["seep"] * 0.5 ** (1 / (S["seep_half_life_days"] * 24)) + liquid / 25.4 * known_seep + melt
    melt24 = st["melt24"] * (1 - 1 / 24) + melt

    # Sun on a vertical wall
    hit = max(math.cos(math.radians(alt)), 0.0) * np.maximum(np.cos(np.radians(az - P["face"])), 0) if alt > 0 else 0.0
    sun = w["dni"] * hit * P["open"]
    light = ABSORB * (sun + 0.5 * w["dhi"] * P["open"] + 0.5 * 0.2 * w["ghi"])
    # Night-sky cooling: a wall sees half the sky, less under trees
    ta = t + 273.15
    clear = 1.24 * (ea * 10 / ta) ** (1 / 7)
    sky = np.minimum(clear * (1 - 0.84 * w["cloud"]) + 0.84 * w["cloud"], 1.0)
    # Wind, by the angle it meets the wall
    facing = np.where(np.isnan(w["dir"]), 0.0, np.cos(np.radians(np.nan_to_num(w["dir"]) - P["face"])))
    h = 1.4 + (5.45 + 1.05 * facing) * w["wind"] * P["wind"]

    ts, dt, evap = st["ts"], 3600 / STEPS, 0.0
    deep = st["deep"] + (t - st["deep"]) / (24 * 5)
    for _ in range(STEPS):
        lam = np.where(ts >= 0, 2.49e6, 2.83e6)
        flux = h / GAMMA * (vapour(ts) - ea) / lam * dt  # mm this step; negative = condensation
        flux = np.where(rain > 0.1, 0.0, np.clip(flux, store - P["water"], store))
        store = store - flux
        evap = evap + np.maximum(flux, 0)
        lw = 0.5 * P["open"] * 0.95 * SIGMA * (sky * ta ** 4 - (ts + 273.15) ** 4) + (1 - 0.5 * P["open"]) * 5.0 * (t - ts)
        ts = ts + (light + lw + h * (t - ts) + DEEP * (deep - ts) - flux * lam / dt) / HEAT * dt
    return {"store": store, "ts": ts, "deep": deep, "swe": swe, "seep": seep, "melt24": melt24, "sun": sun, "evap": evap}


def seeping(st: dict, P: dict, S: dict, known: bool):
    if known:
        return st["seep"] >= S["seep_running_in"]["HIGH"] * P["seep"]
    return (st["swe"] >= 0.02) & (st["melt24"] >= S["snow_seep_melt_in"])


def run(crag: dict, S: dict, times: list[str], past: dict[str, np.ndarray], n_past: int,
        members: list[tuple[str, dict[str, np.ndarray]]], days: list[str], spinup_days: int = 14) -> dict:
    """times: hour labels (each marks its hour's END, Eastern). past: arrays for times[:n_past], measured where possible.
    members: [(model, arrays for every label; only times[n_past:] are read)]. Returns {date: odds and typical values}."""
    P, K, known = draws(crag, S), S["draws"], crag.get("seepage") == "HIGH"
    angles = [sun_position(datetime.fromisoformat(x).replace(tzinfo=TZ) - timedelta(minutes=30), crag["lat"], crag["lon"]) for x in times]
    zero = np.zeros(K)
    t0 = float(past["t"][:72].mean()) if n_past >= 72 else float(past["t"][:max(n_past, 1)].mean())
    start = max(0, n_past - 24 * spinup_days)
    st = {"store": P["water"].copy(), "ts": zero + t0, "deep": zero + t0, "swe": zero, "seep": zero, "melt24": zero}
    for i in range(start):  # older weeks: only snowpack and seeps matter
        rain, t = past["rain"][i], past["t"][i]
        snow = rain if t <= (S["rain_snow_f"] - 32) / 1.8 else 0.0
        swe = st["swe"] + snow / 25.4
        melt = np.minimum(swe, S["melt_in_per_f_day"] * max(t, 0) * 1.8 / 24)
        st["swe"] = swe - melt
        st["seep"] = st["seep"] * 0.5 ** (1 / (S["seep_half_life_days"] * 24)) + (rain - snow) / 25.4 * known + melt
        st["deep"] = st["deep"] + (t - st["deep"]) / 120
        st["melt24"] = st["melt24"] * (1 - 1 / 24) + melt
    st["ts"] = st["deep"].copy()

    c0, c1 = S["climb_hours"]
    mid = (c0 + c1) // 2
    weights = np.full(K, 1 / K)
    out, keep = {}, {}
    for i, label in enumerate(times):
        if i < start:
            continue
        if i == n_past and members:  # fan out: every member with every draw
            M = len(members)
            P = {k: np.tile(v, M) for k, v in P.items()}
            st = {k: np.tile(np.broadcast_to(v, K), M) for k, v in st.items()}
            for d in keep.values():
                d["wet"] = np.tile(d["wet"], M)
                for k in ("store", "ts", "swe", "frozen", "seeps", "high"):
                    if k in d:
                        d[k] = np.tile(np.broadcast_to(d[k], K), M)
            count = {m: sum(x == m for x, _ in members) for m, _ in members}
            weights = np.repeat([1 / (len(count) * count[m] * K) for m, _ in members], K)
            stack = {f: np.repeat(np.array([x[f] for _, x in members]), K, axis=0) for f in FIELDS}
        w = {f: past[f][i] for f in FIELDS} if i < n_past or not members else {f: stack[f][:, i] for f in FIELDS}
        st = advance(st, P, w, *angles[i], S, known)
        day, hr = label[:10], int(label[11:13])
        if day not in days:
            continue
        n = len(P["water"])
        d = keep.setdefault(day, {"wet": np.zeros(n, bool), "high": np.full(n, -99.0)})
        if c0 < hr <= c1:
            d["wet"] = d["wet"] | (np.broadcast_to(w["rain"], n) >= S["rain_no_in"] * 25.4)
            d["high"] = np.maximum(d["high"], w["t"])
        if hr == mid:
            run_ = seeping(st, P, S, known)
            cold = st["ts"] < 0
            d.update(store=st["store"], ts=st["ts"], swe=st["swe"], seeps=run_, frozen=cold & (st["store"] > DRY_MM))

    for day, d in keep.items():
        if "store" not in d:
            continue
        n = len(weights)
        ice_seep = d["seeps"] & (d["high"] <= (S["ice_high_f"] - 32) / 1.8) & (d["ts"] < 1)
        snowy = d["swe"] >= S["snow_on_ground_in"]
        damp = d["store"] > DRY_MM
        ok = ~(d["wet"] | snowy | ice_seep | damp)
        share = lambda x: float((np.broadcast_to(x, n) * weights).sum())  # noqa: E731
        why = {"rain": share(d["wet"]), "snow": share(snowy & ~d["wet"]), "ice": share((ice_seep | d["frozen"]) & ~snowy & ~d["wet"]),
               "damp": share(damp & ~d["frozen"] & ~ice_seep & ~snowy & ~d["wet"]), "seeps": share(d["seeps"] & ok) * (1 - S["seep_cap"])}
        out[day] = {"prob": share(ok * np.where(d["seeps"], S["seep_cap"], 1.0)), "why": {k: round(v, 3) for k, v in why.items()},
                    "water_mm": round(float(np.median(d["store"])), 2), "rock_f": round(float(np.median(d["ts"])) * 1.8 + 32, 0),
                    "seeps": round(share(d["seeps"]), 2)}
    return out
