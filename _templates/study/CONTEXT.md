# Study template: plan → run → write-up

Use this for every new backtest or strategy test. Three steps, each ending in a check that must pass before
the next step starts. Rules: `_shared/testing-standards.md`.

| Step | Make | Check before moving on |
|---|---|---|
| `01_plan.md` | `docs/<id>/PLAN.md` from the template | the owner OK'd it; it's committed before any result is seen |
| `02_run.md` | `collectors/<id>.py`, outputs in `~/MarketData/<id>/` | the code does exactly what the plan says; one run |
| `03_writeup.md` | `docs/<id>/README.md` from the template, `shared/research.json` entry | the verdict follows the plan's pass rule; index rebuilt |

## Status line

The second line of the study's `PLAN.md` and `README.md` is one status line, which `_tools/study_index.py` reads:

```
Status: planned        (plan written, waiting for the owner's OK)
Status: approved       (OK'd and committed; not run yet)
Status: done: failed   (or done: passed / done: safer, not better / done: finding)
```

Studies made before 2026-12-05 have no status line; the index takes their state from `shared/research.json`.

## Naming

`<id>` is short and lower-case with hyphens (`doctor-copper`). The same id names the docs folder, the script, the
output folder and the Research list entry.
