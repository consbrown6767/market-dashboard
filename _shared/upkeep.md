# Finishing a piece of work

Before calling something done:

1. **Tested for real:** the job ran (check `runs` or the Status tab), the page shows it (the browser), the tests
   pass (`collectors/test_*.py` where they exist).
2. **Records updated**, in the same piece of work:

| If the change... | Update |
|---|---|
| alters a model, job, table, rule, tab, open item or headline number | `reference.md`, and bump its "Last updated" date (the owner asked for this on 2026-11-09, "for now") |
| finishes a study | an entry in `shared/research.json` (numbers from the write-up), then `python3 _tools/study_index.py` |
| changes how an area works (files, tables, commands, rules) | that area's `areas/<area>/CONTEXT.md` |
| changes a documented behaviour | the matching `README.md` section |
| finishes a roadmap step or changes the plan | `docs/ROADMAP.md` |
| adds a new area, folder or always-rule | `AGENTS.md` (keep it short) |

3. **Commit** the finished piece with a plain message. Never commit data, logs, keys or backups.
4. **Tell the owner** in a few lines what changed, what was checked, and what wasn't.
