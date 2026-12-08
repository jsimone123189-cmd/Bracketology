# 47. KenPom and T-Rank from the owner's saved pages (owner decision, 2026-12-08)

## Rule change (owner)
"Kenpom is a commonly used site and bart torvik so yes they need to be incorporated." Then: "No paste, I'll send you the saved site."
This amends two earlier rules for these two sources only: "automatically collected data only" and "no manual statistical data
entry". No number is typed by hand: the owner saves the ratings page in his own logged-in browser and sends the file, and code reads it.
The project still never fetches kenpom.com or barttorvik.com itself (both refuse automated clients; nothing gets around that).

## How it works
- `python -m bracketology.sources.owner_ranks add kenpom|torvik FILE` reads each table row as a rank followed by a known team name,
  refuses a page with fewer than 300 teams or without ranks 1-3, and writes `data/owner_ranks/<season>/<source>_<time>.json`:
  team keys and ranks, capture time, the page's own "data through" note, the saved file's SHA-256, and any unmatched rows.
  **The saved page itself is never stored** (it can carry account details); only ranks go in the repository.
- Every live board uses the newest file of each source if it is at most **2 days** old by capture time (Warren Nolan's copies run
  about a day behind, so an older file is no better). Otherwise it keeps Warren Nolan's column and the page says why.
  Teams missing from the file keep Warren Nolan's rank, and the page counts them.
- The values feed the outside-rank blend (docs/46: median of NET, BPI, KenPom, T-Rank, WAB) and the KenPom/T-Rank columns.
  The page's blend note names each source and date.
- **Not in the graded Selection Sunday bracket.** v2.0 doesn't read KenPom or T-Rank, and the blend weight is 0 on Selection Sunday,
  so B1 and the research snapshot are unchanged. The owner can still use the ranks in his own logged edits (B3).
- No future information: a file is used only from its capture time on. Backtests are untouched (control 335 326 347 344 329 363 356).

## Not built (dropped)
A paste box on the review page was started and removed the same day at the owner's request.
