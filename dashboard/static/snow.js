/* Snow tab: a calendar per resort of forecasts (past, present and future), measured snow from nearby
   stations, the resort's own report, base depth and day/night temperatures. Data: snow_collector.py via
   /api/snow. Stored in cm / mm / deg C; shown in inches / deg F unless Units says metric. */
"use strict";

(() => {
  const NETWORK = { snotel: "SNOTEL", bcasws: "BC snow station", cocorahs: "CoCoRaHS observer", eccc: "Env. Canada" };
  const MOUNTAIN = new Set(["snotel", "bcasws"]);
  const SF = [["snowforecast_top", "top"], ["snowforecast_mid", "mid"], ["snowforecast_bot", "bottom"]];
  const MODEL = { best_match: "Open-Meteo best", ecmwf_ifs025: "European", snowforecast_top: "snow-forecast top",
    snowforecast_mid: "snow-forecast mid", snowforecast_bot: "snow-forecast bottom" };
  const state = { spot: null, month: null, day: null, data: null, units: "us", dayDetail: null };
  try {
    const saved = JSON.parse(localStorage.getItem("snow:prefs") || "{}");
    Object.assign(state, { spot: saved.spot || null, units: saved.units || "us" });
  } catch { /* private mode */ }
  const savePrefs = () => { try { localStorage.setItem("snow:prefs", JSON.stringify({ spot: state.spot, units: state.units })); } catch { /* ignore */ } };

  // ---------- units
  const us = () => state.units === "us";
  const snow = (cm, unit = true) => {
    if (!isNum(cm)) return "–";
    const v = us() ? cm / 2.54 : cm;
    const s = v > 0 && v < 0.5 ? "<1" : v < 10 && us() ? v.toFixed(1).replace(/\.0$/, "") : v.toFixed(0);
    return unit ? `${s}${us() ? "″" : " cm"}` : s;
  };
  const depth = (cm) => (isNum(cm) ? (us() ? `${(cm / 2.54).toFixed(0)}″` : `${cm.toFixed(0)} cm`) : "–");
  const temp = (c) => (isNum(c) ? `${(us() ? c * 9 / 5 + 32 : c).toFixed(0)}°` : "–");
  const rain = (mm) => (isNum(mm) ? (us() ? `${(mm / 25.4).toFixed(2)}″` : `${mm.toFixed(1)} mm`) : "–");
  const elev = (m) => (isNum(m) ? (us() ? `${Math.round(m * 3.281).toLocaleString()} ft` : `${Math.round(m).toLocaleString()} m`) : "–");
  const dist = (k) => (isNum(k) ? (us() ? `${(k / 1.609).toFixed(1)} mi` : `${k.toFixed(1)} km`) : "–");
  const chartSnow = (cm) => (isNum(cm) ? (us() ? cm / 2.54 : cm) : null);
  const chartTemp = (c) => (isNum(c) ? (us() ? c * 9 / 5 + 32 : c) : null);

  const iso = (d) => d.toISOString().slice(0, 10);
  const parse = (s) => new Date(`${s}T12:00:00Z`);
  const addDays = (s, n) => iso(new Date(parse(s).getTime() + n * 86400000));
  const dayName = (s) => parse(s).toLocaleDateString("en-US", { timeZone: "UTC", weekday: "short", month: "short", day: "numeric" });
  const monthName = (m) => parse(`${m}-01`).toLocaleDateString("en-US", { timeZone: "UTC", month: "long", year: "numeric" });

  // ---------- one day, read the same way everywhere on the page
  const stationsOf = () => state.data?.spot?.stations || [];
  const mainStation = () => stationsOf().find((s) => MOUNTAIN.has(s.network)) || stationsOf()[0] || null;
  const key = (st) => `${st.network}:${st.id}`;

  function view(d) {
    const today = state.data.today;
    const kind = d.date < today ? "past" : d.date === today ? "today" : "future";
    const main = mainStation();
    const ms = main ? d.stations[key(main)] : null;
    // Temperatures: a station's own thermometer when it has day/night readings, else the forecast model's.
    const tempSt = stationsOf().map((s) => d.stations[key(s)]).find((x) => x && isNum(x.day_high)) || null;
    const model = kind === "future" ? d.latest?.best_match : d.same_day || d.latest?.best_match;
    const hi = tempSt ? tempSt.day_high : model?.day_high, lo = tempSt ? tempSt.night_low : model?.night_low;
    const measured = isNum(d.resort_new) ? d.resort_new : ms?.new;
    return { d, kind, ms, hi, lo, tempFrom: tempSt ? "station" : model ? "model" : null, rain: model?.rain,
             forecast: kind === "future" ? d.latest?.best_match?.snow : d.night_before?.snow, measured };
  }

  function quality(v, prev) {
    const out = [];
    if (isNum(v.rain) && v.rain >= 2) out.push(["rain", "Rain", "Rain fell (model): wet or icy snow"]);
    if (prev && isNum(prev.hi) && prev.hi > 1 && isNum(v.lo) && v.lo < -1) out.push(["crust", "Refreeze", "Above freezing the day before, then a freeze overnight: likely crust or ice this morning"]);
    if (isNum(v.hi) && v.hi > 3) out.push(["warm", "Warm", "Day high above 37°F (3°C): soft or slushy by afternoon"]);
    if (isNum(v.hi) && v.hi <= -4) out.push(["cold", "Cold", "Stayed below 25°F (−4°C) all day: snow stays dry and soft"]);
    return out;
  }
  const tint = (q) => (q.some((x) => x[0] === "rain") ? "rain" : q.some((x) => x[0] === "warm" || x[0] === "crust") ? "warm" : q.some((x) => x[0] === "cold") ? "cold" : "");

  function verdict(fc, obs) {
    if (!isNum(fc) || !isNum(obs) || (fc < 1 && obs < 1)) return null;
    const gap = fc - obs;
    if (Math.abs(gap) <= Math.max(2.5, 0.3 * Math.max(fc, obs))) return ["ok", "Forecast was close"];
    return gap > 0 ? ["high", "Forecast was too high"] : ["low", "Forecast was too low"];
  }

  // ---------- toolbar: resort picker, add, units
  function drawToolbar() {
    const spots = state.data.spots;
    const groups = [...new Set(spots.map((s) => s.region || "Other"))];
    $("#sn-pick").innerHTML = groups.map((g) => `<optgroup label="${esc(g)}">${spots.filter((s) => (s.region || "Other") === g)
      .map((s) => `<option value="${esc(s.id)}" ${s.id === state.spot ? "selected" : ""}>${esc(s.name)}</option>`).join("")}</optgroup>`).join("");
    $("#sn-units").innerHTML = [["us", "in · °F"], ["metric", "cm · °C"]].map(([k, l]) => `<button class="chip ${k === state.units ? "active" : ""}" data-sn-units="${k}">${l}</button>`).join("");
  }
  $("#sn-pick").addEventListener("change", (e) => pickSpot(e.target.value));
  $("#sn-add-btn").addEventListener("click", () => {
    const box = $("#sn-add");
    box.hidden = !box.hidden;
    if (!box.hidden) $("#sn-add-q").focus();
  });
  let searchTimer;
  $("#sn-add-q").addEventListener("input", (e) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(async () => {
      const q = e.target.value.trim();
      if (q.length < 2) { $("#sn-add-results").innerHTML = ""; return; }
      const r = await api(`/api/snow_search?q=${encodeURIComponent(q)}`);
      $("#sn-add-results").innerHTML = r.results.length ? r.results.map((x) => `<button class="chip" data-sn-add="${esc(x.ots)}" data-sn-name="${esc(x.name)}" title="${esc(x.ots)}">+ ${esc(x.name)} <span class="dim">${esc(x.where)}</span></button>`).join(" ")
        : `<span class="dim">No resort by that name on OnTheSnow</span>`;
    }, 250);
  });
  async function editSpots(body) {
    const r = await fetch("/api/snow_spots", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const j = await r.json();
    if (!r.ok || j.error) throw new Error(j.error || r.statusText);
    return j;
  }

  document.addEventListener("click", async (e) => {
    const t = e.target.closest("[data-sn-units],[data-sn-add],[data-sn-day],[data-sn-month],[data-sn-spot],[data-sn-remove]");
    if (!t || !t.closest("#view-snow")) return;
    if (t.dataset.snUnits) { state.units = t.dataset.snUnits; savePrefs(); drawAll(); }
    if (t.dataset.snAdd) {
      const j = await editSpots({ action: "add", ots: t.dataset.snAdd, name: t.dataset.snName }).catch((x) => alert(x.message));
      if (!j) return;
      const added = j.spots[j.spots.length - 1];
      $("#sn-add").hidden = true; $("#sn-add-q").value = ""; $("#sn-add-results").innerHTML = "";
      state.spot = added.id; savePrefs();
      await loaders.snow();
    }
    if (t.dataset.snRemove) {
      e.stopPropagation();
      const sp = state.data.spots.find((s) => s.id === t.dataset.snRemove);
      if (!confirm(`Remove ${sp?.name || "this resort"} from the list? Its stored data is kept.`)) return;
      await editSpots({ action: "remove", id: t.dataset.snRemove });
      if (state.spot === t.dataset.snRemove) state.spot = null;
      await loaders.snow();
      return;
    }
    if (t.dataset.snSpot) pickSpot(t.dataset.snSpot);
    if (t.dataset.snMonth) { state.month = t.dataset.snMonth; drawCalendar(); }
    if (t.dataset.snDay) { state.day = t.dataset.snDay; drawCalendar(); loadDay(); }
  });

  async function pickSpot(id) {
    state.spot = id; state.day = null; state.month = null; state.dayDetail = null; savePrefs();
    await loaders.snow();
  }

  // ---------- season totals
  function drawSeason() {
    const d = state.data, sp = d.spot;
    $("#sn-season-title").textContent = sp ? `${sp.name}: season since ${dayName(d.season_start)}` : "Season totals";
    if (!sp) { $("#sn-season").innerHTML = `<div class="empty" style="padding:12px">${state.data.spots.find((s) => s.id === state.spot) ? "This resort was just added: the collector is setting it up (a few minutes)." : "Pick a resort."}</div>`; return; }
    const days = d.days.filter((x) => x.date <= d.today);
    const nb = days.reduce((a, x) => a + (x.night_before?.snow || 0), 0);
    const nbDays = days.filter((x) => isNum(x.night_before?.snow)).length;
    const ahead = d.days.filter((x) => x.date > d.today).reduce((a, x) => a + (x.latest?.best_match?.snow || 0), 0);
    const lastReport = [...days].reverse().find((x) => isNum(x.resort_base) || isNum(x.resort_summit));
    const cells = [
      [`Forecast total`, snow(nb), `the night-before forecast for each of ${nbDays} days, added up`],
      [`Next 16 days`, `+${snow(ahead)}`, "latest forecast, not yet fallen"],
      ...(() => {
        const sfDays = days.filter((x) => isNum(x.night_before_by?.snowforecast_mid?.snow));
        const sfAhead = d.days.filter((x) => x.date > d.today).reduce((a, x) => a + (x.latest?.snowforecast_mid?.snow || 0), 0);
        return sfDays.length ? [[`snow-forecast total`, snow(sfDays.reduce((a, x) => a + x.night_before_by.snowforecast_mid.snow, 0)), `mid-mountain, night before, ${sfDays.length} days since ${dayName(sfDays[0].date)}`]]
          : sfAhead ? [[`snow-forecast next 6 days`, `+${snow(sfAhead)}`, "mid-mountain; its totals start once days pass"]] : [];
      })(),
      [`Resort reported`, snow(sp.resort_total), sp.resort_since ? `since ${dayName(sp.resort_since)} (tracking start)` : "no report yet"],
    ];
    for (const st of sp.stations || []) {
      cells.push([`${NETWORK[st.network]}`, snow(st.total), `${st.name}, ${elev(st.elev_m)}, ${dist(st.km)} away${st.network === "cocorahs" || st.network === "eccc" ? ", measured" : ", estimated from depth rise"}`]);
    }
    if (isNum(sp.runs_total) && sp.runs_total > 0) {
      cells.push([`Runs open`, ofTotal(sp.runs_open, sp.runs_total), `${Math.round((100 * (sp.runs_open || 0)) / sp.runs_total)}% · lifts ${ofTotal(sp.lifts_open, sp.lifts_total)} · resort report`]);
    }
    cells.push([`Base (resort)`, depth(lastReport?.resort_base), lastReport ? `summit ${depth(lastReport.resort_summit)} · ${dayName(lastReport.date)}` : "not reported yet (closed?)"]);
    for (const st of (sp.stations || []).filter((s) => isNum(s.depth))) {
      cells.push([`On the ground`, depth(st.depth), `${st.name} · ${dayName(st.depth_date)}`]);
    }
    $("#sn-season").innerHTML = `<div class="stats">${cells.map(([a, b, c]) => `<div class="stat"><small>${esc(a)}</small><strong>${b}</strong><em>${esc(c)}</em></div>`).join("")}</div>`;
    $("#sn-season-sub").textContent = `${elev(d.info.base_m)} base · ${elev(d.info.summit_m)} summit · forecasts at ${elev(d.info.mid_m)}`;
    badge($("#sn-badge"), sp.report_at || d.today, 360, sp.report_at ? `Report ${ago(sp.report_at)}` : "No report yet");
  }

  // ---------- calendar
  function drawCalendar() {
    const d = state.data;
    if (!d.spot) { $("#sn-calendar").innerHTML = ""; $("#sn-cal-nav").innerHTML = ""; return; }
    const first = d.days[0].date.slice(0, 7), last = d.days[d.days.length - 1].date.slice(0, 7);
    state.month = state.month || d.today.slice(0, 7);
    const m = state.month;
    const prevM = iso(new Date(Date.UTC(+m.slice(0, 4), +m.slice(5, 7) - 2, 1))).slice(0, 7);
    const nextM = iso(new Date(Date.UTC(+m.slice(0, 4), +m.slice(5, 7), 1))).slice(0, 7);
    $("#sn-cal-title").textContent = monthName(m);
    $("#sn-cal-nav").innerHTML = `<button class="chip" ${prevM < first ? "disabled" : `data-sn-month="${prevM}"`}>◀</button>
      <button class="chip" data-sn-month="${d.today.slice(0, 7)}">Today</button><button class="chip" ${nextM > last ? "disabled" : `data-sn-month="${nextM}"`}>▶</button>`;
    const byDate = Object.fromEntries(d.days.map((x) => [x.date, x]));
    const start = parse(`${m}-01`);
    const lead = start.getUTCDay();
    const n = new Date(Date.UTC(start.getUTCFullYear(), start.getUTCMonth() + 1, 0)).getUTCDate();
    let html = `<div class="sn-cal">${["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((w) => `<div class="sn-wd">${w}</div>`).join("")}`;
    for (let i = 0; i < lead; i++) html += `<div class="sn-cell empty-cell"></div>`;
    for (let i = 1; i <= n; i++) {
      const date = `${m}-${String(i).padStart(2, "0")}`;
      const day = byDate[date];
      if (!day) { html += `<div class="sn-cell off"><span class="sn-date">${i}</span></div>`; continue; }
      const v = view(day), pv = byDate[addDays(date, -1)] ? view(byDate[addDays(date, -1)]) : null;
      const q = quality(v, pv);
      let body;
      if (v.kind === "future") {
        const ec = day.latest?.ecmwf_ifs025?.snow, sf = day.latest?.snowforecast_mid?.snow, sft = day.latest?.snowforecast_top?.snow;
        body = `<div class="sn-main">${isNum(v.forecast) ? snow(v.forecast) : "–"}</div><div class="sn-sub">${isNum(ec) ? `EC ${snow(ec)}` : "fcst"}</div>
          ${isNum(sf) ? `<div class="sn-sub" title="snow-forecast.com mid / top">SF ${snow(sf, false)}/${snow(sft)}</div>` : ""}`;
      } else {
        const ver = verdict(v.forecast, v.measured);
        body = `<div class="sn-lines">${isNum(day.resort_new) ? `<span><b>R</b> ${snow(day.resort_new)}</span>` : ""}${isNum(v.ms?.new) ? `<span><b>S</b> ${snow(v.ms.new)}</span>` : ""}
          <span class="dim"><b>F</b> ${snow(v.forecast)}</span></div>${ver ? `<i class="sn-dot ${ver[0]}" title="${ver[1]}"></i>` : ""}`;
      }
      const big = (v.kind === "future" ? v.forecast : v.measured) >= 15;
      html += `<div class="sn-cell ${v.kind} ${tint(q)} ${date === state.day ? "sel" : ""} ${big ? "powder" : ""}" data-sn-day="${date}" title="${esc(q.map((x) => x[2]).join("\n"))}">
        <span class="sn-date">${i}</span>${body}<div class="sn-temps">${temp(v.hi)} / ${temp(v.lo)}</div>
        <div class="sn-tags">${q.map((x) => `<span class="sn-tag ${x[0]}">${x[1]}</span>`).join("")}</div></div>`;
    }
    $("#sn-calendar").innerHTML = html + "</div>";
  }

  // ---------- one day
  async function loadDay() {
    if (!state.spot || !state.day) return;
    drawDay();
    state.dayDetail = await api(`/api/snow_day?spot=${encodeURIComponent(state.spot)}&date=${state.day}`);
    drawDay();
  }

  function drawDay() {
    const d = state.data;
    const day = d.days?.find((x) => x.date === state.day);
    if (!day) { $("#sn-day").innerHTML = `<div class="empty">Pick a day.</div>`; return; }
    const v = view(day), pv = d.days.find((x) => x.date === addDays(day.date, -1));
    const q = quality(v, pv ? view(pv) : null);
    $("#sn-day-title").textContent = `${dayName(day.date)} · ${v.kind === "past" ? "past" : v.kind === "today" ? "today" : "forecast"}`;
    const sts = stationsOf();
    const snowRows = [];
    if (v.kind !== "future") {
      snowRows.push(["Resort report", snow(day.resort_new), "OnTheSnow (the resort's own number)"]);
      for (const st of sts) {
        const x = day.stations[key(st)];
        snowRows.push([`${st.name}`, snow(x?.new), `${NETWORK[st.network]}, ${elev(st.elev_m)}${x && !x.measured ? ", estimated from the rise in depth or water content" : ""}`]);
      }
      snowRows.push(["Forecast night before", snow(day.night_before?.snow), day.night_before ? `made ${day.night_before.source === "archive" ? dayName(addDays(day.date, -1)) : etTime(day.night_before.issued)}` : ""]);
    }
    const lt = day.latest || {};
    snowRows.push([v.kind === "future" ? "Forecast (latest)" : "Last forecast", snow(lt.best_match?.snow), lt.best_match ? `best model · ${lt.best_match.source === "archive" ? "archive" : etTime(lt.best_match.issued)}` : ""]);
    if (lt.ecmwf_ifs025) snowRows.push(["European model", snow(lt.ecmwf_ifs025.snow), etTime(lt.ecmwf_ifs025.issued)]);
    const sfH = d.info?.sf_elev || {};
    for (const [m, label] of SF) {
      const nb = day.night_before_by?.[m], last = lt[m];
      if (v.kind !== "future" && nb) snowRows.push([`snow-forecast ${label}, night before`, snow(nb.snow), `${elev(sfH[label === "bottom" ? "bot" : label])} · issued ${etTime(nb.issued)}`]);
      if (last && isNum(last.snow)) snowRows.push([`snow-forecast ${label}${v.kind === "future" ? "" : ", last"}`, snow(last.snow), `${elev(sfH[label === "bottom" ? "bot" : label])} · issued ${etTime(last.issued)}`]);
    }
    if (isNum(v.rain) && v.rain > 0) snowRows.push(["Rain (model)", rain(v.rain), ""]);

    const ground = [];
    if (isNum(day.runs_total) && day.runs_total > 0) ground.push(["Runs / lifts open", `${ofTotal(day.runs_open, day.runs_total)} · ${ofTotal(day.lifts_open, day.lifts_total)}`, "resort report, last read that day"]);
    if (isNum(day.resort_base) || isNum(day.resort_summit)) ground.push(["Resort base / summit", `${depth(day.resort_base)} / ${depth(day.resort_summit)}`, "resort report"]);
    for (const st of sts) {
      const x = day.stations[key(st)];
      if (x && isNum(x.depth)) ground.push([st.name, depth(x.depth), `${NETWORK[st.network]}, ${elev(st.elev_m)}${isNum(x.swe) ? ` · water ${rain(x.swe)}` : ""}`]);
    }
    const temps = [];
    for (const st of sts) {
      const x = day.stations[key(st)];
      if (x && (isNum(x.day_high) || isNum(x.tmax))) temps.push([st.name, isNum(x.day_high) ? `${temp(x.day_high)} / ${temp(x.night_low)}` : `${temp(x.tmax)} / ${temp(x.tmin)}`, isNum(x.day_high) ? `measured, ${elev(st.elev_m)}` : `daily high/low, ${elev(st.elev_m)}`]);
    }
    const mdl = v.kind === "future" ? lt.best_match : day.same_day || lt.best_match;
    if (mdl) temps.push(["Model at mid-mountain", `${temp(mdl.day_high)} / ${temp(mdl.night_low)}`, v.kind === "future" ? "forecast" : "same-day model"]);

    const table = (rows_, head) => rows_.length ? `<div class="sn-h">${head}</div><table><tbody>${rows_.map(([a, b, c]) => `<tr><td>${esc(a)}</td><td><b>${b}</b></td><td class="dim" style="text-align:left;white-space:normal">${esc(c)}</td></tr>`).join("")}</tbody></table>` : "";
    const qText = q.length ? q.map((x) => `<span class="sn-tag ${x[0]}">${x[1]}</span> ${esc(x[2])}`).join("<br>") : `<span class="dim">No warm spells, refreezes or rain flagged.</span>`;

    let hist = `<div class="sn-h">How the forecast changed</div>`;
    const fc = state.dayDetail?.date === day.date && state.dayDetail?.spot === state.spot ? state.dayDetail.forecasts : null;
    if (!fc) hist += `<div class="dim">Loading…</div>`;
    else if (!fc.length) hist += `<div class="dim">No forecasts stored for this day.</div>`;
    else {
      const shown = [...fc].reverse();
      hist += `<table><thead><tr><th>Made</th><th>Days ahead</th><th>Model</th><th>Snow</th><th>Rain</th><th>High / low</th></tr></thead><tbody>${shown.map((f) => `<tr>
        <td>${f.source === "archive" ? `${dayName(f.issued_date)} <span class="dim">archive</span>` : etTime(f.issued_at)}</td><td>${f.lead_days}</td>
        <td class="dim">${esc(MODEL[f.model] || f.model)}</td><td><b>${snow(f.snow_cm)}</b></td><td class="dim">${f.rain_mm > 0 ? rain(f.rain_mm) : "–"}</td>
        <td>${temp(f.day_high_c)} / ${temp(f.night_low_c)}</td></tr>`).join("")}</tbody></table>`;
    }
    $("#sn-day").innerHTML = `${table(snowRows, "New snow")}${table(ground, "On the ground")}${table(temps, "Day high / night low")}
      <div class="sn-h">Snow quality</div><div class="sn-q">${qText}</div>${hist}`;
  }

  // ---------- charts
  function drawCharts() {
    const d = state.data;
    if (!d.spot) { $("#sn-depth-chart").innerHTML = ""; $("#sn-temps-chart").innerHTML = ""; return; }
    const sts = stationsOf();
    const colors = [css("--series-1"), css("--series-3"), css("--normal"), css("--high")];
    const c1 = (state.depthChart = makeChart($("#sn-depth-chart")));
    const leg = [];
    const past = d.days.filter((x) => x.date <= d.today);
    const line = (chart, color, pts, opts = {}) => chart.addLineSeries({ color, lineWidth: 2, priceLineVisible: false, lastValueVisible: false, ...opts }).setData(pts.filter((p) => p.value !== null));
    line(c1, css("--accent"), past.map((x) => ({ time: x.date, value: chartSnow(x.resort_base) })));
    line(c1, css("--text-dim"), past.map((x) => ({ time: x.date, value: chartSnow(x.resort_summit) })), { lineStyle: 2 });
    leg.push(`<span><i style="background:var(--accent)"></i>Resort base</span><span><i style="background:var(--text-dim)"></i>Resort summit</span>`);
    sts.forEach((st, i) => {
      if (!past.some((x) => isNum(x.stations[key(st)]?.depth))) return;
      line(c1, colors[i % colors.length], past.map((x) => ({ time: x.date, value: chartSnow(x.stations[key(st)]?.depth) })));
      leg.push(`<span><i style="background:${colors[i % colors.length]}"></i>${esc(st.name)} depth</span>`);
    });
    const bars = c1.addHistogramSeries({ priceScaleId: "new", color: css("--series-2"), priceLineVisible: false, lastValueVisible: false });
    c1.priceScale("new").applyOptions({ scaleMargins: { top: 0.7, bottom: 0 } });
    bars.setData(d.days.map((x) => {
      const v = view(x);
      const val = v.kind === "future" ? v.forecast : v.measured;
      return isNum(val) ? { time: x.date, value: chartSnow(val), color: v.kind === "future" ? css("--text-muted") : css("--series-2") } : null;
    }).filter(Boolean));
    leg.push(`<span><i style="background:var(--series-2)"></i>New snow (resort, else station)</span><span><i style="background:var(--text-muted)"></i>Forecast</span><span class="dim">${us() ? "inches" : "cm"}</span>`);
    $("#sn-depth-legend").innerHTML = leg.join("");
    c1.timeScale().fitContent();

    const c2 = (state.tempChart = makeChart($("#sn-temps-chart")));
    const vs = d.days.map((x) => [x, view(x)]);
    line(c2, css("--high"), vs.filter(([, v]) => v.kind !== "future").map(([x, v]) => ({ time: x.date, value: chartTemp(v.hi) })));
    line(c2, css("--low"), vs.filter(([, v]) => v.kind !== "future").map(([x, v]) => ({ time: x.date, value: chartTemp(v.lo) })));
    line(c2, css("--high"), vs.filter(([, v]) => v.kind !== "past").map(([x, v]) => ({ time: x.date, value: chartTemp(v.hi) })), { lineStyle: 2, lineWidth: 1 });
    line(c2, css("--low"), vs.filter(([, v]) => v.kind !== "past").map(([x, v]) => ({ time: x.date, value: chartTemp(v.lo) })), { lineStyle: 2, lineWidth: 1 });
    const freeze = c2.addLineSeries({ color: css("--text-muted"), lineWidth: 1, priceLineVisible: false, lastValueVisible: false, lineStyle: 1 });
    freeze.setData(d.days.map((x) => ({ time: x.date, value: us() ? 32 : 0 })));
    $("#sn-temps-legend").innerHTML = `<span><i style="background:var(--high)"></i>Day high (9 am–4 pm)</span><span><i style="background:var(--low)"></i>Night low (4 pm–9 am)</span>
      <span><i style="background:var(--text-muted)"></i>Freezing</span><span class="dim">Station thermometer where there is one, else the model at mid-mountain; dashed = forecast · ${us() ? "°F" : "°C"}</span>`;
    c2.timeScale().fitContent();
  }
  new ResizeObserver(() => { state.depthChart?.timeScale().fitContent(); state.tempChart?.timeScale().fitContent(); }).observe($("#sn-depth-chart"));

  // Runs / lifts open from the resort's report, "3 / 68" (counts start 2026-12-04).
  const ofTotal = (o, t) => (isNum(o) && isNum(t) && t > 0 ? `${o} / ${t}` : "–");

  // ---------- all resorts
  function drawResorts() {
    const spots = state.data.spots;
    $("#sn-resorts-n").textContent = spots.length;
    const regions = [...new Set(spots.map((s) => s.region || "Other"))];
    $("#sn-resorts").innerHTML = `<table><thead><tr><th>Resort</th><th title="Resort's own reports since tracking began">Resort season</th><th>Resort base</th><th>Mountain station season</th><th>Station depth</th><th>Station</th><th>Status</th><th title="Runs open / total, from the resort's report">Runs</th><th title="Lifts open / total, from the resort's report">Lifts</th><th></th></tr></thead><tbody>${regions.map((g) =>
      `<tr><td colspan="10" class="sn-group">${esc(g)}</td></tr>` + spots.filter((s) => (s.region || "Other") === g).map((s) => {
        const st = (s.stations || []).find((x) => MOUNTAIN.has(x.network)) || (s.stations || [])[0];
        const open = s.open_flag === 1 ? `<span class="pos">open</span>` : s.open_flag === 2 ? `<span class="dim">closed</span>` : "";
        return `<tr class="clickable ${s.id === state.spot ? "selected" : ""}" data-sn-spot="${esc(s.id)}"><td>${esc(s.name)}</td>
          <td>${snow(s.resort_total)}</td><td>${depth(s.resort_base)}</td><td>${snow(st?.total)}</td><td>${depth(st?.depth)}</td>
          <td class="dim" style="text-align:left">${st ? `${esc(st.name)} · ${esc(NETWORK[st.network])} · ${dist(st.km)}` : s.ready ? "none nearby" : "setting up…"}</td>
          <td>${open}</td><td>${ofTotal(s.runs_open, s.runs_total)}</td><td>${ofTotal(s.lifts_open, s.lifts_total)}</td><td><button class="chip" data-sn-remove="${esc(s.id)}" title="Remove from the list">×</button></td></tr>`; }).join("")).join("")}</tbody></table>`;
  }

  function drawAll() {
    drawToolbar(); drawSeason(); drawCalendar(); drawDay(); drawCharts(); drawResorts();
  }

  loaders.snow = async () => {
    const first = !state.data;
    state.spot = state.spot || null;
    const d = await api(`/api/snow?spot=${encodeURIComponent(state.spot || "")}`);
    if (!d.ready) { $("#sn-season").innerHTML = `<div class="empty" style="padding:12px">The snow collector hasn't run yet.</div>`; return; }
    if (!state.spot || !d.spots.some((s) => s.id === state.spot)) {
      state.spot = d.spots[0]?.id;
      return loaders.snow();
    }
    state.data = d;
    state.day = state.day || d.today;
    drawAll();
    if (first || state.dayDetail?.spot !== state.spot || state.dayDetail?.date !== state.day) await loadDay();
  };
})();
