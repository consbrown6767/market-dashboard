"""SEC EDGAR access: company facts (XBRL) for a few companies, cached to disk.

The SEC asks every automated client to name a contact in its User-Agent. That contact is read from
the environment variable SEC_USER_AGENT or from ~/.config/market-dashboard/sec.env (a line
SEC_USER_AGENT="Name email"). It is never stored in this repository.

    python -m src.edgar fetch            # download (or refresh) every company in COMPANIES
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import requests

try:  # python.org Python on this Mac has no certificate store; use the system's
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

RAW = Path.home() / "MarketData" / "nvda_forecast" / "raw" / "edgar"
ENV = Path.home() / ".config" / "market-dashboard" / "sec.env"
TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
PAUSE = 0.25  # seconds between requests: about 4 a second, under the SEC's limit of 10

# Buyers whose capex is pulled, plus NVIDIA itself. Nebius files as a foreign issuer and may not
# have quarterly XBRL; that's checked, not assumed.
COMPANIES = ["MSFT", "GOOGL", "AMZN", "META", "ORCL", "CRWV", "NBIS", "NVDA"]


def user_agent() -> str:
    ua = os.environ.get("SEC_USER_AGENT", "").strip()
    if not ua and ENV.exists():
        for line in ENV.read_text().splitlines():
            if line.strip().startswith("SEC_USER_AGENT="):
                ua = line.split("=", 1)[1].strip().strip('"').strip("'")
    if not ua or "@" not in ua:
        raise SystemExit(f"No SEC contact set. Put SEC_USER_AGENT=\"Name email\" in {ENV} (see PLAN.md).")
    return ua


def _get(url: str) -> dict:
    r = requests.get(url, headers={"User-Agent": user_agent(), "Accept-Encoding": "gzip, deflate"}, timeout=60)
    r.raise_for_status()
    time.sleep(PAUSE)
    return r.json()


def ciks() -> dict[str, int]:
    path = RAW / "company_tickers.json"
    if not path.exists():
        RAW.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(_get(TICKERS_URL)))
    return {v["ticker"]: int(v["cik_str"]) for v in json.loads(path.read_text()).values()}


def fetch(tickers: list[str] = COMPANIES) -> dict[str, str]:
    """Download company facts for each ticker. Returns {ticker: status}."""
    RAW.mkdir(parents=True, exist_ok=True)
    known, out = ciks(), {}
    for t in tickers:
        if t not in known:
            out[t] = "not in SEC ticker list"
            continue
        try:
            facts = _get(FACTS_URL.format(cik=known[t]))
        except requests.HTTPError as e:
            out[t] = f"failed: {e}"
            continue
        (RAW / f"{t}.json").write_text(json.dumps(facts))
        taxonomies = ", ".join(f"{k} {len(v)}" for k, v in facts.get("facts", {}).items())
        out[t] = f"ok (CIK {known[t]}; concepts: {taxonomies})"
    return out


def load(ticker: str) -> dict:
    path = RAW / f"{ticker}.json"
    if not path.exists():
        raise FileNotFoundError(f"{path} missing: run `python -m src.edgar fetch`")
    return json.loads(path.read_text())


if __name__ == "__main__":
    if sys.argv[1:] != ["fetch"]:
        raise SystemExit(__doc__)
    for k, v in fetch().items():
        print(f"{k:6s} {v}")
