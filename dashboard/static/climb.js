/* Climb tab: which day this week each crag is most likely to be dry. Data and model: dashboard/climb.py via
   /api/climb (Open-Meteo + NWS, cached 1 h). Crags and every model setting: shared/climb_crags.json.
   Field reports: POST /api/climb_report, saved to shared/climb_reports.json. */
"use strict";

(() => {
  const state = { data: null, crag: null };
  try { state.crag = localStorage.getItem("climb:crag"); } catch { /* private mode */ }

  const parse = (s) => new Date(`${s}T12:00:00Z`);
  const dname = (s) => parse(s).toLocaleDateString("en-US", { timeZone: "UTC", weekday: "short" });
  const dfull = (s) => parse(s).toLocaleDateString("en-US", { timeZone: "UTC", weekday: "short", month: "short", day: "numeric" });
  const pct = (p) => (isNum(p) ? `${Math.round(p * 100)}%` : "–");
  const f0 = (x, u = "") => (isNum(x) ? `${Math.round(x)}${u}` : "–");
  const inch = (x) => (isNum(x) ? `${x.toFixed(2)}″` : "–");
  const today = () => new Date().toLocaleDateString("en-CA", { timeZone: "America/New_York" });

  const tags = (c) => {
    let h = `<span class="cl-tag" title="Which way the rock faces">${esc(c.aspect === "UNKNOWN" ? "aspect ?" : `faces ${c.aspect}`)}</span>`;
    h += `<span class="cl-tag ${c.seepage === "HIGH" ? "bad" : ""}" title="${c.seepage === "HIGH" ? "Known to seep all year: rain and melt over past weeks count" : "Not known to seep: seeps count only while snow on the ground is melting"}">${c.seepage === "HIGH" ? "seeps all year" : "seeps: snowmelt only"}</span>`;
    if (!c.verified) h += `<span class="cl-tag warn" title="${esc(c.note || "")}">unverified</span>`;
    if (c.suggested) h += `<span class="cl-tag" title="Added by Claude as a prominent crag; remove it in shared/climb_crags.json if unwanted">suggested</span>`;
    return h;
  };
  const sq = (d) => {
    const tip = `${dfull(d.date)}: ${pct(d.prob)} dry. ${d.reason}`;
    return `<span class="cl-sq ${d.color}${d.past ? " past" : ""}" title="${esc(tip)}">${pct(d.prob)}${d.no ? (d.no === "rain" ? "✕" : "❄") : d.seeps_share >= 0.5 ? "~" : ""}</span>`;
  };
  const repTag = (r) => (r ? `<span class="cl-tag ${r.status}">${esc(r.status)}</span> <span class="dim">${esc(dfull(r.date))}</span>` : `<span class="dim">–</span>`);

  function renderSummary() {
    const d = state.data;
    const bb = d.best_bet;
    $("#cl-bestbet").textContent = bb ? `${bb.crag} on ${dfull(bb.date)} (${pct(bb.prob)} dry) — ${bb.reason}` : "No day this week looks dry enough at any crag";
    $("#cl-asof").textContent = `Weather model ${etTime(d.open_meteo_at)} ET${d.open_meteo_stale ? " (STALE: fetch failed)" : ""} · refreshes hourly`;
    badge($("#cl-badge"), d.open_meteo_at, 90);
    $("#cl-n").textContent = d.crags.length;
    const days = (d.crags.find((c) => c.days) || { days: [] }).days;
    let h = `<table><thead><tr><th>Crag</th>${days.map((x) => `<th style="text-align:center">${dname(x.date)} ${parse(x.date).getUTCDate()}</th>`).join("")}<th style="text-align:left">Best</th><th style="text-align:left">Backup</th><th style="text-align:left">Why (best day)</th><th style="text-align:left">Alerts</th><th style="text-align:left">Last report</th></tr></thead><tbody>`;
    for (const c of d.crags) {
      if (c.error) { h += `<tr><td>${esc(c.name)}</td><td colspan="12" class="neg" style="text-align:left">${esc(c.error)}</td></tr>`; continue; }
      const al = c.nws.alerts.map((a) => a.event).join(", ");
      h += `<tr class="click${c.id === state.crag ? " sel" : ""}" data-id="${esc(c.id)}"><td>${esc(c.name)}${tags(c)}</td>`
        + c.days.map((x) => `<td style="text-align:center">${sq(x)}</td>`).join("")
        + `<td style="text-align:left">${c.best ? `<b>${dfull(c.best.date)}</b>` : `<span class="dim">none</span>`}</td>`
        + `<td style="text-align:left">${c.backup ? dfull(c.backup.date) : `<span class="dim">none</span>`}</td>`
        + `<td class="wrap">${esc(c.best ? c.best.reason : "no day reaches yellow")}</td>`
        + `<td style="text-align:left" class="${al ? "neg" : "dim"}">${esc(al || "–")}</td>`
        + `<td style="text-align:left">${repTag(c.reports[0])}</td></tr>`;
    }
    $("#cl-summary").innerHTML = h + "</tbody></table>";
  }

  function renderDetail() {
    const d = state.data;
    const c = d.crags.find((x) => x.id === state.crag) || d.crags[0];
    state.crag = c.id;
    $("#cl-pick").innerHTML = d.crags.map((x) => `<option value="${esc(x.id)}"${x.id === c.id ? " selected" : ""}>${esc(x.name)}</option>`).join("");
    $("#cl-detail-title").textContent = c.name;
    $("#cl-detail-badges").innerHTML = tags(c);
    if (c.error) { $("#cl-detail").innerHTML = `<div class="neg">${esc(c.error)}</div>`; return; }
    let h = d.ensemble_problems.map((x) => `<div class="cl-alert">Forecast versions: ${esc(x)}</div>`).join("") + `<div class="note">${esc(c.where)} · ${c.lat}, ${c.lon} · <a href="${esc(c.mp)}" target="_blank" rel="noopener">Mountain Project</a> · ${esc(c.note || "")}</div>`;

    h += c.nws.alerts.map((a) => `<div class="cl-alert" title="${esc(a.headline || "")}">NWS: ${esc(a.event)}${a.ends ? ` until ${esc(etTime(a.ends))}` : ""}</div>`).join("");

    h += `<div class="cl-h">Best day and backup</div><div class="cl-callout">`;
    for (const [label, x] of [["Best", c.best], ["Backup", c.backup]]) {
      h += x ? `<div>${label}: <b>${dfull(x.date)}</b> · ${pct(x.prob)} dry<br><span class="dim">${esc(x.reason)}</span></div>`
        : `<div>${label}: <span class="dim">no day this week reaches ${pct(d.settings.yellow_at)}</span></div>`;
    }
    h += `</div>`;

    const max = Math.max(0.1, ...c.past_rain.map((r) => r.in));
    h += `<div class="cl-h">Rain measured by nearby gauges, last 7 days + today so far</div><div class="cl-bars">`
      + c.past_rain.map((r) => `<div class="cl-bar" title="${esc(dfull(r.date))}: ${inch(r.in)}">${r.in >= 0.01 ? inch(r.in) : ""}<i style="height:${(r.in / max) * 52}px"></i></div>`).join("")
      + `</div><div class="cl-bar-x">${c.past_rain.map((r) => `<span>${r.date === today() ? "Today" : `${dname(r.date)} ${parse(r.date).getUTCDate()}`}</span>`).join("")}</div>`;

    const g = c.gauges;
    if (g.error) h += `<div class="cl-alert">${esc(g.error)}. Past rain may be the weather model's estimate.</div>`;
    else if (g.model_hours) h += `<div class="note neg">${g.model_hours} of the past ${g.past_hours} hours had no gauge reading; the weather model fills those.</div>`;
    if (g.nearest.length) {
      h += `<table class="cl-days"><thead><tr><th>Gauge, 24 h to ~7am</th>${g.days.map((x) => `<th>${dname(x.date)} ${parse(x.date).getUTCDate()}</th>`).join("")}</tr></thead><tbody>`
        + g.nearest.map((n) => `<tr><td class="lbl">${esc(n.name)} · ${n.miles} mi</td>${g.days.map((x) => `<td>${inch(n.days[x.date])}</td>`).join("")}</tr>`).join("")
        + `<tr><td class="lbl"><b>Used (median)</b></td>${g.days.map((x) => `<td><b>${inch(x.in)}</b></td>`).join("")}</tr></tbody></table>`;
    }
    if (g.airport) h += `<div class="note">Timing, and rain since this morning's readings: ${esc(g.airport.name)} (${g.airport.miles} mi).</div>`;

    const rn = c.rain;
    if (rn.error) h += `<div class="note neg">${esc(rn.error)}</div>`;
    else {
      const table = (title, days, rows, label) => `<div class="cl-h">${title}</div><table class="cl-days"><thead><tr><th></th>${days.map((x, i) => `<th>${label(x, i)}</th>`).join("")}<th>Total</th></tr></thead><tbody>`
        + rows.map(([name, k, tip]) => `<tr><td class="lbl" title="${esc(tip)}">${k === "gauge" ? `<b>${name}</b>` : name}</td>${days.map((x) => `<td>${k === "gauge" ? `<b>${inch(x[k])}</b>` : inch(x[k])}</td>`).join("")}<td>${inch(days.reduce((a, x) => a + (x[k] || 0), 0))}</td></tr>`).join("") + `</tbody></table>`;
      const dl = (x) => `${dname(x.date)} ${parse(x.date).getUTCDate()}`;
      const models = [["American model", "american", "GFS"], ["European model", "european", "ECMWF"]];
      h += table("Past 7 days + today so far: measured vs what the models said a few hours ahead (midnight to midnight)", rn.past, [["Gauges (used)", "gauge", "What the dry chance is based on"], ...models], (x, i) => (i === rn.past.length - 1 ? "Today" : dl(x)));
      h += table("Next 7 days: rain forecast", rn.next, models, (x, i) => (i ? dl(x) : "Rest of today"));
    }

    const best = c.best && c.best.date, backup = c.backup && c.backup.date;
    const row = (label, fn, tip) => `<tr><td class="lbl" title="${esc(tip || "")}">${label}</td>${c.days.map((x) => `<td class="${x.date === best ? "best" : ""}">${fn(x)}</td>`).join("")}</tr>`;
    h += `<div class="cl-h">Next 7 days · inputs to the dry chance</div><table class="cl-days"><thead><tr><th></th>${c.days.map((x) => `<th>${dname(x.date)} ${parse(x.date).getUTCDate()}${x.date === best ? " ★" : x.date === backup ? " ☆" : ""}</th>`).join("")}</tr></thead><tbody>`
      + row("Dry chance", (x) => sq(x), "Share of runs (82 forecast versions × drying settings) in which the rock is dry at midday and no real rain falls 9am–4pm")
      + row("High / low °F", (x) => `${f0(x.high_f)} / ${f0(x.low_f)}`)
      + row("Wind / gust mph", (x) => `${f0(x.wind_mph)} / ${f0(x.gust_mph)}`, "Highest during 9am–4pm")
      + row("Rain chance 9–4", (x) => f0(x.rain_chance, "%"), "Highest hourly chance during climbing hours")
      + row("Rain 9–4", (x) => inch(x.rain_window_in))
      + row("Rain prev 24/48/72h", (x) => `${x.rain_24h.toFixed(2)} / ${x.rain_48h.toFixed(2)} / ${x.rain_72h.toFixed(2)}`, "Inches in the 24/48/72 hours before midday (past = measured by gauges, future = forecast)")
      + row("Last real rain", (x) => (x.last_rain_in != null ? `${inch(x.last_rain_in)}, ${x.hours_since_rain > 0 ? `${f0(x.hours_since_rain)}h ago` : "not over yet"}` : "none in 7d"), `An event of at least ${d.settings.rain_min_in}″`)
      + row("Still damp", (x) => pct(x.why.damp), "Chance the rock is still damp at midday, with no rain then")
      + row("Rain 9–4 risk", (x) => pct(x.why.rain), "Share of forecast versions with real rain during climbing hours")
      + row("Ice / snow", (x) => `${pct(x.why.ice)} / ${pct(x.why.snow)}`, "Chance of ice on the rock / snow on the ground")
      + row("Seeps running", (x) => pct(x.seeps_share), "Chance seeps are running. Such runs count as 40% dry: the face can be dry while the seep lines stay wet")
      + row("Water on rock mm", (x) => x.water_mm.toFixed(2), "Typical (middle) run at midday. Under 0.05 counts as dry")
      + row("Rock temp °F", (x) => f0(x.rock_f), "Typical run at midday: sun warms it, wind and evaporation cool it")
      + row("Old model", (x) => `<span class="dim">${pct(x.prob_old)}</span>`, "What the previous drying-hours model says. Kept only to compare against your field reports")
      + row("Snowpack / melt 24h", (x) => `${x.snowpack_in.toFixed(2)} / ${x.melt_24h_in.toFixed(2)}″`, "Water held in the modeled snowpack, and melt in the past 24 h (inches of water)")
      + `</tbody></table><div class="note" style="margin-top:4px">${c.odds.versions} forecast versions. Past temperature, humidity and wind: ${c.odds.airport ? `${esc(c.odds.airport.name)} (${c.odds.airport.miles} mi)` : "weather model (no airport at a similar height)"}; sun is modeled. ~ = seeps likely running, ❄ = mostly snow or ice, ✕ = mostly rain 9am–4pm. Hover a square for its reason. ★ best · ☆ backup.</div>`;

    h += `<div class="cl-h">NWS forecast${c.nws.office ? ` (office ${esc(c.nws.office)})` : ""}</div><div class="cl-nws">`
      + (c.nws.error ? `<div class="neg">${esc(c.nws.error)}</div>` : "")
      + c.nws.forecast.map((p) => `<div title="${esc(p.detail)}"><b>${esc(p.name)}:</b> ${esc(p.detail)}</div>`).join("") + `</div>`;

    h += `<div class="cl-h">Your field reports here</div>`
      + (c.reports.length ? c.reports.map((r) => `<div class="cl-rep">${repTag(r)} ${esc(r.note || "")} <span class="dim">${r.odds ? `· that morning: new model ${pct(r.odds.new)}, old ${pct(r.odds.old)}` : "· no saved odds for that day"}</span></div>`).join("") : `<div class="dim">None yet.</div>`);
    $("#cl-detail").innerHTML = h;
  }

  function renderReports() {
    const d = state.data;
    $("#cl-rep-n").textContent = d.reports.length;
    const names = Object.fromEntries(d.crags.map((c) => [c.id, c.name]));
    $("#cl-reports").innerHTML = `<form class="cl-form" id="cl-form">
        <select class="search" name="crag">${d.crags.map((c) => `<option value="${esc(c.id)}"${c.id === state.crag ? " selected" : ""}>${esc(c.name)}</option>`).join("")}</select>
        <div class="row"><input class="search" type="date" name="date" value="${today()}" max="${today()}">
          <select class="search" name="status"><option value="dry">dry</option><option value="partly">partly</option><option value="wet">wet</option></select></div>
        <input class="search" name="note" maxlength="200" placeholder="Note (optional): which routes, seeps…">
        <button class="chip" type="submit">Save report</button><span class="note" id="cl-form-msg"></span>
      </form>`
      + (d.reports.length ? d.reports.map((r) => `<div class="cl-rep"><b>${esc(names[r.crag] || r.crag)}</b> ${repTag(r)}${r.note ? `<br><span class="dim">${esc(r.note)}</span>` : ""}</div>`).join("")
        : `<div class="dim">No reports yet. Log what you find at the crag; they'll be used later to tune the settings.</div>`);
    $("#cl-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const body = Object.fromEntries(new FormData(e.target));
      const r = await fetch("/api/climb_report", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      const j = await r.json();
      if (!r.ok || j.error) { $("#cl-form-msg").textContent = j.error || r.statusText; return; }
      state.crag = body.crag;
      await loaders.climb();
    });
  }

  $("#cl-summary").addEventListener("click", (e) => {
    const tr = e.target.closest("tr[data-id]");
    if (!tr) return;
    pick(tr.dataset.id);
  });
  $("#cl-pick").addEventListener("change", (e) => pick(e.target.value));
  function pick(id) {
    state.crag = id;
    try { localStorage.setItem("climb:crag", id); } catch { /* ignore */ }
    renderSummary(); renderDetail();
  }

  loaders.climb = async () => {
    if (!state.data) $("#cl-summary").innerHTML = `<div class="dim" style="padding:8px 10px">Fetching Open-Meteo and NWS for each crag (first load can take ~10 s)…</div>`;
    state.data = await api("/api/climb");
    renderSummary(); renderDetail(); renderReports();
  };
})();
