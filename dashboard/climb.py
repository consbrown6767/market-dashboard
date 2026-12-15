"""Climb tab: which day this week each crag is most likely to be DRY.

THE ODDS SHOWN come from the rock model in climb_rock.py (v2, 2026-12-15; read its top comment). rock_odds() feeds it
and apply_odds() puts its answer on each day. The tally described further down is the OLD model: it still runs only so
the two can be compared against field reports (prob_old). The `climb` job saves both every 3 hours (climb_odds).

Data, fetched on demand when the tab is opened and cached on disk (cache_minutes, default 60):
  - Open-Meteo ensemble API: all 82 versions of the American and European forecasts, 8 days, for the odds.
  - Open-Meteo forecast API, history_days (30) past days + 8 ahead, hourly, one request for all crags. Past rain is the
    weather model's estimate ("modeled"), not a rain gauge.
  - NWS api.weather.gov: /points -> text forecast, and active alerts for the point.
This page writes nothing to the database (the `climb` job does). Field reports (wet / dry / partly) are saved to shared/climb_reports.json.

PAST RAIN IS MEASURED, not modeled (owner's rule, 2026-12-15: a weather model had put 2.4" on Crow Hill on Dec 7
when the gauges around it read 0.4-0.64"). See measured_rain():
  - amount: median of the nearest daily gauges (CoCoRaHS and NWS co-op observers, read about 7 am, via ACIS);
  - timing, and everything since this morning's reading: the nearest airport's hourly gauge (ASOS, via IEM).
  An hour neither covers falls back to the model and is counted in gauges.model_hours, which the page shows.
  Past temperature, humidity and wind also come from the nearest airport at a similar height (rock_odds); past sun and
  all future weather come from Open-Meteo.

The OLD dryness model (v1) is a transparent running tally, hour by hour, settings in shared/climb_crags.json:
  - Rain adds "drying hours owed": (dry_hours_base, for events of rain_min_in or more) + dry_hours_per_inch x
    inches, times the crag's seepage multiplier (HIGH = 2x MEDIUM). Owed hours carry over between storms.
  - Every dry hour pays some back: a small base, plus sun when it is on the face (by aspect), wind, and dry air
    (temperature minus dew point). Very humid hours count little; days with a high under cold_high_f count half.
  - Snow builds a snowpack (no drying while it snows); its melt (degree-hours above 32F) counts like rain.
  - Seep check (groundwater, separate from the face drying): rain + melt soak into a "seep index" that drains with
    a half-life. Over the crag's threshold = seeps running (dry chance capped at seep_cap); running seeps plus a
    hard freeze = ice (NO). Snow on the ground = NO.
  - A day's dry probability, judged at midday of the climbing window, = hours dried since the last real rain /
    (hours dried + hours still owed). Forecast rain in the climbing window = automatic NO.
"""
from __future__ import annotations

import hashlib
import json
import math
import sqlite3
import statistics
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

import climb_rock

PROJECT = Path(__file__).resolve().parent.parent
CRAGS_PATH = PROJECT / "shared" / "climb_crags.json"
REPORTS_PATH = PROJECT / "shared" / "climb_reports.json"
DB_PATH = Path.home() / "MarketData" / "options.db"  # read only, for the climb job's saved forecasts
CACHE = Path.home() / "MarketData" / "climb_cache"
TZ = ZoneInfo("America/New_York")
UA = "market-dashboard/1.0 (personal climbing-conditions page)"  # NWS asks for a User-Agent
HOURLY = ("precipitation,precipitation_probability,temperature_2m,relative_humidity_2m,dew_point_2m,"
          "wind_speed_10m,wind_gusts_10m,wind_direction_10m,cloud_cover,shortwave_radiation,direct_normal_irradiance,diffuse_radiation")
ENSEMBLES = ("gfs_seamless", "ecmwf_ifs025")  # American (31 versions) and European (51): each counts half
WET_IN = 0.005  # an hour with at least this much rain counts as wet (no drying)

_build_lock = threading.Lock()
_reports_lock = threading.Lock()


# ---------------------------------------------------------------- config and cache
def load_config() -> tuple[list[dict], dict]:
    cfg = json.loads(CRAGS_PATH.read_text())
    return cfg["crags"], {k: v["value"] for k, v in cfg["settings"].items()}


def _get(url: str, headers: dict | None = None, text: bool = False):
    last = None
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/geo+json, application/json",
                                                       **(headers or {})})
            with urllib.request.urlopen(req, timeout=40 if text else 20) as r:
                body = r.read()
                return body.decode() if text else json.loads(body)
        except Exception as e:  # noqa: BLE001  (network errors are reported per crag, never fatal)
            last = e
            time.sleep(1 + attempt)
    raise RuntimeError(f"{url.split('?')[0]}: {last}")


def _cached(key: str, minutes: float, fetch):
    """Reuse a reply younger than `minutes`; on a failed fetch fall back to any older copy (marked stale)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{key}.json"
    old = json.loads(path.read_text()) if path.exists() else None
    if old and time.time() - old["at"] < minutes * 60:
        return old["data"], old["at"], False
    try:
        data = fetch()
    except Exception:
        if old:
            return old["data"], old["at"], True
        raise
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"at": time.time(), "data": data}))
    tmp.replace(path)
    return data, time.time(), False


def open_meteo(crags: list[dict], minutes: float, S: dict):
    coords = f"{HOURLY}|{S['history_days']}|" + "|".join(f"{c['lat']:.4f},{c['lon']:.4f}" for c in crags)
    key = "openmeteo_" + hashlib.sha1(coords.encode()).hexdigest()[:12]  # new cache when the crag list changes
    q = urllib.parse.urlencode({
        "latitude": ",".join(str(c["lat"]) for c in crags), "longitude": ",".join(str(c["lon"]) for c in crags),
        "hourly": HOURLY, "daily": "precipitation_sum,precipitation_probability_max,temperature_2m_max,temperature_2m_min",
        "past_days": S["history_days"], "forecast_days": 8, "timezone": "America/New_York", "temperature_unit": "fahrenheit",
        "wind_speed_unit": "mph", "precipitation_unit": "inch"})
    data, at, stale = _cached(key, minutes, lambda: _get(f"https://api.open-meteo.com/v1/forecast?{q}"))
    return (data if isinstance(data, list) else [data]), at, stale


def _miles(a: float, b: float, c: float, d: float) -> float:
    r = math.pi / 180
    h = math.sin((c - a) * r / 2) ** 2 + math.cos(a * r) * math.cos(c * r) * math.sin((d - b) * r / 2) ** 2
    return 7918 * math.asin(math.sqrt(h))


def _points(crag: dict) -> dict:
    pt = f"{crag['lat']:.4f},{crag['lon']:.4f}"
    return _cached(f"nws_points_{crag['id']}_{pt}", 30 * 24 * 60, lambda: _get(f"https://api.weather.gov/points/{pt}"))[0]


def daily_gauges(crag: dict, S: dict, now: datetime) -> list[dict]:
    """Nearest daily rain gauges read in the morning: [{name, miles, days: {date: inches}}], nearest first.
    A reading dated D covers about 7 am on D-1 to 7 am on D. Missing and multi-day readings are dropped."""
    la, lo, m = crag["lat"], crag["lon"], S["gauge_miles"]
    dy, dx = m / 69, m / (69 * math.cos(math.radians(la)))
    params = {"bbox": f"{lo - dx:.4f},{la - dy:.4f},{lo + dx:.4f},{la + dy:.4f}", "meta": ["name", "ll"],
              "sdate": (now.date() - timedelta(days=S["history_days"])).isoformat(), "edate": now.date().isoformat(),
              "elems": [{"name": "pcpn", "add": "t"}]}
    url = "https://data.rcc-acis.org/MultiStnData?" + urllib.parse.urlencode({"params": json.dumps(params)})
    data, _, _ = _cached(f"gauges_{crag['id']}", S["cache_minutes"], lambda: {"sdate": params["sdate"], **_get(url)})
    d0, out = date.fromisoformat(data["sdate"]), []
    for s in data["data"]:
        dist, days = _miles(la, lo, s["meta"]["ll"][1], s["meta"]["ll"][0]), {}
        for k, cell in enumerate(s["data"]):
            v, hour = cell[0]
            if hour not in (5, 6, 7, 8, 9, 10):
                continue  # midnight readers (airports) cover a different 24 hours
            try:
                days[(d0 + timedelta(days=k)).isoformat()] = 0.0 if v == "T" else float(v)
            except ValueError:
                pass  # M missing, S / 12.3A several days lumped together
        if days and dist <= m:
            out.append({"name": s["meta"]["name"].title(), "miles": round(dist, 1), "days": days})
    return sorted(out, key=lambda g: g["miles"])


def airport_hours(crags: list[dict], S: dict, now: datetime) -> dict[str, tuple[list, dict, dict]]:
    """Per crag: its airports nearest first [(id, name, miles, elevation m)], {airport: {hour label: inches}}, and
    {airport: {hour label: (temp F, dew point F, wind knots, wind direction)}}, None where missing."""
    near: dict[str, list] = {}
    for c in crags:
        url = _points(c)["properties"]["observationStations"]
        st, _, _ = _cached(f"nws_stations_{c['id']}", 30 * 24 * 60, lambda: _get(url))
        rows = [(f["properties"]["stationIdentifier"].removeprefix("K"), f["properties"]["name"],
                 round(_miles(c["lat"], c["lon"], f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0]), 1),
                 (f["properties"].get("elevation") or {}).get("value"))
                for f in st["features"][:8]]
        near[c["id"]] = sorted([r for r in rows if r[2] <= S["airport_miles"]], key=lambda r: r[2])
    ids = sorted({r[0] for v in near.values() for r in v})
    a, b = now.date() - timedelta(days=S["history_days"] + 1), now.date() + timedelta(days=1)
    q = urllib.parse.urlencode([("station", i) for i in ids] + [
        ("data", "p01i"), ("data", "tmpf"), ("data", "dwpf"), ("data", "sknt"), ("data", "drct"), ("year1", a.year), ("month1", a.month), ("day1", a.day), ("year2", b.year), ("month2", b.month),
        ("day2", b.day), ("tz", "America/New_York"), ("format", "onlycomma"), ("latlon", "no"), ("missing", "M"),
        ("trace", "0.0001"), ("report_type", "3")])
    key = "airportwx_" + hashlib.sha1("|".join(ids).encode()).hexdigest()[:12]
    text, _, _ = _cached(key, S["cache_minutes"], lambda: _get(
        f"https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?{q}", text=True))
    hours: dict[str, dict] = {}
    wx: dict[str, dict] = {}
    for line in text.splitlines()[1:]:
        st, ts, v, *rest = line.split(",")
        t = datetime.strptime(ts, "%Y-%m-%d %H:%M")  # routine report near :53 = rain since the last one
        label = (t + timedelta(minutes=59)).replace(minute=0).strftime("%Y-%m-%dT%H:00")
        wx.setdefault(st, {})[label] = tuple(None if x == "M" else float(x) for x in rest)
        if v != "M":
            hours.setdefault(st, {})[label] = 0.0 if float(v) < 0.001 else float(v)
    return {c["id"]: (near[c["id"]], hours, wx) for c in crags}


def measured_rain(crag: dict, om: dict, S: dict, now: datetime, airports: tuple[list, dict, dict]) -> dict:
    """Replace past hours of om's precipitation with gauge readings, in place. Returns what was used."""
    hv = om["hourly"]
    times, model = hv["time"], [_n(x) for x in hv["precipitation"]]
    idx = {t: i for i, t in enumerate(times)}
    last = now.strftime("%Y-%m-%dT%H:00")
    past = [i for i, t in enumerate(times) if t <= last]
    near, reports = airports[:2]
    rain, src = list(model), ["forecast"] * len(times)
    for i in past:
        hit = next((reports[a[0]][times[i]] for a in near if times[i] in reports.get(a[0], {})), None)
        rain[i], src[i] = (model[i], "model") if hit is None else (hit, "airport")
    # The newest hour or two may not be reported yet: that's still forecast, not a hole in the record.
    for i in reversed(past):
        if src[i] != "model" or past[-1] - i >= 3:
            break
        src[i] = "forecast"

    gauges = daily_gauges(crag, S, now)
    used: dict[str, dict] = {}
    for d in sorted({d for g in gauges for d in g["days"]}):
        end = idx.get(f"{d}T07:00")
        if end is None or end < 23 or times[end] > last:
            continue
        reads = [(g, g["days"][d]) for g in gauges if d in g["days"]][:S["gauge_count"]]
        total, w = statistics.median(v for _, v in reads), range(end - 23, end + 1)
        shape = [rain[i] for i in w]
        if sum(shape) <= 0:
            shape = [model[i] for i in w]
        if sum(shape) <= 0:  # no timing anywhere: the last 6 hours before the reading
            shape = [0.0] * 18 + [1.0] * 6
        for i, x in zip(w, shape):
            rain[i], src[i] = total * x / sum(shape), "gauge"
        used[d] = {"in": round(total, 2), "low": min(v for _, v in reads), "high": max(v for _, v in reads), "n": len(reads)}
    hv["precipitation"], hv["rain_src"] = rain, src
    recent = sorted(used)[-8:]
    return {"days": [{"date": d, **used[d]} for d in recent],
            "nearest": [{"name": g["name"], "miles": g["miles"], "days": {d: g["days"].get(d) for d in recent}}
                        for g in gauges if any(d in g["days"] for d in recent)][:S["gauge_count"]],
            "airport": next(({"id": a[0], "name": a[1], "miles": a[2]} for a in near if reports.get(a[0])), None),
            "model_hours": src.count("model"), "past_hours": len(past)}


def ensembles(crags: list[dict], S: dict):
    """Every version of the American and European forecasts: ({model: [per-crag hourly]}, fetched at, problems)."""
    coords = hashlib.sha1("|".join(f"{c['lat']:.4f},{c['lon']:.4f}" for c in crags).encode()).hexdigest()[:12]
    out, ats, bad = {}, [], []
    for m in ENSEMBLES:
        q = urllib.parse.urlencode({
            "latitude": ",".join(str(c["lat"]) for c in crags), "longitude": ",".join(str(c["lon"]) for c in crags),
            "hourly": "precipitation,temperature_2m,dew_point_2m,wind_speed_10m,wind_direction_10m,cloud_cover,"
                      "shortwave_radiation,direct_normal_irradiance,diffuse_radiation",
            "models": m, "forecast_days": 8, "timezone": "America/New_York", "wind_speed_unit": "ms"})
        try:
            data, at, stale = _cached(f"ens_{m}_{coords}", S["cache_minutes"],
                                      lambda: _get(f"https://ensemble-api.open-meteo.com/v1/ensemble?{q}"))
            if time.time() - at > 24 * 3600:
                raise RuntimeError("last good copy is over a day old")
            out[m] = data if isinstance(data, list) else [data]
            ats.append(at)
            if stale:
                bad.append(f"{m}: using an older copy")
        except Exception as e:  # noqa: BLE001
            bad.append(f"{m}: {e}")
    return out, min(ats, default=None), bad


def rock_odds(crag: dict, i: int, om: dict, ens: dict, S: dict, now: datetime, airports: tuple, days: list[str] | None = None) -> dict:
    """Dry odds from the rock model (climb_rock.py) for crag number i. om's past rain is already the gauges'.
    Past temperature, dew point and wind come from the nearest airport at a similar height; sun is always modeled."""
    hv, times = om["hourly"], om["hourly"]["time"]
    last = now.strftime("%Y-%m-%dT%H:00")
    n_past = sum(t <= last for t in times)
    arr = lambda k, d=0.0: np.array([d if x is None else float(x) for x in hv[k]])  # noqa: E731
    past = {"rain": arr("precipitation") * 25.4, "t": (arr("temperature_2m", 40.0) - 32) / 1.8, "td": (arr("dew_point_2m", 30.0) - 32) / 1.8,
            "wind": arr("wind_speed_10m") / 2.237, "dir": arr("wind_direction_10m"), "dni": arr("direct_normal_irradiance"),
            "dhi": arr("diffuse_radiation"), "ghi": arr("shortwave_radiation"), "cloud": arr("cloud_cover") / 100}
    near, _, wx = airports
    ground = om.get("elevation") or 0
    port = next((a for a in near if wx.get(a[0]) and a[3] is not None and abs(a[3] - ground) <= S["airport_height_m"]), None)
    used = 0
    for j, t in enumerate(times[:n_past]):
        got = wx[port[0]].get(t) if port else None
        if not got or got[0] is None or got[1] is None or got[2] is None:
            continue
        used += 1
        past["t"][j], past["td"][j], past["wind"][j] = (got[0] - 32) / 1.8, (got[1] - 32) / 1.8, got[2] * 0.5144
        past["dir"][j] = np.nan if got[3] is None or got[2] == 0 else got[3]
    members = []
    names = {"rain": "precipitation", "t": "temperature_2m", "td": "dew_point_2m", "wind": "wind_speed_10m", "dir": "wind_direction_10m",
             "dni": "direct_normal_irradiance", "dhi": "diffuse_radiation", "ghi": "shortwave_radiation", "cloud": "cloud_cover"}
    for m, per_crag in ens.items():
        eh = per_crag[i]["hourly"]
        at = {t: k for k, t in enumerate(eh["time"])}
        pos = [at.get(t) for t in times]
        for tag in [k.removeprefix("precipitation") for k in eh if k.startswith("precipitation")]:
            one = {}
            for f, name in names.items():
                col, main = eh[name + tag], past[f]
                one[f] = np.array([main[j] if j < n_past or k is None or col[k] is None
                                   else col[k] / 100 if f == "cloud" else col[k] for j, k in enumerate(pos)], float)
            members.append((m, one))
    days = days or [(now.date() + timedelta(days=k)).isoformat() for k in range(7)]
    return {"days": climb_rock.run(crag, S, times, past, n_past, members, days), "versions": len(members),
            "airport": {"name": port[1], "miles": port[2]} if port else None, "measured_hours": used, "past_hours": n_past}


BLOCKERS = {"rain": "rain during climbing hours", "snow": "snow on the ground", "ice": "ice on the rock", "damp": "rock still damp",
            "seeps": "seeps running"}


def apply_odds(row: dict, odds: dict, S: dict) -> None:
    """Put the rock model's odds on score_crag's days (its own number stays as prob_old) and re-pick the best days."""
    for d in row["days"]:
        d["prob_old"], new = d["prob"], odds["days"].get(d["date"])
        if new is None:
            raise RuntimeError(f"no rock-model odds for {d['date']}")
        p, why = new["prob"], new["why"]
        risks = sorted(((v, k) for k, v in why.items() if v >= 0.05), reverse=True)
        d.update(prob=round(p, 2), why=why, water_mm=new["water_mm"], rock_f=new["rock_f"], seeps_share=new["seeps"])
        d["no"] = risks[0][1] if p < S["yellow_at"] and risks and risks[0][1] in ("rain", "snow", "ice") else None
        d["color"] = "green" if p >= S["green_at"] else "yellow" if p >= S["yellow_at"] else "red"
        d["rank"] = round(p - (0.1 if (d["gust_mph"] or 0) >= S["gust_penalty_mph"] else 0)
                          - (0.1 if d["high_f"] is not None and d["high_f"] < S["cold_rank_f"] else 0), 2)
        since = f"{d['hours_since_rain'] / 24:.1f} days after {d['last_rain_in']:.2f}″ of rain; " if (d["hours_since_rain"] or 0) > 0 else ""
        d["reason"] = since + ("risks: " + ", ".join(f"{BLOCKERS[k]} {v:.0%}" for v, k in risks[:3]) if risks else "no real risk in any forecast version")
    picks = sorted([d for d in row["days"] if not d["past"] and d["prob"] >= S["yellow_at"]], key=lambda d: (-d["rank"], d["date"]))
    row["best"], row["backup"] = (picks + [None, None])[:2]
    row["odds"] = {k: v for k, v in odds.items() if k != "days"}


def saved_odds(reports: list[dict]) -> None:
    """Add to each field report what both models said that morning: the last odds saved before 9 am (None if none)."""
    try:
        db = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=10)
        try:
            for r in reports:
                r["odds"] = None
                hit = db.execute("SELECT prob, prob_old FROM climb_odds WHERE crag_id=? AND date=? AND issued_at < ? "
                                 "ORDER BY issued_at DESC LIMIT 1", (r["crag"], r["date"], r["date"] + "T09:00")).fetchone()
                if hit:
                    r["odds"] = {"new": hit[0], "old": hit[1]}
        finally:
            db.close()
    except sqlite3.OperationalError:
        pass  # the job hasn't saved any yet


RAIN_MODELS = {"american": "gfs_seamless", "european": "ecmwf_ifs025"}


def rain_by_day(crags: list[dict], om: list[dict], S: dict, now: datetime) -> dict[str, dict]:
    """Per crag, calendar-day rain: past 7 days + today so far (gauges next to what each model said a few hours
    ahead), and the next 7 days (rest of today first) from each model. Display only: the dryness model uses the
    gauges and the main forecast. Past model hours come from the `climb` job's saved forecasts; hours from before
    it started (2026-12-15) or that it missed come from Open-Meteo's record, which joins the first hours of each run."""
    coords = "|".join(f"{c['lat']:.4f},{c['lon']:.4f}" for c in crags)
    key = "rainmodels_" + hashlib.sha1(coords.encode()).hexdigest()[:12]
    q = urllib.parse.urlencode({
        "latitude": ",".join(str(c["lat"]) for c in crags), "longitude": ",".join(str(c["lon"]) for c in crags),
        "hourly": "precipitation", "models": ",".join(RAIN_MODELS.values()), "past_days": 8, "forecast_days": 8,
        "timezone": "America/New_York", "precipitation_unit": "inch"})
    data, _, _ = _cached(key, S["cache_minutes"], lambda: _get(f"https://api.open-meteo.com/v1/forecast?{q}"))
    data = data if isinstance(data, list) else [data]
    saved: dict[tuple, float] = {}
    since = (now - timedelta(days=9)).strftime("%Y-%m-%dT%H:00")
    try:
        db = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=10)
        try:
            for c, m, t, v in db.execute("SELECT crag_id, model, valid_hour, rain_in FROM climb_rain_forecast "
                                         "WHERE valid_hour >= ? ORDER BY issued_at", (since,)):
                saved[c, m, t] = v  # later runs overwrite: the latest forecast made before the hour
        finally:
            db.close()
    except sqlite3.OperationalError:
        pass  # the job hasn't run yet
    def day_of(t: str) -> str:  # hour labels mark the hour's end
        return (datetime.fromisoformat(t) - timedelta(hours=1)).date().isoformat()
    today, out = now.date(), {}
    past_days = [(today - timedelta(days=n)).isoformat() for n in range(7, -1, -1)]
    next_days = [(today + timedelta(days=n)).isoformat() for n in range(7)]
    for c, o, d in zip(crags, om, data):
        hv = o["hourly"]
        src = dict(zip(hv["time"], hv.get("rain_src", [])))
        past = {x: {"date": x, "gauge": 0.0, **{m: None for m in RAIN_MODELS}} for x in past_days}
        nxt = {x: {"date": x, **{m: None for m in RAIN_MODELS}} for x in next_days}
        for t, v in zip(hv["time"], hv["precipitation"]):
            if src.get(t) != "forecast" and day_of(t) in past:
                past[day_of(t)]["gauge"] += _n(v)
        n_saved = n_past = 0
        for m, mid in RAIN_MODELS.items():
            for t, v in zip(d["hourly"]["time"], d["hourly"][f"precipitation_{mid}"]):
                is_past = src.get(t) != "forecast"
                if is_past and (c["id"], m, t) in saved:
                    v, n_saved = saved[c["id"], m, t], n_saved + 1
                box = (past if is_past else nxt).get(day_of(t))
                if box is None or v is None:
                    continue
                n_past += is_past
                box[m] = (box[m] or 0.0) + v
        rnd = lambda b: {k: round(v, 2) if isinstance(v, float) else v for k, v in b.items()}  # noqa: E731
        out[c["id"]] = {"past": [rnd(b) for b in past.values()], "next": [rnd(b) for b in nxt.values()],
                        "saved_hours": n_saved, "model_hours": n_past}
    return out


def nws(crag: dict, minutes: float) -> dict:
    out: dict = {"forecast": [], "alerts": [], "error": None}
    pt = f"{crag['lat']:.4f},{crag['lon']:.4f}"
    try:
        points = _points(crag)
        fc_url = points["properties"]["forecast"]
        out["office"] = points["properties"].get("cwa")
        fc, at, stale = _cached(f"nws_fc_{crag['id']}", minutes, lambda: _get(fc_url))
        out["forecast"] = [{"name": p["name"], "short": p["shortForecast"], "detail": p["detailedForecast"],
                            "temp": p.get("temperature"), "wind": p.get("windSpeed"),
                            "pop": (p.get("probabilityOfPrecipitation") or {}).get("value")}
                           for p in fc["properties"]["periods"][:6]]
        out["fetched_at"], out["stale"] = at, stale
    except Exception as e:  # noqa: BLE001
        out["error"] = f"NWS forecast: {e}"
    try:
        al, _, _ = _cached(f"nws_alerts_{crag['id']}", minutes, lambda: _get(f"https://api.weather.gov/alerts/active?point={pt}"))
        out["alerts"] = [{"event": f["properties"]["event"], "headline": f["properties"].get("headline"),
                          "severity": f["properties"].get("severity"), "ends": f["properties"].get("ends") or f["properties"].get("expires")}
                         for f in al.get("features", [])]
    except Exception as e:  # noqa: BLE001
        out["error"] = (out["error"] + "; " if out["error"] else "") + f"NWS alerts: {e}"
    return out


# ---------------------------------------------------------------- dryness model
def _n(x, default=0.0):
    return default if x is None else x


def drying_hour(h: dict, crag: dict, S: dict, day_high: float | None) -> tuple[float, float]:
    """(drying earned this hour, sun share on the face). 1.0 = one good-drying hour."""
    hr = int(h["time"][11:13])  # Open-Meteo hour labels cover the hour that ENDS at the label
    start = (hr - 1) % 24
    share = min(_n(h["shortwave_radiation"]) / 600.0, 1.0)
    win = S["sun_hours_by_aspect"].get(crag.get("aspect", "UNKNOWN"))
    if win is None:  # unknown aspect: all daylight, at a reduced weight
        sun = share * S["unknown_aspect_sun"]
    else:
        sun = share if win and win[0] <= start < win[1] else 0.0
    d = S["base_drying"] + S["sun_weight"] * sun
    d += S["wind_weight"] * min(_n(h["wind_speed_10m"]) / S["wind_full_mph"], 1.0)
    spread = _n(h["temperature_2m"]) - _n(h["dew_point_2m"])
    d += S["spread_weight"] * min(max(spread, 0.0) / S["spread_full_f"], 1.0)
    if _n(h["relative_humidity_2m"]) >= S["humid_rh"]:
        d *= S["humid_factor"]
    if day_high is not None and day_high < S["cold_high_f"]:
        d *= S["cold_factor"]
    return d, sun


def score_crag(crag: dict, om: dict, S: dict, now: datetime) -> dict:
    hv = om["hourly"]
    hours = [{k: hv[k][i] for k in hv} for i in range(len(hv["time"]))]
    dv = om["daily"]
    highs = dict(zip(dv["time"], dv["temperature_2m_max"]))
    seep = S["seepage_multiplier"].get(crag.get("seepage", "MEDIUM"), 1.0)
    # Precipitation at or below rain_snow_f falls as snow: it builds a snowpack instead of wetting the rock now.
    for h in hours:
        p = _n(h["precipitation"])
        h["liquid"] = p if _n(h["temperature_2m"]) > S["rain_snow_f"] else 0.0
        h["snow"] = p - h["liquid"]

    # Rain events: wet hours, allowing dry gaps of up to 3 h inside one event.
    events, cur = [], None
    for i, h in enumerate(hours):
        if h["liquid"] >= WET_IN:
            if cur and i - cur["end"] <= 4:
                cur["end"], cur["total"] = i, cur["total"] + h["liquid"]
            else:
                cur = {"start": i, "end": i, "total": h["liquid"]}
                events.append(cur)
    for e in events:
        e["big"] = e["total"] >= S["rain_min_in"]
    ev_at = {e["start"]: e for e in events}

    # Running tally, hour by hour: owed (drying hours still needed), earned since the last big event, sun on face.
    # Also: the snowpack (inches of water in it), melt by degree-hours, and the seep index (rain + melt soaking
    # into the hillside, draining away with a half-life of seep_half_life_days).
    owed, earned, sun_h, last_big = 0.0, 0.0, 0.0, None
    swe, seep_idx, melt_24 = 0.0, 0.0, []
    drain = 0.5 ** (1 / (S["seep_half_life_days"] * 24))
    state = []
    for i, h in enumerate(hours):
        p, t = h["liquid"], _n(h["temperature_2m"])
        swe += h["snow"]
        melt = min(swe, S["melt_in_per_f_day"] * (t - 32) / 24) if t > 32 and swe > 0 else 0.0
        swe -= melt
        seep_idx = seep_idx * drain + p + melt
        melt_24 = (melt_24 + [melt])[-24:]
        owed += S["dry_hours_per_inch"] * melt * seep  # melt water runs down the face like rain
        if i in ev_at and ev_at[i]["big"]:
            owed += S["dry_hours_base"] * seep
        if p >= WET_IN:
            owed += S["dry_hours_per_inch"] * p * seep
            ev = next(e for e in events if e["start"] <= i <= e["end"])
            if ev["big"]:
                earned, sun_h, last_big = 0.0, 0.0, ev
        elif h["snow"] >= WET_IN:
            pass  # snowing: no drying this hour
        else:
            d, sun = drying_hour(h, crag, S, highs.get(h["time"][:10]))
            pay = min(d, owed)
            owed -= pay
            if last_big is not None:
                earned += d
                sun_h += sun
        state.append((owed, earned, sun_h, last_big, seep_idx, swe, sum(melt_24)))

    idx = {h["time"]: i for i, h in enumerate(hours)}
    c0, c1 = S["climb_hours"]
    today = now.date()
    days = []
    for k in range(7):
        d = today + timedelta(days=k)
        ds = d.isoformat()
        mid = f"{ds}T{(c0 + c1) // 2:02d}:00"
        if mid not in idx:
            continue
        i_mid = idx[mid]
        owed_m, earned_m, sun_m, ev, seep_m, swe_m, melt_m = state[i_mid]
        window = [hours[idx[f"{ds}T{hr:02d}:00"]] for hr in range(c0 + 1, c1 + 1) if f"{ds}T{hr:02d}:00" in idx]
        win_rain = sum(_n(h["precipitation"]) for h in window)
        win_pop = max((_n(h["precipitation_probability"]) for h in window), default=0)
        wet_hour = max((_n(h["precipitation"]) for h in window), default=0)
        before = lambda n: round(sum(_n(hours[j]["precipitation"]) for j in range(max(0, i_mid - n + 1), i_mid + 1)), 2)  # noqa: E731
        no = None
        if wet_hour >= S["rain_no_in"] or win_pop >= S["rain_no_chance"]:
            no = f"rain forecast {c0 % 12 or 12}am–{c1 % 12 or 12}pm ({win_rain:.2f}″, up to {win_pop:.0f}% chance)"
        if owed_m <= 1e-9:
            prob = 1.0
        else:
            prob = earned_m / (earned_m + owed_m)
        # Seep check: seeps running when the hillside has soaked up more than the crag's threshold;
        # frozen into ice when they run and it has been well below freezing with a cold climbing window.
        running = seep_m >= S["seep_running_in"].get(crag.get("seepage", "MEDIUM"), 2.0)
        low_24 = min(_n(hours[j]["temperature_2m"]) for j in range(max(0, i_mid - 23), i_mid + 1))
        win_high = max((_n(h["temperature_2m"]) for h in window), default=None)
        frozen = running and low_24 <= S["ice_low_f"] and win_high is not None and win_high <= S["ice_high_f"]
        snowy = swe_m >= S["snow_on_ground_in"]
        seep_status = "frozen" if frozen else "running" if running else "quiet"
        if no:
            prob = 0.0
        elif snowy:
            prob, no = 0.0, f"snow on the ground (about {swe_m:.2f}″ of water in it, modeled)"
        elif frozen:
            prob, no = 0.0, f"seeps likely frozen into ice (low {low_24:.0f}°F, climbing-hours high {win_high:.0f}°F)"
        elif running:
            prob = min(prob, S["seep_cap"])
        since_h = (i_mid - ev["end"]) if ev else None
        winds = [_n(h["wind_speed_10m"]) for h in hours[(ev["end"] + 1 if ev else max(0, i_mid - 72)):i_mid + 1]] or [0]
        avg_wind = sum(winds) / len(winds)
        gust = max((_n(h["wind_gusts_10m"]) for h in window), default=None)
        high = highs.get(ds)
        rank = prob - (0.1 if gust is not None and gust >= S["gust_penalty_mph"] else 0) \
                    - (0.1 if high is not None and high < S["cold_rank_f"] else 0)
        if no:
            reason = no
        else:
            windword = "light wind" if avg_wind < 6 else "moderate wind" if avg_wind < 12 else "breezy"
            if ev:
                reason = (f"{since_h / 24:.1f} days since {ev['total']:.2f}″ rain, {sun_m:.0f} h of sun on the face, {windword}")
            else:
                reason = f"no rain ≥{S['rain_min_in']}″ in the data ({S['history_days']} days back), {windword}"
            if owed_m > 0.5:
                reason += f"; still ~{owed_m:.0f} drying h short"
            if high is not None and high < S["cold_high_f"]:
                reason += f"; cold (high {high:.0f}°F) slows drying"
            if running:
                reason += f"; seeps likely running ({seep_m:.2f}″ soaked into the hillside)"
        past = d == today and now.hour >= c1
        days.append({
            "date": ds, "high_f": high, "low_f": dict(zip(dv["time"], dv["temperature_2m_min"])).get(ds),
            "wind_mph": max((_n(h["wind_speed_10m"]) for h in window), default=None), "gust_mph": gust,
            "rain_chance": win_pop, "rain_window_in": round(win_rain, 2),
            "rain_24h": before(24), "rain_48h": before(48), "rain_72h": before(72),
            "last_rain_in": round(ev["total"], 2) if ev else None, "last_rain_end": hours[ev["end"]]["time"] if ev else None,
            "hours_since_rain": since_h, "drying_earned_h": round(earned_m, 1), "drying_owed_h": round(owed_m, 1),
            "sun_hours": round(sun_m, 1), "seep_index_in": round(seep_m, 2), "seep": seep_status,
            "snowpack_in": round(swe_m, 2), "melt_24h_in": round(melt_m, 2), "prob": round(prob, 2), "no": no, "rank": round(rank, 2), "reason": reason,
            "color": "green" if prob >= S["green_at"] else "yellow" if prob >= S["yellow_at"] else "red",
            "past": past})

    picks = sorted([d for d in days if not d["past"] and not d["no"] and d["prob"] >= S["yellow_at"]],
                   key=lambda d: (-d["rank"], d["date"]))
    # Calendar days (an hour labelled 00:00 belongs to the day before). Today = measured so far, no forecast.
    by_day: dict[str, float] = {}
    for h in hours:
        if h.get("rain_src") != "forecast":
            dd = (datetime.fromisoformat(h["time"]) - timedelta(hours=1)).date().isoformat()
            by_day[dd] = by_day.get(dd, 0.0) + _n(h["precipitation"])
    past_rain = [{"date": x, "in": round(by_day.get(x, 0.0), 2)}
                 for x in ((today - timedelta(days=n)).isoformat() for n in range(7, -1, -1))]
    return {"days": days, "best": picks[0] if picks else None, "backup": picks[1] if len(picks) > 1 else None,
            "past_rain": past_rain, "seep_mult": seep}


# ---------------------------------------------------------------- field reports
def load_reports() -> list[dict]:
    return json.loads(REPORTS_PATH.read_text())["reports"] if REPORTS_PATH.exists() else []


def add_report(body: dict) -> dict:
    crags, _ = load_config()
    ids = {c["id"]: c for c in crags}
    crag = str(body.get("crag") or "")
    if crag not in ids:
        raise ValueError("pick a crag")
    status = str(body.get("status") or "").lower()
    if status not in ("wet", "dry", "partly"):
        raise ValueError("status must be wet, dry or partly")
    try:
        d = date.fromisoformat(str(body.get("date")))
    except ValueError:
        raise ValueError("date must be YYYY-MM-DD") from None
    if d > datetime.now(TZ).date():
        raise ValueError("a field report can't be in the future")
    note = str(body.get("note") or "").strip()[:200]
    with _reports_lock:
        reports = load_reports()
        reports.append({"date": d.isoformat(), "crag": crag, "status": status, "note": note,
                        "logged_at": datetime.now(TZ).isoformat(timespec="seconds")})
        tmp = REPORTS_PATH.with_suffix(".json.tmp")
        tmp.write_text(json.dumps({"reports": reports}, indent=2) + "\n")
        tmp.replace(REPORTS_PATH)
    return {"reports": reports}


# ---------------------------------------------------------------- the page's data
def build() -> dict:
    with _build_lock:
        crags, S = load_config()
        now = datetime.now(TZ)
        om, om_at, om_stale = open_meteo(crags, S["cache_minutes"], S)
        with ThreadPoolExecutor(max_workers=6) as pool:
            nws_all = list(pool.map(lambda c: nws(c, S["cache_minutes"]), crags))
        airports, air_err = {}, None
        try:
            airports = airport_hours(crags, S, now)
        except Exception as e:  # noqa: BLE001
            air_err = f"airport gauges: {e}"
        gauges = {}
        for c, o in zip(crags, om):
            try:
                gauges[c["id"]] = {**measured_rain(c, o, S, now, airports.get(c["id"], ([], {}, {}))), "error": air_err}
            except Exception as e:  # noqa: BLE001
                gauges[c["id"]] = {"error": f"rain gauges: {e}", "days": [], "nearest": [], "airport": None}
        try:
            rain, rain_err = rain_by_day(crags, om, S, now), None
        except Exception as e:  # noqa: BLE001
            rain, rain_err = {}, f"model rain comparison: {e}"
        ens, ens_at, ens_bad = ensembles(crags, S)
    reports = sorted(load_reports(), key=lambda r: (r["date"], r["logged_at"]), reverse=True)
    saved_odds(reports)
    out = []
    for i, (c, o, n) in enumerate(zip(crags, om, nws_all)):
        row = {k: c.get(k) for k in ("id", "name", "where", "lat", "lon", "aspect", "seepage", "verified", "suggested", "mp", "note")}
        try:
            row.update(score_crag(c, o, S, now))
            apply_odds(row, rock_odds(c, i, o, ens, S, now, airports.get(c["id"], ([], {}, {}))), S)
        except Exception as e:  # noqa: BLE001
            row["error"] = f"model: {e}"
        row["nws"] = n
        row["gauges"] = gauges[c["id"]]
        row["rain"] = rain.get(c["id"]) or {"error": rain_err}
        row["reports"] = [r for r in reports if r["crag"] == c["id"]][:5]
        out.append(row)
    cands = [(c, c["best"]) for c in out if c.get("best")]
    top = max(cands, key=lambda cb: (cb[1]["rank"], -date.fromisoformat(cb[1]["date"]).toordinal()), default=None)
    return {"crags": out, "best_bet": {"crag": top[0]["name"], "crag_id": top[0]["id"], **top[1]} if top else None,
            "reports": reports[:50], "settings": S, "open_meteo_at": datetime.fromtimestamp(om_at, TZ).isoformat(timespec="seconds"),
            "open_meteo_stale": om_stale, "ensemble_at": ens_at and datetime.fromtimestamp(ens_at, TZ).isoformat(timespec="seconds"),
            "ensemble_problems": ens_bad, "now": now.isoformat(timespec="seconds")}


if __name__ == "__main__":  # quick test: python dashboard/climb.py
    import sys
    sys.path.insert(0, str(Path.home() / "MarketData" / "app"))
    import options_collector  # noqa: F401  (loads truststore so python.org Python trusts the sites)
    r = build()
    print("Best bet:", r["best_bet"] and f"{r['best_bet']['crag']} on {r['best_bet']['date']} ({r['best_bet']['prob']:.0%}) - {r['best_bet']['reason']}")
    for c in r["crags"]:
        if c.get("error"):
            print(f"{c['name']:<18} ERROR {c['error']}")
            continue
        row = " ".join(f"{d['date'][5:]}:{d['prob']:.0%}{'!' if d['no'] else ''}" for d in c["days"])
        b = c["best"]
        print(f"{c['name']:<18} {row} | best {b['date'] if b else '-'} | alerts {len(c['nws']['alerts'])} | nws_err {c['nws']['error']}")
