# Snow: ski resorts

## What it is
For each resort: forecasts (stored as made), measured snow from the nearest stations, the resort's own report
(new snow, base, open or closed, runs and lifts open), temperatures and snow-quality flags. Research only.
Moved in from the obsolete iCloud copy on 2026-11-30.

## Files
- `collectors/snow_collector.py` (job `snow`, every 3 h at :40; `resolve` re-picks stations for every resort).
- `shared/snow_spots.json`: the resort list, read in place. The tab's **+ Add resort** edits it and starts the job.
- `dashboard/static/snow.js`; routes `/api/snow`, `/api/snow_day`, `/api/snow_search`, POST `/api/snow_spots`.
- Full detail: README "Snow tab".

## Data
`snow_spot_info`, `snow_forecast` (~4,000 rows a day, **never edited**, backed up by month), `snow_station_daily`,
`snow_resort_daily`, `snow_resort_report` (with `lifts_open`, `lifts_total`, `runs_open`, `runs_total` since 2026-12-04).
Every value is filed under a **ski day**: snow in the 24 hours to 7 am that day.

## Sources
Open-Meteo (forecasts; free, no key; also hourly wet bulb, 850 hPa temperature and freezing level for snowmaking
and rain-or-snow questions), snow-forecast.com (6-day pages; personal reference only), OnTheSnow pages (resort
reports, read from the page's embedded data), SNOTEL/NRCS, BC snow stations, CoCoRaHS, Environment Canada.

## Columns
`snow_forecast`: `spot_id`, `model`, `issued_at`, `issued_date`, `lead_days`, `date` (ski day), `snow_cm`, `rain_mm`,
`precip_mm`, `day_high_c`, `night_low_c`, `tmax_c`, `tmin_c`, `source` (live / archive). Daily, metric. The latest
forecast for a day is the row with the newest `issued_at`. Resort lat/lon/elevations: `snow_spot_info`.

## Answering ski questions
- "Is it open / how much is open": latest `snow_resort_report` row per resort.
- **Snowmaking windows:** wet bulb is **not stored**. Fetch it live from Open-Meteo's hourly forecast
  (`https://api.open-meteo.com/v1/forecast?latitude=..&longitude=..&elevation=..&hourly=wet_bulb_temperature_2m,temperature_850hPa,freezing_level_height&models=best_match,gfs_seamless,ecmwf_ifs025&timezone=America/New_York`,
  coordinates from `snow_spot_info`). Wet bulb at or below 28 °F (−2.2 °C) is marginal, 22 °F (−5.6 °C) or below is
  good. Answer with how many hours, and when, each day falls under each line; say where the models disagree.
- **Rain or snow on the mountain:** compare the freezing level with the summit height, and the 850 hPa temperature with 0 °C.
- Top-to-bottom runs: not stored (OnTheSnow gives counts only).

## Check your work
The `snow` run is ok; the Snow tab in the browser shows the new values (titles are uppercase by CSS, so match text
case-insensitively in checks).

## Open items
- Gaps: Mammoth has no usable station; Sunday River and Saddleback have none within reach; Alberta only valley stations.
- Offered: per-resort trail-status readers for chosen Northeast resorts (top-to-bottom runs). No answer yet.
