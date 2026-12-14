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

## Results (`research/blend_test.py`, output in `research/blend_test_output.txt`)
Mean seed-line error over the four primary seasons (lower is better), with at-large misses summed:

| Blend | 2023 | 2024 | 2025 | 2026 | Average | Misses | Better than A |
|---|---|---|---|---|---|---|---|
| **A current** (NET, BPI, KenPom, T-Rank, WAB) | 1.74 | 1.59 | 1.26 | 1.24 | **1.456** | 31 | - |
| B all seven | 1.88 | 1.65 | 1.38 | 1.24 | 1.537 | 33 | 0/4 |
| C swap BPI for SOR | 1.79 | 1.76 | 1.38 | 1.53 | 1.618 | 33 | 0/4 |
| resume only (NET, KPI, SOR, WAB) | 1.71 | 2.12 | 1.59 | 1.71 | 1.779 | 39 | 1/4 |
| predictive only (BPI, KenPom, T-Rank) | 2.00 | 1.50 | 1.21 | 1.18 | 1.471 | 35 | 3/4 |
| A, model weight 0 | 1.74 | 1.47 | 1.29 | 1.21 | 1.426 | 31 | 2/4 |
| A, model weight 0.5 | 1.79 | 1.79 | 1.26 | 1.41 | 1.566 | 32 | 0/4 |
| model alone | 2.24 | 2.21 | 1.35 | 1.82 | 1.904 | 37 | 0/4 |

- **Pass rule: B fail, C fail. A stays.** In December, resume ranks (KPI, SOR) forecast the committee's March seeds worse than predictive ranks:
  a December resume is a handful of games, while predictive ranks anticipate the results still to come. The pre-test hypothesis (lean more on resume) was wrong.
- Exploratory, not adopted: dropping the 20% model share (1.426) and the predictive-only median (1.471) are within noise of A and fail the 3-of-4 rule
  or add misses. Secondary 2022 (Feb 18): B 0.85 vs A 0.97; one season, February, not part of the rule.
- **Against the December Bracket Matrix (scoring only).** Same teams only (in both the December Matrix field and the real field), same metric:
  2023 ours 2.14 vs Matrix 2.00; 2024 1.79 vs 1.79 (the Matrix page is Dec 28, 24 days later than ours); 2025 1.54 vs 1.92; 2026 1.42 vs 1.63.
  Average 1.72 vs 1.84. The December board forecasts Selection Sunday about as well as the human consensus, slightly better on average.
- No code change. The control is untouched (weight 0 on Selection Sunday).
