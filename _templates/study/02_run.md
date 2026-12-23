# Step 2: the run (a checklist, not a file to copy)

1. **Write `collectors/<id>.py`.** A short `#` comment at the top (no docstrings): one line on the idea, "Plan (fixed before results):
   docs/<id>/PLAN.md. Research only.", the command, the data sources and the output folder.
   - Put every number from the plan in one block of constants near the top, marked `# fixed by the plan`.
   - Reuse helpers: `options_collector.connect` and `http_get`, `vol_managed.load` / `monthly` for French data.
   - Open the database read-only unless the study must store data (then say why in the plan).
   - Write results to `~/MarketData/<id>/results-<date>.json`, with the run time and the plan path.
   - Compute the verdict in code from the plan's pass rule, so it can't be chosen afterwards.
2. **Dry checks before the real run:** a tiny date range, or a sanity case with a known answer (for example buy
   and hold matching the plain market return). Never peek at the full result while fixing bugs.
3. **One real run.** If a bug is found after it, fix it, note it in the plan's Changes section with the date
   and the reason, and run again. Say so in the write-up.

---
<!-- CHECK before step 3:
[ ] Each constant matches the plan.
[ ] Trades happen after the signal is known (the right lag for monthly and daily data).
[ ] Costs applied on each switch.
[ ] The output file exists and holds the verdict.
-->
