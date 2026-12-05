# How the owner likes to work

*Applies to every task. Sources: the owner's own words in sessions from 2026-11-02 to 2026-12-01.*

## Answers

- **Short.** Answer the question asked, first. The owner has asked for shorter answers more than once.
- **Plain English, from a strategy level.** Don't assume jargon; say what a term means the first time.
- **Never put words in the owner's mouth.** Restate only what they said. (Dec 2026: Claude turned "P/E" into
  "forward P/E" and was told off for it.)
- **Say whose it is.** A forecast, idea or number Claude made is Claude's, not "ours". (Dec 2026: Claude called
  its own 3% Van Hollen forecast "our forecast"; the owner's was 50%.)
- **Honest results.** Say what failed, what was skipped and what isn't known. Never guess past what the data shows.
- **Shell commands** the owner might run go in their own code block.

## Changes

- **Ask before big or structural changes:** redesigns, several files at once, new tabs, anything that changes
  the look or the layout defaults. Show the plan (or a quick mockup), get a yes, then build in small steps the
  owner can see. Small, clearly specified changes (one button, one fix) can go straight ahead.
  (Nov 2026: a 10-minute unasked redesign was undone, and it had emptied `shared/watchlist.json`.)
- **Never let new UI write to shared config files** (`watchlist.json`, `pairs.json`, `snow_spots.json`)
  without testing those writes on their own first.
- **Deliberate order.** Do one thing, check it, then the next. Don't move or reorganize files on your own.
- **Gamma rules** (`collectors/scoring.py`) and **live model versions** are agreed with the owner: never change
  them unasked. A change to a live model is a new version.

## Judgment inputs

When a model needs a judgment input (a rating, a cutoff), set it by a written rule from sourced evidence,
not anyone's gut, the owner's included. Change an input by updating its evidence and re-applying the rule,
never by nudging the number. Keep betting-market prices out of the evidence for any "raw" model that's compared
with those markets. (Politics ratings, 2026-11-10: `politics/ratings_evidence.md`.)
