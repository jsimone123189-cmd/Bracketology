# 49. Which in-season blend best predicts Selection Sunday? (2026-12-14)

## Why
On the 2026-12-14 board our seeds were within one line of the Bracket Matrix consensus for 45 of 64 shared teams, but leaned one way:
teams with strong predictive ranks and thin resumes (Iowa St., Marquette, Miami FL) sat higher than consensus, and teams with strong
resumes and weak predictive ranks (Pittsburgh, South Carolina, LSU) sat lower. The live blend (docs/46) is 0.8 x median(NET, BPI, KenPom,
T-Rank, WAB) + 0.2 x model position. Three of its five inputs are predictive. The Matrix is only a comparison here, never an input.

The live board's job is to show what the committee will do on Selection Sunday, so the test target is the **real committee S-curve**,
not the Matrix.

## Data (all already collected or existing archive copies; nothing new requested from any site)
- In-season outside ranks: existing Internet Archive copies of Warren Nolan's compare-rankings table, read-only.
  Primary (December-to-mid-January, multi-metric): 2023 (Dec 8, 2022), 2024 (Dec 4, 2023), 2025 (Jan 17, 2025, the nearest copy), 2026 (Dec 2, 2025).
  Columns on every one: NET, KPI, SOR, BPI, KenPom. WAB and T-Rank only on 2025 and 2026.
  Secondary (reported, not used for the decision): 2022 (Feb 18, 2022).
- Model position as of the same date: v2.0 refit without the test season (held out), on rows built from games on or before that date
  (cached game logs already used for training; no new fetch) with NET ranks from the same archived page.
- Truth: `data/history/scurve.json` (committee S-curve) and `in_field`/`champ` from `data/features/<year>.json`.

## Candidates (fixed before running)
Outside rank = median of the listed columns present on that page. WAB missing (2023, 2024) is replaced by the model's own WAB rank, labelled.
- **A, current:** NET, BPI, KenPom, T-Rank, WAB
- **B, all seven:** NET, KPI, SOR, WAB, BPI, KenPom, T-Rank
- **C, swap BPI for SOR:** NET, SOR, KenPom, T-Rank, WAB
- Exploratory only: resume (NET, KPI, SOR, WAB); predictive (BPI, KenPom, T-Rank); NET alone; and model weight 0, 0.5, 1 with A.

## Metrics
1. **Seeding:** rank the 68 real field teams by the candidate; predicted line from that order versus the real line (S-curve position / 4, rounded up).
   Mean absolute line error.
2. **Selection:** among teams that weren't auto-bid winners, take the candidate's top N (N = real at-large count); count real at-larges missed.

## Pass rule (fixed before running)
A replacement for A must: lower the mean seeding error averaged over the four primary seasons; be better in at least 3 of 4 seasons;
and miss no more at-larges in total than A. If both B and C pass, take the lower average error. Otherwise keep A.
Four seasons is a small sample, so even a pass is reported as a modest, in-season-only change. Selection Sunday (weight 0) is unaffected,
so the graded control 335 326 347 344 329 363 356 must still reproduce.
