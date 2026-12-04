"""Snow tab collector: forecasts, measured snow, resort reports and temperatures for each ski spot.

Spots are listed in shared/snow_spots.json (read in place; the Snow tab's + button adds to it). For each
spot this job keeps:

  Forecasts      Open-Meteo, at the resort's mid-mountain elevation. Live runs are stored every ~6 hours
                 (models best_match and ecmwf_ifs025, 16 days ahead) and never overwritten, so the history of
                 what was forecast for any day is kept. The first run for a spot backfills the season from
                 Open-Meteo's archive of past forecasts (best_match only, 0-7 days ahead).
  Measured       The nearest suitable station of each kind, chosen automatically (overrides in the JSON):
                   snotel    US West and Alaska (NRCS): hourly snow depth, water content, temperature
                   bcasws    British Columbia snow stations (BC River Forecast Centre): hourly, same three
                   cocorahs  US volunteer observers: measured new snow and depth each morning (usually in a
                             town, below the mountain)
                   eccc      Environment Canada climate stations: daily high/low, snow on ground, snowfall
  Resort report  OnTheSnow's copy of the resort's own report: new snow per day, base/mid/summit depth.
  snow-forecast  snow-forecast.com's 6-day forecast at the top, middle and bottom of each resort (their own
                 model), read about every 6 hours and stored only when they issue a new one (models
                 snowforecast_top / _mid / _bot, stamped with their issue time). Their pages give snow, rain and
                 temperatures for three periods a day (AM, PM, night); a ski day D is the three periods of D-1.
                 Page names are in snow_spots.json ("sf"); for a resort added from the tab, the job matches
                 the name from their site map. Their terms allow downloading for personal reference.

Every value is filed under a "ski day" D: the snow is what fell in the 24 hours up to 7 am on D (what you ski
that morning, like a resort report), the day high is 9 am-4 pm on D, the night low is 4 pm the day before to
9 am on D. Stored in metric (cm, mm, deg C); the page converts.

Stations with hourly snow depth (snotel, bcasws) don't measure new snow: it's estimated as the rise in depth
between 7 am readings, counted only if depth rose at least MIN_RISE_CM and (where measured) the water content
rose too, so sensor noise doesn't add up over a season. Settling makes this run low in big storms. Stations with
water content but no depth sensor use the rise in water content instead (1 mm of water ~ 1 cm of snow).

Usage: python snow_collector.py            the job (every 3 hours; forecasts and resort reports when due)
       python snow_collector.py resolve    re-pick stations and elevations for every spot
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import math
import os
import re
import sys
import time
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from options_collector import ET, PROJECT_DIR, connect, finish_run, http_get, start_run

SPOTS_PATH = Path(os.environ.get("SNOW_SPOTS", PROJECT_DIR / "shared" / "snow_spots.json"))
OTS = "https://www.onthesnow.com"
UA = {"User-Agent": "market-dashboard/1.0 (personal research; low volume)"}
LIVE_MODELS = ["best_match", "ecmwf_ifs025"]
ARCHIVE_LEADS = range(0, 8)  # Open-Meteo keeps what each run said 1-7 days before (lead 0 = same day)
FORECAST_EVERY_H = 5.5       # store a live forecast when the last one is older than this
REPORT_EVERY_H = 4.5         # read resort reports when the last read is older than this
SF = "https://www.snow-forecast.com"
SF_LEVELS = ("top", "mid", "bot")
SF_EVERY_H = 5.5             # read snow-forecast.com when the last read is older than this
MIN_RISE_CM = 2.0            # smallest depth rise counted as new snow at depth-only stations
MAX_KM = {"snotel": 40, "bcasws": 45, "cocorahs": 20, "eccc": 40}
SKI_DAY_HOUR = 7             # snow day ends at 7 am local
DAY_HOURS = (9, 16)          # day high: 9 am to 4 pm
NIGHT_FROM = 16              # night low: 4 pm the day before to 9 am

US_STATES = {"alabama": "AL", "alaska": "AK", "arizona": "AZ", "california": "CA", "colorado": "CO",
             "connecticut": "CT", "idaho": "ID", "maine": "ME", "maryland": "MD", "massachusetts": "MA",
             "michigan": "MI", "minnesota": "MN", "montana": "MT", "nevada": "NV", "new-hampshire": "NH",
             "new-jersey": "NJ", "new-mexico": "NM", "new-york": "NY", "north-carolina": "NC", "ohio": "OH",
             "oregon": "OR", "pennsylvania": "PA", "south-dakota": "SD", "tennessee": "TN", "utah": "UT",
             "vermont": "VT", "virginia": "VA", "washington": "WA", "west-virginia": "WV", "wisconsin": "WI",
             "wyoming": "WY", "iowa": "IA", "illinois": "IL", "indiana": "IN", "missouri": "MO"}
CA_PROVINCES = {"british-columbia": "BC", "alberta": "AB", "quebec": "QC", "ontario": "ON",
                "new-brunswick": "NB", "nova-scotia": "NS", "newfoundland-and-labrador": "NL", "yukon": "YT"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS snow_spot_info (
    spot_id TEXT PRIMARY KEY, name TEXT, ots TEXT, region TEXT, state TEXT, country TEXT,
    lat REAL, lon REAL, tz TEXT, base_m REAL, summit_m REAL, mid_m REAL,
    stations TEXT,            -- JSON list: {network, id, name, lat, lon, elev_m, km}
    resolved_at TEXT, note TEXT,
    sf TEXT, sf_elev TEXT     -- snow-forecast.com page name and its {top, mid, bot} heights in metres
);
CREATE TABLE IF NOT EXISTS snow_forecast (
    spot_id TEXT, model TEXT, issued_at TEXT, issued_date TEXT, lead_days INTEGER, date TEXT,
    snow_cm REAL, rain_mm REAL, precip_mm REAL, day_high_c REAL, night_low_c REAL, tmax_c REAL, tmin_c REAL,
    source TEXT,              -- live (stored as issued) or archive (Open-Meteo's record of past runs)
    PRIMARY KEY (spot_id, model, issued_at, date)
);
CREATE INDEX IF NOT EXISTS snow_forecast_day ON snow_forecast (spot_id, date);
CREATE TABLE IF NOT EXISTS snow_station_daily (
    network TEXT, station_id TEXT, date TEXT,
    new_snow_cm REAL, measured INTEGER,   -- 1 = measured new snow, 0 = estimated from depth
    depth_cm REAL, swe_mm REAL, day_high_c REAL, night_low_c REAL, tmax_c REAL, tmin_c REAL, fetched_at TEXT,
    PRIMARY KEY (network, station_id, date)
);
CREATE TABLE IF NOT EXISTS snow_resort_daily (
    spot_id TEXT, date TEXT, new_snow_cm REAL, fetched_at TEXT, PRIMARY KEY (spot_id, date)
);
CREATE TABLE IF NOT EXISTS snow_resort_report (
    spot_id TEXT, fetched_at TEXT, report_updated TEXT, base_cm REAL, mid_cm REAL, summit_cm REAL,
    last24_cm REAL, last48_cm REAL, last72_cm REAL, open_flag INTEGER, opening_date TEXT, closing_date TEXT,
    lifts_open INTEGER, lifts_total INTEGER, runs_open INTEGER, runs_total INTEGER,
    PRIMARY KEY (spot_id, fetched_at)
);
"""


def season_start(d: date) -> date:
    return date(d.year if d.month >= 10 else d.year - 1, 10, 1)


def get_json(url: str):
    return json.loads(http_get(url, UA))


def get_text(url: str) -> str:
    return http_get(url, UA).decode("utf-8", "replace")


def km(lat1, lon1, lat2, lon2) -> float:
    p = math.pi / 180
    a = (math.sin((lat2 - lat1) * p / 2) ** 2
         + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(a))


def f2c(x):
    return None if x is None else (x - 32) * 5 / 9


def inch2cm(x):
    return None if x is None else x * 2.54


# ---------- ski-day aggregation from hourly series

def ski_days(hours: list[tuple[datetime, dict]], first: date, last: date) -> dict[date, dict]:
    """hours: (local naive datetime, values). Returns per ski day: sums over the snow window, day high,
    night low, and the value of 'depth'/'swe' near 7 am (median of 6-8 am)."""
    by_hour = {t: v for t, v in hours}
    out = {}
    d = first
    while d <= last:
        end = datetime(d.year, d.month, d.day, SKI_DAY_HOUR)
        win = [by_hour.get(end - timedelta(hours=h)) for h in range(24)]  # hours ending 8 am the day before .. 7 am
        day = [by_hour.get(datetime(d.year, d.month, d.day, h)) for h in range(DAY_HOURS[0], DAY_HOURS[1] + 1)]
        night_start = datetime(d.year, d.month, d.day, DAY_HOURS[0]) - timedelta(hours=24 - NIGHT_FROM + DAY_HOURS[0])
        night = [by_hour.get(night_start + timedelta(hours=h)) for h in range(0, 24 - NIGHT_FROM + DAY_HOURS[0] + 1)]
        morning = [by_hour.get(end + timedelta(hours=h)) for h in (-1, 0, 1)]

        def total(key, rows, need=20):
            vals = [r[key] for r in rows if r and r.get(key) is not None]
            return round(sum(vals), 2) if len(vals) >= need else None

        def ext(key, rows, fn, need):
            vals = [r[key] for r in rows if r and r.get(key) is not None]
            return round(fn(vals), 2) if len(vals) >= need else None

        def med(key):
            vals = sorted(r[key] for r in morning if r and r.get(key) is not None)
            return vals[len(vals) // 2] if vals else None

        all_t = [r["temp"] for r in win if r and r.get("temp") is not None]
        out[d] = {"snow": total("snow", win), "rain": total("rain", win), "precip": total("precip", win),
                  "day_high": ext("temp", day, max, 5), "night_low": ext("temp", night, min, 10),
                  "tmax": round(max(all_t), 2) if len(all_t) >= 20 else None,
                  "tmin": round(min(all_t), 2) if len(all_t) >= 20 else None,
                  "depth": med("depth"), "swe": med("swe")}
        d += timedelta(days=1)
    return out


def depth_rise(days: dict[date, dict]) -> dict[date, float | None]:
    """New snow estimated from the rise in 7 am depth (see module doc)."""
    out = {}
    for d, v in days.items():
        prev = days.get(d - timedelta(days=1))
        if prev and (v["depth"] is None or prev["depth"] is None) and v["swe"] is not None and prev["swe"] is not None:
            # Water content only (some BC stations): 1 mm of water ~ 1 cm of snow (the usual 10:1 rule).
            rise = v["swe"] - prev["swe"]
            out[d] = round(rise, 1) if rise >= 2 else 0.0
            continue
        if not prev or v["depth"] is None or prev["depth"] is None:
            out[d] = None
            continue
        rise = v["depth"] - prev["depth"]
        swe_ok = v["swe"] is None or prev["swe"] is None or v["swe"] - prev["swe"] >= 1
        out[d] = round(rise, 1) if rise >= MIN_RISE_CM and swe_ok else 0.0
    return out


# ---------- spots: resolve location, elevation, time zone, stations

def ots_flight(path: str) -> str:
    """OnTheSnow pages carry their data in Next.js flight chunks; join them into one string."""
    html = get_text(f"{OTS}/{path}")
    return "".join(json.loads('"' + c + '"') for c in re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', html, re.S))


def ots_objects(flight: str) -> dict[str, object]:
    objs = {}
    for line in flight.split("\n"):
        m = re.match(r"^([0-9a-f]+):(\{.*\}|\[.*\])$", line)
        if m:
            try:
                objs[m.group(1)] = json.loads(m.group(2))
            except ValueError:
                pass
    return objs


def ots_resort(path: str) -> tuple[dict, dict, str]:
    """(resort object, all objects, flight text) for an OnTheSnow resort path like 'utah/alta-ski-area'."""
    flight = ots_flight(f"{path}/skireport")
    objs = ots_objects(flight)
    slug = path.split("/")[-1]
    for v in objs.values():
        if isinstance(v, dict) and v.get("slug") == slug and "latitude" in v and "recent" in v:
            return v, objs, flight
    raise RuntimeError(f"OnTheSnow page for {path} has no report data (layout changed?)")


def deref(objs, x):
    return objs.get(x[1:]) if isinstance(x, str) and x.startswith("$") else x


def snotel_stations() -> list[dict]:
    rows = get_json("https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/stations?networkCodes=SNTL&activeOnly=true"
                    "&returnForecastPointMetadata=false&returnReservoirMetadata=false&returnStationElements=false")
    return [{"network": "snotel", "id": r["stationTriplet"], "name": r["name"], "lat": r["latitude"],
             "lon": r["longitude"], "elev_m": round(r["elevation"] * 0.3048)} for r in rows]


def bcasws_stations() -> list[dict]:
    d = get_json("https://openmaps.gov.bc.ca/geo/pub/wfs?service=WFS&version=2.0.0&request=GetFeature"
                 "&typeName=WHSE_WATER_MANAGEMENT.SSL_SNOW_ASWS_STNS_SP&outputFormat=json&srsName=EPSG:4326")
    return [{"network": "bcasws", "id": p["LOCATION_ID"], "name": p["LOCATION_NAME"], "lat": p["LATITUDE"],
             "lon": p["LONGITUDE"], "elev_m": p["ELEVATION"]}
            for p in (f["properties"] for f in d["features"]) if p.get("STATUS") == "Active"]


def cocorahs_rows(state: str, start: date, end: date) -> list[dict]:
    q = {"ReportType": "Daily", "dtf": "1", "Format": "CSV", "State": state, "ReportDateType": "reportdate",
         "StartDate": f"{start:%m/%d/%Y}", "EndDate": f"{end:%m/%d/%Y}", "TimesInGMT": "False"}
    text = get_text("https://data.cocorahs.org/export/exportreports.aspx?" + urllib.parse.urlencode(q))
    rows = list(csv.DictReader(io.StringIO(text), skipinitialspace=True))
    if rows and "StationNumber" not in rows[0]:
        raise RuntimeError(f"CoCoRaHS export for {state} came back in an unexpected format")
    return [r for r in rows if r.get("StationNumber", "").startswith(f"{state}-")]


def cocorahs_stations(state: str) -> list[dict]:
    """Stations that reported snow depth or new snow in the last 30 days (snow observers, not rain-only)."""
    today = date.today()
    seen = {}
    for r in cocorahs_rows(state, today - timedelta(days=30), today):
        if r.get("NewSnowDepth", "NA") == "NA" and r.get("TotalSnowDepth", "NA") == "NA":
            continue
        seen[r["StationNumber"]] = {"network": "cocorahs", "id": r["StationNumber"], "name": r["StationName"],
                                    "lat": float(r["Latitude"]), "lon": float(r["Longitude"]), "elev_m": None}
    return list(seen.values())


def eccc_stations(lat: float, lon: float) -> list[dict]:
    bbox = f"{lon - 0.6},{lat - 0.4},{lon + 0.6},{lat + 0.4}"
    d = get_json(f"https://api.weather.gc.ca/collections/climate-stations/items?f=json&limit=200&bbox={bbox}")
    cutoff = (date.today() - timedelta(days=30)).isoformat()
    out = []
    for f in d["features"]:
        p = f["properties"]
        if (p.get("DLY_LAST_DATE") or "") < cutoff:
            continue
        x, y = f["geometry"]["coordinates"][:2]
        out.append({"network": "eccc", "id": p["CLIMATE_IDENTIFIER"], "name": p["STATION_NAME"].title(),
                    "lat": y, "lon": x, "elev_m": float(p["ELEVATION"]) if p.get("ELEVATION") else None})
    return out


def snotel_live(triplet: str) -> bool:
    """True if the station reported hourly snow depth in the last 3 days (snow courses and some
    cooperator sites in the station list are read by hand once a month)."""
    end = date.today()
    q = (f"https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data?stationTriplets={triplet}&elements=SNWD"
         f"&duration=HOURLY&beginDate={end - timedelta(days=3)}%2000:00&endDate={end}%2023:00")
    try:
        d = get_json(q)
    except RuntimeError:
        return False
    return any(v.get("value") is not None for st in d for el in st.get("data", []) for v in el.get("values", []))


def pick(cands: list[dict], lat: float, lon: float, mid_m: float, network: str, ok=None) -> dict | None:
    """Nearest station, with every 100 m of elevation difference counting like 1 km of distance.
    ok(station) can reject a candidate (no live data); the next best is tried, up to ten."""
    ranked = []
    for c in cands:
        dk = km(lat, lon, c["lat"], c["lon"])
        if dk > MAX_KM[network]:
            continue
        score = dk + (abs(c["elev_m"] - mid_m) / 100 if c.get("elev_m") is not None else 5)
        ranked.append((score, {**c, "km": round(dk, 1)}))
    for _, c in sorted(ranked, key=lambda x: x[0])[:10]:
        if ok is None or ok(c):
            return c
    return None


def resolve(db, spots: list[dict], force: bool = False) -> list[str]:
    """Fill snow_spot_info for spots that are new (or all, with force). Returns notes."""
    have = {r[0]: r[1] for r in db.execute("SELECT spot_id, ots FROM snow_spot_info")}
    todo = [s for s in spots if force or have.get(s["id"]) != s["ots"]]
    if not todo:
        return []
    notes, cache = [], {}
    for s in todo:
        try:
            resort, _, flight = ots_resort(s["ots"])
            lat, lon = float(resort["latitude"]), float(resort["longitude"])
            m = re.search(r'"elevation":\{"summit":([\d.]+),"verticalDrop":[\d.]+,"base":([\d.]+)\}', flight)
            meta = get_json(f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
                            "&daily=temperature_2m_max&forecast_days=1&timezone=auto")
            if m:
                summit, base = float(m.group(1)), float(m.group(2))
            else:  # no elevation on the page: ground height at the resort's address, plus a guess for the top
                base = float(meta["elevation"])
                summit = base + 600
                notes.append(f"{s['id']}: no elevation on OnTheSnow, summit guessed")
            mid = (base + summit) / 2
            region = s["ots"].split("/")[0]
            state = US_STATES.get(region) or CA_PROVINCES.get(region)
            country = "CA" if region in CA_PROVINCES else "US"
            over = s.get("stations") or {}
            chosen = []
            networks = ["snotel", "cocorahs"] if country == "US" else (["bcasws", "eccc"] if state == "BC" else ["eccc"])
            for net in networks:
                if over.get(net) == "none":
                    continue
                key = (net, state if net == "cocorahs" else None)
                if net == "eccc":
                    cands = eccc_stations(lat, lon)
                elif key not in cache:
                    cache[key] = {"snotel": snotel_stations, "bcasws": bcasws_stations}.get(net, lambda: cocorahs_stations(state))()
                    cands = cache[key]
                else:
                    cands = cache[key]
                if over.get(net):
                    hit = next((c for c in cands if c["id"] == over[net]), None)
                    if hit:
                        hit = {**hit, "km": round(km(lat, lon, hit["lat"], hit["lon"]), 1)}
                else:
                    hit = pick(cands, lat, lon, mid, net, ok=(lambda c: snotel_live(c["id"])) if net == "snotel" else None)
                if hit and hit.get("elev_m") is None:
                    hit["elev_m"] = get_json(f"https://api.open-meteo.com/v1/elevation?latitude={hit['lat']}&longitude={hit['lon']}")["elevation"][0]
                if hit:
                    chosen.append(hit)
            db.execute("INSERT OR REPLACE INTO snow_spot_info VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (s["id"], s["name"], s["ots"], s.get("region"), state, country, lat, lon, meta["timezone"],
                        base, summit, mid, json.dumps(chosen), datetime.now(ET).isoformat(timespec="seconds"), None))
            db.commit()
            notes.append(f"{s['id']}: " + (", ".join(f"{c['network']} {c['name']} {c['km']} km" for c in chosen) or "no station nearby"))
        except Exception as ex:
            notes.append(f"{s['id']}: resolve failed: {ex}")
    return notes


# ---------- forecasts

HOURLY = ["snowfall", "rain", "precipitation", "temperature_2m"]
KEYS = {"snowfall": "snow", "rain": "rain", "precipitation": "precip", "temperature_2m": "temp"}


def hourly_rows(h: dict, suffix: str) -> list[tuple[datetime, dict]]:
    out = []
    for i, t in enumerate(h["time"]):
        vals = {}
        for var in HOURLY:
            a = h.get(f"{var}{suffix}")
            if a is not None:
                vals[KEYS[var]] = a[i]
        out.append((datetime.fromisoformat(t), vals))
    return out


def store_forecast(db, spot_id, model, issued_at, issued_date: date, days: dict, source: str) -> int:
    n = 0
    for d, v in days.items():
        if v["snow"] is None and v["day_high"] is None:
            continue
        db.execute("INSERT OR REPLACE INTO snow_forecast VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (spot_id, model, issued_at, issued_date.isoformat(), (d - issued_date).days, d.isoformat(),
                    v["snow"], v["rain"], v["precip"], v["day_high"], v["night_low"], v["tmax"], v["tmin"], source))
        n += 1
    return n


def live_forecasts(db, infos: list[dict]) -> int:
    lats = ",".join(str(i["lat"]) for i in infos)
    lons = ",".join(str(i["lon"]) for i in infos)
    elevs = ",".join(str(round(i["mid_m"])) for i in infos)
    tzs = ",".join(i["tz"] for i in infos)
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={lats}&longitude={lons}&elevation={elevs}"
           f"&hourly={','.join(HOURLY)}&models={','.join(LIVE_MODELS)}&timezone={urllib.parse.quote(tzs)}"
           "&past_days=2&forecast_days=16")
    res = get_json(url)
    res = res if isinstance(res, list) else [res]
    issued_at = datetime.now(timezone.utc).isoformat(timespec="minutes")
    n = 0
    for info, r in zip(infos, res):
        today = datetime.now(ZoneInfo(info["tz"])).date()
        for model in LIVE_MODELS:
            days = ski_days(hourly_rows(r["hourly"], f"_{model}"), today, today + timedelta(days=15))
            n += store_forecast(db, info["spot_id"], model, issued_at, today, days, "live")
    db.commit()
    return n


def archive_forecasts(db, info: dict, start: date, end: date) -> int:
    """What best_match forecast for each day of [start, end], 0-7 days ahead (Open-Meteo's record of past runs).
    Run once per spot, through today (so today has its night-before forecast)."""
    vars_ = []
    for lead in ARCHIVE_LEADS:
        sfx = "" if lead == 0 else f"_previous_day{lead}"
        vars_ += [f"{v}{sfx}" for v in HOURLY]
    url = (f"https://previous-runs-api.open-meteo.com/v1/forecast?latitude={info['lat']}&longitude={info['lon']}"
           f"&elevation={round(info['mid_m'])}&hourly={','.join(vars_)}&timezone={urllib.parse.quote(info['tz'])}"
           f"&start_date={start - timedelta(days=1)}&end_date={end}")
    h = get_json(url)["hourly"]
    n = 0
    for lead in ARCHIVE_LEADS:
        sfx = "" if lead == 0 else f"_previous_day{lead}"
        days = ski_days(hourly_rows(h, sfx), start, end)
        for d, v in days.items():
            if lead == 0 and d >= date.today():
                continue  # today's same-day forecast comes from the live runs
            issued = d - timedelta(days=lead)
            n += store_forecast(db, info["spot_id"], "best_match", f"{issued}~archive", issued, {d: v}, "archive")
    db.commit()
    return n


# ---------- snow-forecast.com

_sf_names: list[str] = []


def sf_names() -> list[str]:
    """Every resort page name on snow-forecast.com (from its site map), for resorts added from the tab."""
    if not _sf_names:
        def fetch(u):
            b = http_get(u, UA)
            return (gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b).decode()
        idx = fetch(f"{SF}/sitemap.gz")
        names = set(re.findall(r"/resorts/([^/<]+)/6day/mid", idx))
        for loc in re.findall(r"<loc>(.*?)</loc>", idx):
            if "sitemap" in loc:
                names |= set(re.findall(r"/resorts/([^/<]+)/6day/mid", fetch(loc)))
        _sf_names.extend(sorted(names))
    return _sf_names


def sf_match(spot: dict) -> str | None:
    """Best snow-forecast page for a resort added from the tab: most shared words with its name and
    OnTheSnow slug, checked against the state or province on the page (two "Baker" resorts exist)."""
    generic = {"resort", "mountain", "ski", "area", "the", "at", "inc", "mt", "mount"}
    words = lambda x: {w for w in re.split(r"[^a-z0-9]+", x.lower()) if w and w not in generic}
    want = words(spot["name"]) | words(spot["ots"].split("/")[1])
    region = spot["ots"].split("/")[0].replace("-", " ")
    ranked = []
    for n in sf_names():
        have = words(n)
        if have:
            score = len(want & have) / len(want | have)
            if score >= 0.5:
                ranked.append((score, n))
    for _, n in sorted(ranked, reverse=True)[:5]:
        html = get_text(f"{SF}/resorts/{n}/6day/mid")
        m = re.search(r'name="description" content="([^"]*)"', html)
        if m and region in m.group(1).lower():
            return n
        time.sleep(1)
    return None


def sf_page(name: str, level: str) -> dict:
    """One snow-forecast.com 6-day page: issue time, height and per-period rows."""
    from bs4 import BeautifulSoup
    html = get_text(f"{SF}/resorts/{name}/6day/{level}")
    soup = BeautifulSoup(html, "lxml")
    issued = soup.select_one(".location-subheader-issued__issued .location-subheader-issued__value b")
    table = soup.select_one("table.forecast-table__table--content")
    if not issued or not table:
        raise RuntimeError(f"snow-forecast page {name}/{level} has no forecast table (layout changed?)")
    height = soup.select_one(f'a[data-forecast-elevation="{level}"] .height')
    rows = {tr["data-row"]: tr.find_all("td") for tr in table.select("tr[data-row]")}
    dates = []
    for td in rows["days"]:
        dates += [td["data-date"]] * int(td.get("colspan", 1))
    hours = [int(td.get("data-hour", 0)) for td in rows["time"]]

    def num(td):
        t = td.get_text(" ", strip=True).replace("—", "").replace("−", "-")
        try:
            return float(t)
        except ValueError:
            return 0.0 if t == "" else None
    periods = []
    for i, (d, h) in enumerate(zip(dates, hours)):
        get = lambda key: num(rows[key][i]) if key in rows and i < len(rows[key]) else None
        periods.append({"date": d, "hour": h, "snow": get("snow"), "rain": get("rain"),
                        "tmax": get("temperature-max"), "tmin": get("temperature-min")})
    return {"issued": issued.get_text(" ", strip=True).replace(" ", " "),
            "height": float(height.get_text(strip=True)) if height else None, "periods": periods}


def sf_ski_days(periods: list[dict]) -> dict[date, dict]:
    """Periods -> ski days. Snow and rain for day D are the three periods of D-1 (AM, PM, night: 7 am D-1
    to 7 am D). Day high = warmest of D's AM and PM; night low = coldest of D-1's night period."""
    by_day: dict[str, list] = {}
    for p in periods:
        by_day.setdefault(p["date"], []).append(p)
    out = {}
    for d in sorted(by_day):
        day = date.fromisoformat(d)
        prev = by_day.get((day - timedelta(days=1)).isoformat(), [])
        full = len(prev) == 3 and all(p["snow"] is not None for p in prev)
        daytime = [p for p in by_day[d] if p["hour"] < 20 and p["tmax"] is not None]
        night = [p for p in prev if p["hour"] >= 20 and p["tmin"] is not None]
        out[day] = {"snow": round(sum(p["snow"] for p in prev), 1) if full else None,
                    "rain": round(sum(p["rain"] or 0 for p in prev), 1) if full else None,
                    "precip": None,
                    "day_high": max(p["tmax"] for p in daytime) if len(daytime) == 2 else None,
                    "night_low": min(p["tmin"] for p in night) if night else None,
                    "tmax": None, "tmin": None}
    # the day after the last column: its snow is the last day's three periods
    if by_day:
        last = date.fromisoformat(max(by_day))
        lp = by_day[last.isoformat()]
        if len(lp) == 3 and all(p["snow"] is not None for p in lp):
            out[last + timedelta(days=1)] = {"snow": round(sum(p["snow"] for p in lp), 1),
                                             "rain": round(sum(p["rain"] or 0 for p in lp), 1), "precip": None,
                                             "day_high": None,
                                             "night_low": min((p["tmin"] for p in lp if p["hour"] >= 20 and p["tmin"] is not None), default=None),
                                             "tmax": None, "tmin": None}
    return out


def sf_issued(text: str, tz: str) -> datetime:
    """'12 pm 26 Nov 2026' in the resort's local time -> aware datetime."""
    t = datetime.strptime(re.sub(r"\s+", " ", text).strip(), "%I %p %d %b %Y")
    return t.replace(tzinfo=ZoneInfo(tz))


def snowforecast(db, info: dict) -> tuple[int, dict]:
    """Read the three levels for one resort; store each only if it's a new issue. Returns (rows, heights)."""
    n, heights = 0, {}
    for level in SF_LEVELS:
        page = sf_page(info["sf"], level)
        time.sleep(1)  # be polite: a few pages a minute
        heights[level] = page["height"]
        issued = sf_issued(page["issued"], info["tz"])
        issued_at = issued.astimezone(timezone.utc).isoformat(timespec="minutes")
        model = f"snowforecast_{level}"
        if db.execute("SELECT 1 FROM snow_forecast WHERE spot_id=? AND model=? AND issued_at=? LIMIT 1",
                      (info["spot_id"], model, issued_at)).fetchone():
            continue  # same issue as last time
        n += store_forecast(db, info["spot_id"], model, issued_at, issued.date(), sf_ski_days(page["periods"]), "live")
    return n, heights


# ---------- measured

def store_station(db, network, sid, days: dict, new: dict, measured: int, now: str) -> int:
    n = 0
    for d, v in days.items():
        if all(v.get(k) is None for k in ("depth", "day_high", "night_low", "tmax")) and new.get(d) is None:
            continue
        db.execute("INSERT OR REPLACE INTO snow_station_daily VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                   (network, sid, d.isoformat(), new.get(d), measured, v.get("depth"), v.get("swe"),
                    v.get("day_high"), v.get("night_low"), v.get("tmax"), v.get("tmin"), now))
        n += 1
    return n


def snotel(db, ids: list[str], start: date, end: date, now: str) -> int:
    n = 0
    for sid in ids:  # one station per request: a season of hourly data for many at once times out
        q = (f"https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data?stationTriplets={sid}"
             f"&elements=SNWD,WTEQ,TOBS&duration=HOURLY&beginDate={start - timedelta(days=2)}%2000:00&endDate={end + timedelta(days=1)}%2023:00")
        got = get_json(q)
        if not got:
            continue
        st = got[0]
        hours: dict[datetime, dict] = {}
        for el in st.get("data", []):
            code = el["stationElement"]["elementCode"]
            for v in el.get("values", []):
                x = v.get("value")
                if x is None:
                    continue
                t = datetime.strptime(v["date"], "%Y-%m-%d %H:%M")
                row = hours.setdefault(t, {})
                if code == "SNWD" and 0 <= x < 1000:
                    row["depth"] = inch2cm(x)
                elif code == "WTEQ" and 0 <= x < 400:
                    row["swe"] = x * 25.4
                elif code == "TOBS" and -60 < x < 110:
                    row["temp"] = f2c(x)
        days = ski_days(sorted(hours.items()), start - timedelta(days=1), end)
        new = depth_rise(days)
        days.pop(start - timedelta(days=1), None)
        n += store_station(db, "snotel", st["stationTriplet"], days, new, 0, now)
    return n


def bcasws(db, ids: list[str], tzs: dict[str, str], start: date, end: date, now: str) -> int:
    """BC posts one CSV per element with every station as a column (hourly, UTC, last ~2 months)."""
    if not ids:
        return 0
    cols: dict[str, dict] = {}
    for el, key in (("SD", "depth"), ("SW", "swe"), ("TA", "temp")):
        text = get_text(f"https://www.env.gov.bc.ca/wsd/data_searches/snow/asws/data/{el}.csv")
        rdr = csv.reader(io.StringIO(text))
        head = next(rdr)
        idx = {sid: i for i, h in enumerate(head) for sid in ids if h.split(" ")[0] == sid}
        for row in rdr:
            if not row or not row[0]:
                continue
            t = datetime.strptime(row[0], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
            for sid, i in idx.items():
                if i < len(row) and row[i] not in ("", None):
                    try:
                        x = float(row[i])
                    except ValueError:
                        continue
                    cols.setdefault(sid, {}).setdefault(t, {})[key] = x
    n = 0
    for sid in ids:
        tz = ZoneInfo(tzs[sid])
        hours = sorted((t.astimezone(tz).replace(tzinfo=None), v) for t, v in cols.get(sid, {}).items()
                       if not (v.get("depth") is not None and not 0 <= v["depth"] < 1000))
        days = ski_days(hours, start - timedelta(days=1), end)
        new = depth_rise(days)
        days.pop(start - timedelta(days=1), None)
        n += store_station(db, "bcasws", sid, days, new, 0, now)
    return n


def cocorahs(db, by_state: dict[str, list[str]], start: date, end: date, now: str) -> int:
    def val(x):
        if x in (None, "", "NA"):
            return None
        if x.strip().upper() == "T":  # trace
            return 0.0
        try:
            return inch2cm(float(x))
        except ValueError:
            return None
    n = 0
    for state, ids in by_state.items():
        want = set(ids)
        for r in cocorahs_rows(state, start, end):
            if r["StationNumber"] not in want:
                continue
            d = date.fromisoformat(r["ObservationDate"].strip())
            new, depth = val(r.get("NewSnowDepth")), val(r.get("TotalSnowDepth"))
            n += store_station(db, "cocorahs", r["StationNumber"], {d: {"depth": depth}}, {d: new}, 1, now)
    return n


def eccc(db, ids: list[str], start: date, end: date, now: str) -> int:
    """Daily climate data. Snowfall is per calendar day, so day D's snow is filed under ski day D+1."""
    n = 0
    for sid in ids:
        url = (f"https://api.weather.gc.ca/collections/climate-daily/items?f=json&limit=500&CLIMATE_IDENTIFIER={sid}"
               f"&datetime={start - timedelta(days=1)}/{end}")
        feats = get_json(url)["features"]
        days, new = {}, {}
        for f in feats:
            p = f["properties"]
            d = date.fromisoformat(p["LOCAL_DATE"][:10])
            days.setdefault(d, {})
            days[d].update(tmax=p.get("MAX_TEMPERATURE"), tmin=p.get("MIN_TEMPERATURE"), depth=p.get("SNOW_ON_GROUND"))
            if p.get("TOTAL_SNOW") is not None:
                new[d + timedelta(days=1)] = p["TOTAL_SNOW"]
                days.setdefault(d + timedelta(days=1), {})
        days = {d: v for d, v in days.items() if start <= d <= end}
        n += store_station(db, "eccc", sid, days, new, 1, now)
    return n


# ---------- resort reports

def resort_report(db, spot_id: str, path: str, now: str) -> int:
    r, objs, _ = ots_resort(path)
    snow = deref(objs, r.get("snow")) or {}
    status = deref(objs, r.get("status")) or {}
    recent = [deref(objs, x) for x in (deref(objs, r.get("recent")) or [])]
    lifts = deref(objs, r.get("lifts")) or {}
    runs = deref(objs, r.get("runs")) or {}
    db.execute("""INSERT OR REPLACE INTO snow_resort_report (spot_id, fetched_at, report_updated, base_cm, mid_cm, summit_cm,
                  last24_cm, last48_cm, last72_cm, open_flag, opening_date, closing_date,
                  lifts_open, lifts_total, runs_open, runs_total) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
               (spot_id, now, r.get("updatedAt"), snow.get("base"), snow.get("middle"), snow.get("summit"),
                snow.get("last24"), snow.get("last48"), snow.get("last72"), status.get("openFlag"),
                status.get("openingDate"), status.get("closingDate"),
                lifts.get("open"), lifts.get("total"), runs.get("open"), runs.get("total")))
    n = 1
    for x in recent:
        if isinstance(x, dict) and x.get("date") and x.get("snow") is not None:
            db.execute("INSERT OR REPLACE INTO snow_resort_daily VALUES (?,?,?,?)", (spot_id, x["date"], x["snow"], now))
            n += 1
    return n


# ---------- the job

def hours_since(db, sql: str, *args) -> float:
    last = db.execute(sql, args).fetchone()[0]
    if not last:
        return 1e9
    t = datetime.fromisoformat(last.split("~")[0])
    t = t if t.tzinfo else t.replace(tzinfo=ET)
    return (datetime.now(timezone.utc) - t).total_seconds() / 3600


def main() -> int:
    db = connect()
    db.executescript(SCHEMA)
    have_cols = {r[1] for r in db.execute("PRAGMA table_info(snow_spot_info)")}
    for col in ("sf", "sf_elev"):  # added 2026-11-26, after the table was first made
        if col not in have_cols:
            db.execute(f"ALTER TABLE snow_spot_info ADD COLUMN {col} TEXT")
    have_cols = {r[1] for r in db.execute("PRAGMA table_info(snow_resort_report)")}
    for col in ("lifts_open", "lifts_total", "runs_open", "runs_total"):  # added 2026-12-04 (resort's own counts)
        if col not in have_cols:
            db.execute(f"ALTER TABLE snow_resort_report ADD COLUMN {col} INTEGER")
    run_id = start_run(db, "snow")
    now = datetime.now(ET).isoformat(timespec="seconds")
    notes, problems, total = [], [], 0
    try:
        spots = json.loads(SPOTS_PATH.read_text())["spots"]
        notes += resolve(db, spots, force=len(sys.argv) > 1 and sys.argv[1] == "resolve")
        problems += [x for x in notes if "failed" in x]
        ids = {s["id"] for s in spots}
        infos = [dict(zip([c[0] for c in db.execute("SELECT * FROM snow_spot_info").description], row))
                 for row in db.execute("SELECT * FROM snow_spot_info")]
        infos = [i for i in infos if i["spot_id"] in ids]
        today = datetime.now(ET).date()
        start = season_start(today)

        # Forecasts: live every ~6 hours; the season's archive once per spot.
        if hours_since(db, "SELECT max(issued_at) FROM snow_forecast WHERE source='live'") >= FORECAST_EVERY_H:
            try:
                k = live_forecasts(db, infos)
                total += k
                notes.append(f"forecast rows {k}")
            except Exception as ex:
                problems.append(f"live forecast: {ex}")
        for i in infos:
            if db.execute("SELECT 1 FROM snow_forecast WHERE spot_id=? AND source='archive' LIMIT 1", (i["spot_id"],)).fetchone():
                continue
            try:
                k = archive_forecasts(db, i, start, today)
                total += k
                notes.append(f"{i['spot_id']}: archive {k}")
            except Exception as ex:
                problems.append(f"{i['spot_id']} archive: {ex}")

        # snow-forecast.com: about every 6 hours, each resort's page name from the JSON or matched once.
        last_try = db.execute("SELECT max(started_at) FROM runs WHERE job='snow' AND detail LIKE '%snow-forecast %'").fetchone()[0]
        if not last_try or hours_since(db, "SELECT ?", last_try) >= SF_EVERY_H:
            by_id = {s["id"]: s for s in spots}
            got, rows_sf = 0, 0
            for i in infos:
                name = by_id[i["spot_id"]].get("sf") or i.get("sf")
                try:
                    if not name:
                        name = sf_match(by_id[i["spot_id"]])
                        if not name:
                            notes.append(f"{i['spot_id']}: no snow-forecast page found")
                            continue
                    i["sf"] = name
                    k, heights = snowforecast(db, i)
                    db.execute("UPDATE snow_spot_info SET sf=?, sf_elev=? WHERE spot_id=?", (name, json.dumps(heights), i["spot_id"]))
                    db.commit()
                    rows_sf += k
                    got += 1
                except Exception as ex:
                    db.rollback()
                    problems.append(f"{i['spot_id']} snow-forecast: {ex}")
            total += rows_sf
            notes.append(f"snow-forecast {got}/{len(infos)} resorts, {rows_sf} rows")

        # Stations: the last 10 days every run; the whole season for stations seen for the first time.
        stations = {}
        for i in infos:
            for st in json.loads(i["stations"] or "[]"):
                stations.setdefault((st["network"], st["id"]), (st, i))
        fresh = {k for k in stations if not db.execute(
            "SELECT 1 FROM snow_station_daily WHERE network=? AND station_id=? LIMIT 1", k).fetchone()}
        for label, sel in (("new", fresh), ("recent", set(stations) - fresh)):
            if not sel:
                continue
            frm = start if label == "new" else today - timedelta(days=10)
            by_net: dict[str, list] = {}
            for k in sel:
                by_net.setdefault(k[0], []).append(k)
            for net, keys in by_net.items():
                try:
                    if net == "snotel":
                        k = snotel(db, [x[1] for x in keys], frm, today, now)
                    elif net == "bcasws":
                        k = bcasws(db, [x[1] for x in keys], {x[1]: stations[x][1]["tz"] for x in keys}, frm, today, now)
                    elif net == "cocorahs":
                        by_state: dict[str, list] = {}
                        for x in keys:
                            by_state.setdefault(x[1].split("-")[0], []).append(x[1])
                        k = cocorahs(db, by_state, frm, today, now)
                    else:
                        k = eccc(db, [x[1] for x in keys], frm, today, now)
                    db.commit()
                    total += k
                    notes.append(f"{net} {label} {k}")
                except Exception as ex:
                    db.rollback()
                    problems.append(f"{net}: {ex}")

        # Resort reports, a few times a day.
        if hours_since(db, "SELECT max(fetched_at) FROM snow_resort_report") >= REPORT_EVERY_H:
            got = 0
            for i in infos:
                try:
                    total += resort_report(db, i["spot_id"], i["ots"], now)
                    got += 1
                except Exception as ex:
                    problems.append(f"{i['spot_id']} report: {ex}")
            db.commit()
            notes.append(f"resort reports {got}/{len(infos)}")
        status = "ok" if not problems else "partial"
    except Exception as ex:
        db.rollback()
        status = "failed"
        problems.append(str(ex))
    detail = "; ".join(problems + notes)
    finish_run(db, run_id, status, total, detail)
    print(f"[{datetime.now(ET):%Y-%m-%d %H:%M:%S}] snow run {run_id}: {status} rows={total} {detail[:2000]}")
    return 0 if status == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
