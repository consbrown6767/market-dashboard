# NVIDIA data center demand forecast: PLAN

*Draft 2026-11-17. Approved by the owner the same day, with the decisions in §10. Lives inside the market
dashboard repo (`nvda_forecast/`) at the owner's request.*

## 1. What it produces

A quarterly forecast of demand for NVIDIA data center products for the next 8–12 quarters (calendar
2026 Q4 to 2029 Q3 at most), in dollars and, where possible, in GPU-equivalent units. It's shown
under bull, base and bear scenarios plus a "capex digestion" case, with a sensitivity chart showing
which assumptions move it most.

The forecast is of **demand**. A supply ceiling (CoWoS packaging and HBM memory) caps what can be
shipped. Demand above the cap is reported as **backlog**, and only shipped demand counts as revenue.

## 2. The model, step by step

All quarters are **calendar quarters**. Each company's fiscal quarters are mapped onto them (see §5).

```
Buyer capex (per buyer, per quarter)                        [sourced history; forecast = guidance or assumption]
  × AI share of capex (servers/accelerators, not buildings) [assumed range, with citations]
  × accelerator share of AI spend (vs CPUs, memory, storage, networking not bought from NVIDIA)   [assumed]
  × NVIDIA share of accelerators (vs AMD, TPU, Trainium, MTIA)                                    [scenario input]
  shifted by a capex-to-revenue lag of L quarters                                                 [assumed, 0–2]
= NVIDIA data center demand, $
  + NVIDIA networking attach (as a share of compute)                                              [sourced ratio history]
  capped by supply (CoWoS wafers × GPUs per wafer × ASP; HBM as a second cap)                     [assumed, with citations]
= shipped revenue (forecast) and backlog (demand above the cap)
÷ ASP by product generation (Hopper, Blackwell, Rubin)                                            [assumed]
= GPU-equivalent units
```

### Buyers

| Bucket | How it's measured |
|---|---|
| Microsoft, Alphabet, Amazon, Meta, Oracle | Reported quarterly capex from SEC filings [sourced]. Forward capex from their latest public guidance [sourced, with date and link] where given, else an assumed growth range [assumed] |
| Neoclouds (CoreWeave, Nebius and others) | CoreWeave and Nebius file with the SEC, so their capex is [sourced] where available. The rest of the bucket is [assumed] |
| Sovereign AI | [assumed] range, anchored to announced programmes with citations |
| Enterprise and other clouds | [assumed]: the residual between NVIDIA's reported Data Center revenue and the buckets above, measured in the past, then carried forward as a range |
| China | [assumed], with export-control scenarios (see §7) |

**Why a residual bucket:** the five hyperscalers alone don't explain all of NVIDIA's revenue. Rather
than invent a number for "everyone else", the history is measured as the gap. Its forecast is then a
stated assumption.

## 3. Data sources

| Data | Source | Label |
|---|---|---|
| Quarterly capex, five hyperscalers plus CoreWeave and Nebius | SEC EDGAR XBRL "company facts" API (free, no key). Each value carries its **filing date**, which is what makes a no-look-ahead backtest possible | [sourced] |
| NVIDIA Data Center revenue, plus its compute vs networking split | NVIDIA 10-Q/10-K via the same XBRL API where tagged. Otherwise the quarterly press release (8-K, exhibit 99.1), entered by hand with the link | [sourced] |
| NVIDIA's own guidance, and the biggest-customer concentration | NVIDIA 10-K/10-Q and press releases | [sourced] |
| Hyperscaler capex guidance | Earnings releases and call remarks, entered by hand into `data/manual/guidance.csv` with date, quote and link. Guidance is not in XBRL | [sourced] |
| AI share of capex, accelerator share, NVIDIA share, ASPs | Public statements, company disclosures and reputable press. Each row in `data/manual/assumptions.csv` gets a low, base and high value plus its citation | [assumed] |
| CoWoS capacity, HBM supply, GPUs per wafer | TSMC, SK hynix and Micron statements, plus reputable press reporting of analyst estimates. Most precise figures sit behind paywalls (TrendForce and others), so these are ranges | [assumed] |

**SEC access rule:** the SEC requires automated requests to send a User-Agent naming a contact,
including an email address. **I need you to tell me what to put there** (see §10). Requests are
throttled to about 5 a second, well under the SEC's limit of 10, and cached so each filing is pulled once.

## 4. Assumptions, labelled

- Every number in the model is either **[sourced]** (from a filing or document, with its link and the
  date it became public) or **[assumed]** (a range set by a stated rule, with citations for whatever
  evidence it rests on).
- `assumptions.csv` holds every [assumed] input with low, base and high values, the reason and the
  source. No assumption lives in code.
- **No guessed number is shown as data.** Outputs carry the label of the weakest input behind them.
  A unit forecast built on an assumed ASP is labelled [assumed], even when the dollar figure it comes
  from is [sourced].

## 5. Known data problems, and how they're handled

1. **Cash flow figures in filings are year-to-date.** Q2 is reported as six months, so single
   quarters are derived (Q2 = H1 − Q1, Q4 = full year − nine months). Derived values are flagged.
2. **Fiscal years differ.** Microsoft's ends in June, Oracle's in May and NVIDIA's in late January.
   Each fiscal quarter maps to the calendar quarter that holds most of its days. NVIDIA's quarter
   ending in late April counts as calendar Q1.
3. **Headline capex isn't one tag.** Microsoft, Amazon and Meta report "capex including finance
   leases" in their calls, which is bigger than the cash line in filings. The model uses cash capex
   **plus** finance-lease additions where they're tagged, and notes which definition each buyer uses.
4. **Restatements.** A figure can be revised in a later filing. The backtest uses the **first-filed**
   value for each period, as known at the time. The forecast uses the latest.
5. **Capex isn't spent on NVIDIA in the same quarter.** Servers are often paid for after delivery,
   or arrive under finance leases. The lag L is a scenario input, not fitted.
6. **"Units" is ambiguous.** A GB200 NVL72 rack holds 72 GPUs, and some revenue is networking. Units
   are reported as **GPU-equivalents** (one GPU package), from compute revenue only.

## 6. Backtest (validation)

- **Period:** calendar 2022 Q1 to the latest reported quarter, about 18 quarters.
- **Point in time:** at each quarter-end T, the model only sees filings dated on or before T, guidance
  published on or before T, and the assumptions file. It forecasts NVIDIA Data Center revenue for
  T+1 to T+4.
- **Compared with:** NVIDIA's reported Data Center revenue, plus three simple guesses made at the
  same time: last quarter repeated, last year's growth continued, and NVIDIA's own next-quarter
  guidance (for T+1 only).
- **Reported:** average percentage error and its direction, by horizon, next to the simple guesses.
- **Honest limits, written now:**
  - 18 quarters is a small sample, and it holds one regime change: the AI boom that followed ChatGPT
    in late 2022.
  - The model's share assumptions are being set today, with hindsight about 2023-2025. So the
    backtest can't fully test them. It mainly tests the plumbing and the capex-to-revenue link.
  - **Nothing will be tuned to make the backtest look better.** If a parameter is fitted at all, it's
    fitted only on quarters before each forecast date, and the write-up says so.
  - Historical guidance has to be entered by hand for every past quarter. That's the costliest part
    of the backtest (see §9).

## 6b. Credibility and sentiment: do people believe the guidance? (added 2026-11-17, owner's request)

**Why:** companies are guiding to record capex, but the market is visibly sceptical. Stored headlines
from Nov 13-17 2026 include "AI bubble" warnings, Meta falling after raising capex again, and a Jefferies
strategist saying hyperscalers now have an excuse to cut spending. Guidance at face value may be the
wrong input.

**Two kinds of doubt, kept apart:**
- **They won't actually spend it:** a spending miss. This directly lowers NVIDIA demand.
- **They'll spend it, but it won't pay off:** a doubt about returns. It can lower share prices
  without lowering spending, at least for a while. It's a leading risk for the digestion case.

**What's measured, at each past earnings release, using only what was public then:**

| Measure | What it is | Label |
|---|---|---|
| Delivery record | Capex actually spent ÷ capex guided, for each company, over guidance periods already finished at that date (an expanding window) | [sourced] |
| Street expectation | The analyst consensus for next year's capex as quoted in press coverage at the time (Reuters, Bloomberg and CNBC often cite Visible Alpha or FactSet). Gap = guidance − consensus. Coverage will be patchy, especially in 2022; gaps stay empty and are counted | [sourced] |
| Market reaction | The company's stock and NVIDIA's, from the close before the release to the close after, minus SPY. Computed from prices already in the dashboard database. Ambiguous on its own (a fall can mean "too much spending" as easily as "won't happen"), so it's a diagnostic, not an input | [sourced] |
| Current narrative | Counts of sceptical terms ("bubble", "digestion", "cut back", "overbuild") in the dashboard's stored headlines. History only starts Nov 2026, so it can't be backtested. It informs the current scenario weights only, and is labelled that way | [sourced] counts, [assumed] use |

**Four ways to turn guidance into the capex forecast, fixed now and compared in the backtest:**

| Variant | Capex forecast for the guided period |
|---|---|
| V1 Face value | Guidance as stated (midpoint of a range) |
| V2 Track record | Guidance × that company's delivery record up to that date (1.0 until a guided period has finished) |
| V3 Street | The consensus figure where press reported one, else V2 |
| V4 Trailing only | No guidance: last four quarters' growth carried forward (the "Option A" baseline) |

**Choosing, by a rule fixed now:** the variant with the lowest average percentage error on NVIDIA Data
Center revenue 1 to 4 quarters ahead becomes the base case. It must beat V1 by more than its own
bootstrap noise, otherwise V1 stays the base. The others become scenarios either way. The market
reaction diagnostic is reported as "did sharp negative reactions come before spending misses?",
answered with counts, not fitted into the model.

**Guidance that isn't a number** ("meaningfully higher", "grow sequentially") is recorded word for
word with no number attached. For that period V1 and V2 fall back to V4. Words are never turned into
numbers by judgement.

## 7. Scenarios and risks

| Scenario | What changes |
|---|---|
| **Base** | Guidance where given, then each driver at its base value |
| **Bull** | Capex growth at the top of the range, NVIDIA share held, supply cap loosening on schedule |
| **Bear** | Capex growth at the bottom, NVIDIA share falling as custom chips ramp, China at zero |
| **Capex digestion** | Hyperscaler capex flat or down year on year for 2, 3 or 4 quarters (three variants), then recovering. Modelled on the 2022 inventory correction, when NVIDIA Data Center revenue grew far more slowly |

**Sensitivity:** a tornado chart moving each driver between its low and high value with the others at
base, showing the effect on cumulative 8-quarter demand.

**Risks, each flagged in the results with the evidence available:**
- **Customer concentration:** NVIDIA's 10-K share of revenue from its largest direct customers [sourced].
- **Double-ordering and inventory build:** NVIDIA's inventory and supply-commitment trends, plus days
  of inventory at its biggest buyers where disclosed [sourced]. Reported as a warning sign, not a forecast.
- **Export controls:** China bucket scenarios at zero, partial and full [assumed].
- **Custom-chip substitution:** NVIDIA share falling by a set number of points a year in the bear case [assumed].

## 8. Files

```
market-dashboard/nvda_forecast/
  PLAN.md                     this file
  RESULTS.md                  the forecast by scenario, with every input labelled
  ~/MarketData/nvda_forecast/raw/edgar/   cached EDGAR JSON, one file per company (outside git, like all data)
  data/
    manual/guidance.csv       hand-entered guidance: company, date published, period, value, quote, link
    manual/assumptions.csv    every [assumed] input: low / base / high, unit, reason, sources
    manual/nvda_dc.csv        NVIDIA Data Center revenue, only where XBRL lacks it: value, link, date
    processed/                tidy quarterly tables built from the above
  src/
    edgar.py                  fetch and cache company facts; first-filed and latest values per period
    quarters.py               fiscal-to-calendar quarter mapping (not calendar.py: that name is taken by Python)
    capex.py                  quarterly capex per buyer, year-to-date differencing, lease handling
    model.py                  the chain in §2: demand, supply cap, backlog, units
    scenarios.py              bull / base / bear / digestion, and the tornado chart
    backtest.py               point-in-time forecasts against reported revenue
    report.py                 CSVs, charts, and the tables for RESULTS.md
  outputs/
    forecast_by_scenario.csv, backtest.csv, sensitivity.csv
    forecast.png, backtest.png, tornado.png, capex_by_buyer.png
  tests/                      calendar mapping, year-to-date differencing, no-look-ahead check
```

**Environment:** the dashboard's own Python (`~/MarketData/.venv`, matplotlib added 2026-11-17), with
`truststore` because python.org Python on this Mac has no certificate store. Run from `nvda_forecast/`
as `python -m src.<module>`.

## 9. Steps, and where I'll stop to ask

| # | Step | Cost | Stop for your OK? |
|---|---|---|---|
| 1 | This plan | Done | **Yes, now** |
| 2 | Set up the project, plus EDGAR fetch and quarterly capex (7 companies, about 7 API calls) | Small | No, after approval |
| 3 | NVIDIA Data Center revenue history | Small | No |
| 4 | **Web research for guidance and assumptions** (current guidance from 5 hyperscalers; sources for AI share, NVIDIA share, CoWoS, HBM and ASPs) | **Heavy on tokens:** many searches and pages | **Yes** |
| 5 | **Historical guidance for the backtest** (about 18 quarters × 5 companies) | **Heaviest:** about 90 lookups | **Yes.** A cheaper option is to backtest on reported capex only, without guidance |
| 6 | Model, scenarios, backtest, charts | Light compute | No |
| 7 | RESULTS.md | Moderate | Shown to you when done |

## 10. Decisions (owner, 2026-11-17)

1. SEC contact: the owner's own name and email, kept in `~/.config/market-dashboard/sec.env` (outside git),
   set by the owner.
2. Location: inside the market dashboard repo.
3. Historical guidance for the backtest: **Option B**, full history, plus the credibility and sentiment
   layer in §6b. Each of the ~90 lookups also records the street's expectation at the time.
4. Horizon: 8 quarters shown, 12 in the CSVs.

### The original questions

1. **SEC contact:** what name and email should go in the User-Agent? I won't use your email unless you say so.
2. **Location:** is `~/Code/nvda-dc-forecast` (its own git repo, separate from the market dashboard) right?
3. **Step 5:** full historical guidance (costly), capex-only backtest (cheap), or capex-only first and decide later?
4. **Horizon:** 8 or 12 quarters as the headline? I'd suggest 8 shown and 12 in the CSVs, since quarters 9 to 12 rest almost entirely on assumptions.

*Not investment advice. A research model of one company's demand drivers.*
