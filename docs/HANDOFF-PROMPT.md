# Handoff prompt: beat the top bracketologists

Copy everything below the line into another AI. The code and every test write-up are in the public repo.

---

You're picking up a research problem. **Goal:** make a free, automated NCAA men's basketball bracket projection that consistently scores like the top bracketologists on the Bracket Matrix (bracketmatrix.com). That means the 75th percentile or better in every season tested, not one lucky year.

**Repo (public):** https://github.com/jsimone123189-cmd/Bracketology. Code is in `src/bracketology/`. Experiments are in `research/`, each with an `_output.txt`. Every test has a write-up in `docs/NN-*.md`, with its rules committed before it ran and the results appended after. Read docs/08, docs/11-15 and docs/28-32 first.

## Hard rules from the owner (don't break them)
- $0 a month to run, using only free, legally accessible data that's collected automatically. No paid APIs, no paywall bypassing, no getting around sites that block bots (for example, don't reach Torvik through blocked routes; ESPN's robots.txt blocks AI crawlers).
- No manual entry of statistics. The owner's own documented manual adjustments are allowed.
- No inputs from other bracketologists or the Bracket Matrix consensus at prediction time. Exception, approved by the owner: another bracketologist's past brackets may be used as training labels only (docs/21, docs/32).
- Backtests use no future information. Every feature must exist by the Selection Sunday cutoff.
- No claiming an improvement without out-of-sample evidence. No made-up or stale statistics shown as current.

## How results are judged
- **Seasons:** 2019 and 2021-2026 (2020 had no tournament; NET began in 2018-19). Evaluation is leave-one-season-out: train on six seasons, score the seventh.
- **Scoring (Bracket Matrix):** 3 points for each correct team in the field, plus 3 for the exact seed line or 1 for one line off. The maximum is 408.
- **Baseline v2.0 held-out scores:** 335 326 347 344 329 363 356 (mean 342.9). Matrix percentiles 21, 9, 39, 14, 10, 75, 10. Any new test must reproduce these exactly as its control.
- **Bar to replace v2.0:** +3 mean points, better in at least 5 of 7 seasons, and no season worse than -5. About 92 variants have been tried, so a single pass could be luck. Anything that passes goes to 2027 shadow tracking first.

## What v2.0 is
- **Features**, from game logs (Torvik's free game logs, held locally) plus NET from Wayback captures (as of Saturday night before Selection Sunday): log NET, our own WAB, our own SOR-style metric, our own margin rating, Q1A/Q1/Q2 wins, Q1 losses, Q3/Q4 losses, win %, SOS, road and neutral wins, last-10, best-3 wins, power conference, and auto-bid status. These are z-scored among NET ≤ 120.
- **Selection:** logistic regression plus gradient boosting averaged; auto-bids go in first.
- **Seeding:** a pairwise logistic regression (C=0.1) trained on the committee's published 1-68 overall seed list, using pairs within 16 positions. Lines are filled by S-curve slot sizes.

## Key facts found
- The top group beats v2.0 by about 20 points a season, almost all of it in seeding: about 7 more exact lines (about 49 against 41.6). Selection is about 1.1 wrong teams a season for them against 1.86 for v2.0.
- The 9 consistently good bracketologists (Dom, Bauer, BKS, Sluder, DII, HHD-JT, 801, Elam, T3) correlate .998 with the Matrix consensus. Each sits on the consensus line 80-94% of the time, and when one leaves it, the consensus is right 258 times against 162 (docs/15).
- **In-sample ceiling (docs/30):** fit on all 7 seasons with the answers in hand, v2.0's features with a linear seed formula get only 43.3 exact a season (held out: 41.6). So the committee's order isn't capturable from these features even in hindsight.
- **Free stats reproduce other bracketologists only partly:** dRatings' exact line 55-73% of the time (docs/21), and RFS Bracket Science's 68% held out, with a 70% ceiling in-sample (docs/32).
- The committee moves only 0-4 teams a season off the S-curve for bracketing rules.
- v2.0's misses go both ways at equal rates. No group (power/non-power, at-large/auto) has a consistent direction of error (docs/12). A model trained on its own residuals found no pattern that carries over (docs/28).
- **Lines where v2.0 is weakest:** 5-8 (43% exact against the group's 57%) and small-conference champions (v2.0 0.40 lines of error against the group's 0.19-0.26).

## Tried and failed (mean change vs v2.0; docs number)
- **Player availability** from box scores (hoopR/ESPN archive): -0.9 (10). Torvik rating magnitude: no signal (11).
- **Conference record** in selection: -0.1. Non-conference SOS for non-power teams: -2.1 (12).
- **Auto-bid/champ** in the seed model: +0.1. Random line shifts of any size: always lose (13).
- **Real KPI/SOR/BPI/KenPom ranks:** plain average -8.8 exact (14); learned weights over 4 seasons -2.8 (29).
- **Other model types:** kNN comparables -19.3, nonlinear (boosted) pairwise 0.0 (gains only 2025-26), blend -12.3 (16).
- **Training only on earlier seasons:** -2.6; nonlinear pairs +2.0 (17). RPI: -0.9 (18).
- **Committee's February top-16 reveal** as a lean: -1.3 (19). Bradley-Terry: -2.3 (20).
- **Learning dRatings' order:** -4.1; committee plus dRatings: -1.9 (21).
- **Head-to-head pair feature:** +1.0. Head-to-head plus common opponents: +1.6, better in 3, worse in 1 (22, 23). These are the best found, still under the bar. Recent tournament history: -2.0 (23).
- **2014-18 added with RPI in NET's place:** -3.7 (24). Rest of the team sheet (average NET of wins and losses, NET SOS, NC SOS): -1.1 (25).
- **Nested metric-weight search:** -12.6 alone, -4.3 blended, with weights unstable across folds (26).
- **Committee-stated habits** from ESPN's 2026 mock selection: location-weighted head-to-head +1.0, Q1 loss margin -0.6, double champion -1.7 (27).
- **Residual correction** learned from own held-out misses: -0.6. Ensemble of v2.0, head-to-head plus common opponents, and nonlinear pairs: +0.3, worst -7 (28).
- **Separate seed formulas** for positions 1-16, 17-40 and 41-68: -3.6 (30). Bottom positions 49-68 ordered by NET: -0.9 (31).
- **Learning RFS's order:** -2.0; committee plus RFS: -1.3 (32).
- **Expected-score line assignment** (each team's line probabilities from nested held-out errors, then the bracket with the most expected points under real line capacities, solved with the Hungarian algorithm): moved 0 teams in all 7 seasons. Straight S-curve fill is already optimal, so the whole gap is in the team order, not in turning it into lines (33).
- **Recurring pattern:** what helps 2019/2021 hurts 2022/2025, and the reverse.

## Data audit (docs/33): our inputs match the committee's
- Rebuilt quadrant records match the official NET-sheet records for 93-100% of field teams (mean absolute difference 0.07 games or less).
- Rebuilt SOR, WAB and rating correlate .95-.99 with the real ESPN SOR, WAB, KenPom and BPI.
- NET is the Saturday-night version, which is what the committee sees.

## Owner's 2026 bracket (370 against v2.0's held-out 356), docs/33
- He differed on 23 teams, net +14. **13 of those were on v2.0's low-confidence list (31 teams), worth +10.** The other +4 came from picking Miami (OH) over Auburn.
- He moved non-power at-large teams up and power-conference mid-seeds down. That was v2.0's 2026 bias, but the bias flips direction season to season (right in 4 of 7), so a fixed rule fails.

## Owner's original spreadsheet formula (V1), docs/01 and docs/34
- **Formula:** 0.15·Q1A wins + 0.13·Q1 wins + 0.12·Q2 wins − 0.5·Q3 losses − 1.5·Q4 losses + 0.24·s(WAB rank) + 0.19·s(SOR rank) + 0.17·s(NET rank) + 0.10·s(Torvik rank), where s(x) = 100·(1−(x−1)/199)², unclamped. There's also a column G term (0.06 x unknown count) that can't be rebuilt.
- **Quirks:** the R10 reference shifts 8 rows down and points at empty cells (adds 0). Columns L-N are blank, so column P = O + 8.08 and orders teams the same.
- **Scored on all 7 seasons with rebuilt inputs (nothing fit):** 309 335 314 317 308 350 348 = 325.9 (-17.0 vs v2.0, better only in 2021). Clamping ranks at 200: 329.1. V1 ordering v2.0's field: 327.6.
- **Situations:** V1 is worse than v2.0 on lines 1-4, 5-8, 9-12 and 13-16, on small-conference champions, and on power at-large. It's better in at most 2 of 7 seasons on any of them, so no hybrid qualified. V1 holds no information v2.0 lacks.

## Information-gap round (docs/35)
- **Saturday-night cutoff** (every feature recomputed without Selection Sunday's games; 7-9 field teams play that day): 334 332 339 349 330 359 356, -0.1, better in 3, worse in 3. Failed.
- **Review-process diagnostic** (the nine plus RFS as proxy reviewers, substituting their lines into v2.0's bracket; diagnostic only): low-confidence teams only +568 pooled, high-confidence only +493, all teams +1061. That's about +8.4 a season from low-only review, gaining in 6 of 7 seasons. **Expert review pays across the whole bracket. The low-confidence list is about 1.5 times denser in gains, but it isn't a sharp filter.**
- **Evidence summary:** elite agreement comes from shared crowd information (.998 with the consensus). The best automated Matrix entry, T-Rank, averages 348.9, below the human median of 354.0.

## KEY NEW FINDING: the elite edge is built in championship week (docs/36)
- **Method:** Internet Archive snapshots of bracketmatrix.com one week before Selection Sunday (D-7), for 2021, 2022, 2023, 2025 and 2026 (no usable capture for 2019 or 2024). Elite brackets counted only if updated within 3 days. v2.0 was rebuilt as of D-7 with timestamp-correct NET (Wayback ncaa.com), games through D-7, and only the conference champions decided by then. Retrospective only; never a model input.
- **Exact seed lines against the final committee bracket:** v2.0 went from 28.0 a week out to 42.8 at the end (mean), the elite from 28.5 to 50.7.
- **The gap a week out is +0.5 (tied). On Selection Sunday it's +7.9.** It grew in 5 of 5 seasons.
- (The earlier "67% game-information share" was descriptive only; corrected in docs/39.)

## Championship-week deep dive (docs/39)
- **Audit:** the finding holds on common teams (gap +1.3 at D-7, +7.8 at the final, growing in 5 of 5) and with v2.0 trained on D-7 data (D-7 gap +0.2). No expert used games v2.0 lacked.
- **Decomposition of v2.0's D-7 → final change** (2021-26, exact seeds): champions and bid thieves **+9.3**, final-NET quadrant reclassification -1.0, new games' résumé **+5.0**. The elite gain about 22 over the week, so they extract roughly 13 exact seeds from the week's games and news against v2.0's 5.
- **Conference-tournament surprise** (wins minus expected wins, using pre-tournament ratings): its correlation with v2.0's held-out residual is **positive in 7 of 7 seasons** (mean +0.17). Teams that beat tournament expectations get placed worse by the committee than v2.0 predicts. **v2.0 over-reacts to championship-week results.** The elite lean the same way.
- **Test 26** (CT surprise as a learned feature): -5.0, better in 2, worse in 4. Failed. The signal is too weak for a linear weight.
- **Line moves D-7 → final** (exploratory): elite moves go toward the committee's seed **77%** of the time (554/716). v2.0's game-driven moves go toward it 58% (82/141), close to a coin flip.
- **Open:** what tells the elite which teams to move, and how far? A "pre-tournament résumé plus champion status" model (discounting conference-tournament games) was suggested by these same seasons, so it can only be validated prospectively.

## Anchoring round (docs/40, exploratory: hypothesis came from the same seasons)
- **Overreaction audit:** survives. At-large-only correlation positive in 6 of 7, partial correlation controlling for predicted position positive in 7 of 7 (about +0.2). Not driven by champions (4 of 7). No sign error.
- **Actual v2.0 line moves D-7 → final (2021-26):** auto-bid-driven 63 beneficial / 41 harmful (net +71 exact). **Résumé-driven only about 6 a season: 22 beneficial / 13 harmful (net +9 exact).**
- **Maximum opportunity from limiting v2.0's movement:** freezing all résumé moves = -1.5 exact a season. A perfect selective freeze is at most +1.8 exact a season (about 5 points). **Anchoring can't close the roughly 8-exact gap.**
- **Anchor-CT rule** (seed on each team's pre-conference-tournament résumé; final NET, champions and selection kept current; no parameters): 337 327 334 342 316 350 358 = -5.1, better in 3, worse in 4, exact -3.0. Not shadowed.
- **Corrected interpretation:** the elite gain isn't model restraint. It's moves v2.0 never makes: elite championship-week moves are 77% correct (v2.0's own moves 58-61%), but see docs/41: v2.0 moves about as many teams. That's information or judgment outside the free stats.

## Model-inertia diagnosis (docs/41, exploratory)
- **v2.0 isn't inert:** over championship week it changes 42% of field teams' lines, against 48% for the elite consensus. (The earlier "6 vs 24" compared unlike counts; corrected.)
- **63 elite moves v2.0 missed** (elite moved at least 0.5 lines, v2.0 unchanged): A (model inputs changed by 2+ positions' worth, ranking didn't respond) 7, worth **0** exact. **B (inputs barely changed) 42 (67%)**. C (other teams) 8. D (champion status) 6. **Copying the elite's moves on those teams would cost v2.0 17 exact seeds.** Many elite moves fix the elite's own week-out errors toward v2.0's line.
- **Final-gap teams** (elite majority exact, v2.0 not): 69 against 30 reverse. 34 the elite fixed during the week while v2.0 stayed wrong. 13 errors predate the week. 16 are v2.0 moving away from exact.
- **Decision:** no recoverable information for automation shown. Prioritize structured human review. The model remains the base and handles the auto-bid mechanics (+9.3 exact in the week).

## Path B and 2027 plan (docs/37, docs/38)
- **Review page design:** neighbours panel, résumé comparison, head-to-head, metric disagreement, "why this could be wrong" flags, and an edit form that preserves line sizes.
- **Ledger:** reason codes and confidence on every adjustment, graded per entry after the bracket.
- **2027 tracking:** frozen v2.0, the shadow candidate (v2.0 plus head-to-head and common opponents), and model plus owner edits, all frozen at 12:00 ET on Selection Sunday.

## Review tool built (docs/42)
- `src/bracketology/review.py`, `review_page.py`, `shadow_h2h.py`: B1 frozen v2.0, B2 head-to-head/common-opponent shadow, B3 v2.0 plus owner edits.
- **Edits keep line sizes valid by construction.** Logged with time, line/position before and after, reason code, confidence and phase.
- **Freeze:** at noon ET on Selection Sunday, with SHA-256 and no overwrite.
- **Grading:** Matrix scores and percentiles. The owner's contribution is split into exactly additive edit groups (edits sharing teams are credited jointly).
- **2026 demo** (trained without 2026): B1 356, B2 346, B3 with five replayed owner moves 377.
- **Owner decisions:** private interface and ledger; public site shows only the resulting bracket; freeze at 11:30 ET with a verified noon cutoff. Implemented and tested locally: private storage, a leakage guard, a cutoff-checked idempotent freeze, an independent verify, and recovery. Blocked on approval: private automation host (free private repo plus Cloudflare cron), public-site changes, publishing lines only.

## Pre-approval check (2026-11-15)
- **Live 2027 build works locally:** `python -m bracketology.review build 2027` → `private/review/2027_<time>.html`. It produced a 76-team field, with B1, B2 and B3 on one cutoff and the same field. Early season (median 3 games) gives rough seeds; the shadow is especially unstable this early.
- **How saving works:** edit on the page → Edit log → Copy JSON → paste into `private/reviews/2027.json`. Later that file lives in the private repo, editable on github.com from a phone. The next build applies it. No server, $0.
- **The 377 replay is not the owner's submission.** The five replayed moves are in his submitted 2026 bracket, but their reason codes, confidence and timestamps were invented for the demo. They were also picked with hindsight (all five scored). His real 23 changes from v2.0 netted +14 (370 vs 356). The replay and his bracket differ on 16 teams, net +7 to the replay.
- **Schedule:** Selection Sunday is March 14, 2027, and daylight saving starts at 2 a.m. that day. The cutoff is computed as noon America/New_York with zoneinfo, which comes to 16:00 UTC. The freeze runs at 15:30 UTC with a retry at 15:45; verification at 16:05 and 16:30. Cloudflare crons are UTC-only, so they must be updated each year. The freeze rejects data collected after noon New York time regardless of when it runs.
- **Field size:** configurable through `fieldformat.format_for` (68 through 2026, 76 from 2027). The scoring rubric has no team count; the maximum is size × 6. Leftover hard-coded 68s exist only in unused research modules (`backtest.py`, `picker.py`).
- **Proposed automation (not built):** a free private GitHub repo that runs build, freeze and verify. Token A (private repo Actions) is stored as a Cloudflare Worker secret; token B (public repo Contents) is used only to push a lines-only public bracket. Exposure risks: making the repo public later, or the public site's "Edited (model N)" tags plus the public model bracket revealing edits. That needs a site change.
- **Owner approval needed for:** the private repo, both tokens, the Cloudflare crons and dispatch, the public site/snapshot change, and whether to keep the noon freeze (most Sunday conference finals are played after noon).

## 2027 workflow finalized (2026-11-15, docs/43)
- **2026 baseline:** the owner's genuine 2026 submission scored 370 vs v2.0's 356. The 377 demo replay is not evidence.
- **Two immutable Selection Sunday snapshots (built, tested, 53 tests pass):**
  - **research:** noon America/New_York, B1/B2/B3, graded under docs/38;
  - **final competitive:** newest review taken after every Sunday conference final is over (scoreboard read before collection and cross-checked against the games used), before `FINAL_DEADLINE_ET`.
  - Final deadline: **5:45 p.m. ET (21:45 UTC) on March 14, 2027** (owner, 2026-11-17: Matrix collection is due by Selection Sunday before the 6 p.m. ET show; 15-minute margin). Re-check if CBS announces a different show time. If the last conference final isn't over by 5:35, the final is frozen INCOMPLETE and labelled.
- **2025 and 2026 Sunday finals:** five each, the last tipping at 3:30 p.m. ET (ending about 5:30 p.m.), against a 6 p.m. reveal. The 2027 schedules aren't published.
- **Recommended private editing:** a Cloudflare Access (one-time PIN, owner's email only) + Worker + D1 page with a Save button and server timestamps, preferred over a private GitHub repo.
  - **Checked:** Zero Trust Free is $0 for up to 50 users, but signup asks for payment details. Workers Free allows 5 crons per account and 10 ms CPU. D1 Free allows 100k writes a day. Private GitHub Pages needs an organization.
- **Public site leaks to remove (approval needed):** `model_line`, `override_reason` and `p_in` per team, the review list, and `model_bracket`/ledger on the public snapshots branch.
- **Status:** awaiting owner approvals A-E in docs/43. No tokens, deploys or cron changes made.

## Private review interface built locally (2026-11-15, docs/44)
- **`review-worker/`:** a Cloudflare Worker with D1, tested with `wrangler dev` and a local database. Not deployed, no credentials, Access not configured.
- **Login:** Access token checked on every request (signature, audience, issuer, expiry, owner email). Fails closed. A service token is accepted only for upload and published-lines.
- **Storage:** edits, reviews and snapshots are append-only at the database level. Edits get server timestamps.
- **Both snapshots** are built in the Worker. The exported research snapshot passes the Python verifier.
- **Engine:** the JS edit engine is identical to Python on 400 random sequences.
- **Phone page:** board → team sheet → line buttons, reason, confidence → Preview → Save; history with undo and backup download.
- **Tests:** Worker 18 pass. Python 55 on master, 59 on branch `public-privacy`.
- **Free-plan CPU:** freeze 5-6 ms in Node (10 ms limit), after storing a 20 KB core per review.
- **Public privacy (branch, not merged):** removes `model_line`, `override_reason`, `p_in`, the review list, model bracket, ranking, overrides and ledger. The published bracket arrives as lines only from the Worker. In model-only mode the page is unchanged.
- **Bug fixed:** a failed "add" with a bad line removed a team without restoring it.
- **Awaiting owner approvals 1, A-G in docs/44.** No model experiments.

## Pre-deployment hardening (2026-11-15, docs/45)
- **Backups:**
  - an append-only second D1 database, filled daily by cron, after each freeze and when the page opens with a stale backup; each run cross-checks counts, an edit-log hash and snapshot hashes;
  - an off-site bundle download with a staleness reminder;
  - D1 Time Travel, 7 days.
- **Restore** (`scripts/restore.mjs`, handles D1's 100 KB statement limit): tested from the backup database and from the bundle into fresh databases. Edits, timestamps, undo, B3, publications and both snapshot hashes are identical, and the snapshots verify.
- **CPU:** engine about 3× faster (parity kept), freeze replayed in chunks of 150 edits. At 500 edits every request measures 7 ms or less in Node. Fallback ladder: smaller chunks → B3 checkpoint → manual Python freeze. No paid plan.
- **Incomplete final:** a freeze waits while any conference final is in progress and is taken incomplete only in the last 10 minutes. The review page shows a red banner, the public page a label, and the stage-3 workflow sends an email alert.
- **Access:** route matrix tested. The service token reaches only upload and published lines. New Publish step: drafts never leave the Worker.
- **Staged plan:** 1 Access+Worker+D1, 2 phone acceptance, 3 daily upload + merge branch, 4 Selection Sunday timer + rehearsal. Inactive drafts are in `review-worker/deploy/`. The stage-4 timer is simulated in tests.
- **Tests:** Worker 29. Python 55 on master, 60 on the branch. Nothing deployed.

## Stage 1 started (2026-11-15)
- **Owner approved Stage 1 only:** the private Access + Worker + D1 review interface.
- **Research freeze:** moved to 12:01 p.m. America/New_York, strict noon cutoff for data and edits; refused earlier (Worker and Python, tested). Final snapshot unchanged.
- **Dashboard setup done by the owner (2026-11-15):**
  - the account is on Workers Paid ($5/month, already paid for other projects), and Zero Trust "Teams Free Base" already existed; bracketology adds $0;
  - Access: team domain `shiny-shadow-97c9.cloudflareaccess.com`; One-time PIN added; app "JBP Review" on `review.jaysbracketplays.com` with policy "Owner only" (Allow, owner's email, 24 h); the existing "Running Analytics" app is untouched;
  - D1 `jbp_private` and `jbp_backup` created (ids in `review-worker/wrangler.jsonc`);
  - a dedicated token "JBP review deploy" (Edit Cloudflare Workers template + D1 Write, zone jaysbracketplays.com, 1 year), rolled once after being pasted in chat; the site's `CLOUDFLARE_API_TOKEN` is untouched;
  - GitHub secrets `REVIEW_CF_API_TOKEN`, `REVIEW_ACCESS_TEAM_DOMAIN`, `REVIEW_ACCESS_AUD`, `REVIEW_OWNER_EMAIL`.
- **Deploy prepared and approved:** `.github/workflows/review-deploy.yml` (manual only) applies both migrations, deploys with `--secrets-file` so code and secrets arrive in one upload, then checks an anonymous request is refused (retries up to 10 min for the certificate). Dry run, 29 Worker tests and 56 Python tests pass. The owner starts it with Run workflow.
- **Stage 1 deployed (2026-11-16 01:08 UTC, run #1 success):** the owner logged in on his phone with the email code and saw the empty "Review 2027" page. Anonymous requests to `/`, `/api/state`, `/api/export` and `/api/machine/published` all get a 302 to the Access login. The public site is unchanged.
- **Stage 2 done (2026-11-16):** service token "JBP review upload" with a Service Auth policy; review-deploy run 2 added `MACHINE_CLIENT_ID`; review-upload-once run 1 stored one review (collected 10:54 UTC, 199 KB, core 20 KB). Owner tested on his phone: one move and one undo saved with server times. Measured Cloudflare CPU: page 2 ms, state 6-7 ms, edits 3-4 ms (the account is on Workers Paid, so the 10 ms free limit doesn't apply). Not exercised: the backup button, the bundle download, and Swap/Add/Remove on the live page (all covered by local tests); the nightly 09:23 UTC cron copies to `jbp_backup`. Publish was deliberately skipped (permanent record; test it in the stage-4 rehearsal).
- **Owner feedback:** LSU sits on the 1-2 line in November (4-0; our own rating and SOR rank 1 from four games, while NET 77, KenPom 60, T-Rank 69, BPI 53). The owner thinks about a 6. Model unchanged; the review page is the intended fix. An early-season stabilizer would be a new model change needing approval.
- **Early-season blend (owner decision, docs/46):** live boards blend the model's place with the median of NET/BPI/KenPom/T-Rank (Warren Nolan columns) at weight `1 - median games/20`; 0 from 20 games, so Selection Sunday, B1 and backtests are v2.0 exactly (control reproduces). LSU went from overall 4 to 30. Warren Nolan's KenPom column lags KenPom's own site (LSU 60 vs 23). No accuracy claim.
- **Stage 3 done (2026-11-16):** `public-privacy` merged (65 Python tests pass); `daily-update.yml` builds and uploads the private review each run (continue-on-error), fetches published lines (404 = model), and fails a final alert step if the final snapshot is incomplete. The public page still shows Coming Soon until a median of 15 games and `PUBLISH_BRACKET=true`.
- **Daily-update failure (2026-11-16 12:08 UTC, "No jobs were run"):** the Stage 3 incomplete-final step was written `run: { ... }`, which YAML reads as a mapping, so GitHub rejected the whole file on push. Fixed in 511febe; every workflow now checked for text `run` steps.
- **Blend changed (owner decision):** 80% outside ranks on every live board until Selection Sunday, no fade; 0 on Selection Sunday because that was already tested and lost (−8.8 / −2.8). KenPom: kenpom.com and Massey block automated clients (not circumvented); ESPN BPI agrees with Warren Nolan's BPI, so WN is about a day behind, not wrong. NCAA team sheets turned out unusable (2026-12-08): stats.ncaa.org denies automated clients (403, not circumvented), and the public sheets dropped the other metrics in 2020-21. KenPom stays Warren Nolan's copy. Official NET (first release through Dec. 7) flows in automatically and matched for all 365 teams. **WAB added to the blend (owner, 2026-12-08):** outside rank = median of NET, BPI, KenPom, T-Rank, WAB; control reproduces. **KenPom and T-Rank from the owner's saved pages (owner rule change, 2026-12-08, docs/47):** he saves the ratings page in his own browser and sends the file; `python -m bracketology.sources.owner_ranks add kenpom|torvik FILE` writes ranks only to data/owner_ranks/; used on live boards for 2 days from capture, else Warren Nolan's copy with a warning. Not used by B1/Selection Sunday (blend weight 0; v2.0 doesn't read them). The project still never fetches either site.
- **Stage 4 part 1 done:** `trigger/worker.js` runs Selection Sunday through a service binding to `jbp-review` (cron `1-56/5 15-22 14 3 *`), daily cron unchanged; deploys with `deploy-trigger.yml`. Worker tests 29/29 (a publish test was made independent of the day's board).
- **Not done:** part 2, the dress rehearsal (planned Sunday 2026-12-13, test season); replace `DISPATCH_TOKEN` before 2027-04-30.

## KenPom champion study and contender screen (2026-12-13, docs/48)
- Owner approved reading KenPom through Internet Archive copies of its public pages (kenpom.com 403s us). No login, no new archive captures.
- Champion study, 27 of 28 champions 1999-2026: mid-December median net rank 3 (17 of 21 top 10, worst 29th); every champion finished top 10 net; 21 of 23 finished top 20 on both offense and defense. In December, 6 of 18 champions were 14th or worse on defense. The 5th-6th vs 14th defense gap is about 2.5 points per 100.
- `python -m bracketology.contenders` lists teams fitting the champion profile for that point of the season; `... TeamA TeamB` gives KenPom-method matchup odds (unvalidated until backtested on archived pre-tournament ratings).
- Research only: not a model input, not in the daily workflow until the owner approves.
- Also fixed 2026-12-11: NCAA feed spelled the UAC "uac" and "uac-", giving 33 automatic bids; conference codes now normalized.

## Tournament round profiles and upsets (2026-12-14, private/research/tourney_profiles, gitignored)
- Data: KenPom pre-tournament pages 2012-2026 (archive copies), NCAA tournament results with seeds (henrygd feed), spreads 2012-2024 from github.com/zachmayer/point_spreads (BSD-2, mostly Covers; 780 of 801 games matched). ESPN's API 403s us (not circumvented).
- Entering-tournament ranks, median (worst): Sweet 16 O 16 (259), D 20 (285); Elite 8 O 10, D 18; Final Four O 8, D 17; title game O 6, D 11; champions net 3 (25), O 4 (80), D 11 (57). Offense top 25: 66% of Sweet 16 teams up to 93% of champions; defense top 25: 56% up to 79%.
- R64+R32 upsets (seed gap 2+): 24%. Favorites with O and D both top 25 lose 12%; O outside top 40 lose 41%; D outside top 40 lose 31%. Line, KenPom and seed pick winners equally well (~75%).
- Favorites of 9.5+ points with defense worse than 60th lost 8 of 24 vs 10 of 155 otherwise; held in both halves of the period. Small sample, in-sample only, not a model input.

## Pre-tournament stats beyond KenPom (2026-12-14, private/research/tourney_stats, gitignored)
- Data: Sports-Reference game logs for all 949 NCAA tournament teams 2012-2026, using only games before each year's First Four (raw, not schedule-adjusted), plus KenPom pre-tournament tempo, O and D. 26 stats: tempo, 3P%, 3PA rate, share of points from 3s and from FTs, 2P%, eFG%, FT%, FT rate, TO%, ORB%, assist, steal and block rates, the opponent versions, DRB%, last-10 margin, close-game win%, plus 6 matchup terms.
- Method: each stat z-scored within its year's field and added to a base of KenPom net difference, or of the Covers line. Leave-one-year-out log loss, 100 within-year permutations per test.
- Result: 12 of 288 tests reached p<=0.05; chance alone predicts about 14. Nothing adds reliably to KenPom net or the line for upsets, game winners or round-by-round advancement. 3P%, 3PA rate, tempo, FT% and turnovers are all noise once net is known.
- The one consistent signal is offense versus defense balance at equal net (E8 p=.01, title game p=.04, title p=.01; 11 of 14 years). Top-8 KenPom teams whose D rank beats their O rank by 10+ spots: 27 teams, 22% reached the E8, 7% the F4, 1 champion (2013 Louisville). Offense-first top-8: 56% E8, 33% F4, 7 champions. Balanced top-8: 63%, 33%, 5. Small sample; it matches the earlier finding that champions' median O rank is 4 and D rank 11.
- Turnover matchup (underdog forces TOs and favorite gives them up) versus the line: underdogs won 30% against 28% expected in the top third, but the effect wasn't stable across 2012-18 and 2019-24. Not usable.

## In-season blend test (2026-12-14, docs/49)
- Question: should the December board lean more on resume ranks (KPI, SOR) the way Bracket Matrix brackets do? Target: the real committee S-curve, not the Matrix.
- Data: existing archive copies of Warren Nolan's table from 2023 (Dec 8), 2024 (Dec 4), 2025 (Jan 17) and 2026 (Dec 2); v2.0 refit holding out each season, on games through that date.
- Result: the current blend, 0.8 x median(NET, BPI, KenPom, T-Rank, WAB), had the lowest seed-line error (1.456). All seven metrics 1.537, swapping BPI for SOR 1.618, resume only 1.779. Both pre-registered alternatives failed (0 of 4 seasons better). December resumes are too thin; predictive ranks forecast March seeding better.
- Against the December Matrix consensus, same teams and metric (scoring only): ours 1.72 vs the Matrix's 1.84 average (better 2, tied 1, worse 1). No code change.
- Follow-up (2026-12-15, `research/blend_field_test.py`): the live board picks at-larges by v2.0's p_in and uses the blend only for order, but docs/49 scored at-large misses from the blended order. Same December inputs, at-large misses over the 4 primary seasons: p_in (live) 42, model order 37, 80/20 blend 35 (13/12/5/12 vs 13/9/6/7). The Feb 2022 secondary goes the other way (3 vs 6). The visible symptom in 2027: Gonzaga is blended about 29th but left out; South Carolina is blended 72nd but in, as a 13. Owner approved 2026-12-15: early.stabilize now re-deals p_in in blended order too, so the field follows the blend. Same day (`research/blend_mean_test.py`): median of the five ranks stays; mean 1.574, trimmed mean 1.500, mean of log ranks 1.522 vs median 1.456.

## Bracket Matrix entries: do the best stay best, and does blending top entries help? (2026-12-15, `research/amalgam_test.py`, retrospective only, never an input)
- Final Matrix pages 2019, 2021-26, Matrix scoring, the Matrix column excluded. Top entries for season Y are chosen from seasons before Y only (2+ earlier seasons).
- Persistence is weak: an entry's percentile this season correlates 0.31-0.51 with its earlier average.
- Blending beats picking. 2022-26 averages: the single best earlier entry 357.8 (60th percentile); each of the earlier top 5 on its own 359.2 (64th); a blend of the top 3 364.8 (78th), top 5 366.0 (82nd), top 15 367.2 (83rd); every entry blended 368.4 (85th); the best entry in hindsight 376.4. Blending everyone beats blending the "best" few.
- Consistent with docs/15 (the consistent nine track the consensus at 0.998-0.999) and docs/36 (the elite edge is crowd convergence in championship week). Nothing here is usable as an input under the owner's rules.

## Confidence-guided adjustments vs the consensus (2026-12-15, `research/confidence_edge_test.py`, retrospective only)
- Owner question: if he adjusts using our confidence ratings, does he beat the consensus? Selection Sunday, v2.0 held out, 2019 and 2021-26, Matrix scoring; the Matrix column stands in for the crowd.
- Consensus 367.4. v2.0 342.9 (-24.6, worse all 7). v2.0 with teams under 30/50/70% confidence moved to the consensus line: -18.1/-14.4/-6.6 vs consensus. The consensus, keeping v2.0's line only where v2.0 is 30/50/70%+ confident: -13.9/-10.1/-2.3 (never better in any season).
- Our confidence ratings don't find spots where we beat the crowd on Selection Sunday. They still rank where review pays (docs/35).
- Follow-up (`research/confidence_oracle_test.py`): confidence is under-stated, not calibrated. Pooled exact rates: stated 20-30% -> 46% actual, 30-40% -> 49%, 50-60% -> 66%, 60-70% -> 79%, 70%+ about right. Ceiling if the owner fixed every team under 50% perfectly (~31 a season): 387.4, +20.0 vs consensus, better all 7. Under 30% (~18 teams): +0.1. Under 70% (~57): +36. A real reviewer must find which of those ~31 are wrong (about half already are exact) and which way: the Matrix as reviewer of the under-50% teams reached only 353.0; the owner's own 2026 bracket was 370 vs consensus 388.
- Recalibrated (owner request, `research/confidence_recalibrate.py`, live in project.confidence as CONF_CAL = (0.5209, 0.7874), Platt on logit(raw)): held out by season, Brier .2344 -> .2207; stated 40-50% now 47% exact, 60-70% 68%, 70-80% 74%. The order of teams is unchanged (monotonic), so it compresses: ~23 teams a season fall under 50% (was 31), ~11 under 45%, ~1 under 40%.
- Perfect owner fixes on the new scale, vs consensus: under 50% +6.0 (better 4/7), 45% -9.3, 40% -22.3, 35% -22.9. On the old scale: 50% +20.0 (7/7), 45% +18.0, 40% +16.4, 35% +9.0. Only the number of teams fixed matters; fixing more is always better when every fix is right. About 47% of the flagged teams are already exact.
- Built on request: a private "vs Matrix" tab on the review page (`matrix_compare.py`) listing teams 2+ lines from today's Matrix average, or in/out disagreements, with our confidence. Comparison only, never an input.

## Searched and not found
- No free, automatic injury or availability source with past seasons (docs/27).
- RFS Bracket Science (rfsbracketscience.blogspot.com) publishes no method.
- dRatings: its own Bradley-Terry ratings plus RPI plus SOS plus unnamed factors; archived ratings exist only for 2021.

## Open ideas not yet tested
- Ask RFS or dRatings directly how they seed.
- The timing of RFS's final-week brackets (3/11-3/15): does their edge come from conference-tournament results?
- A free source of past injury or availability news.
- The owner's own adjustments on the model's daily low-confidence list. The owner's own 2026 Matrix bracket scored 370, against v2.0's held-out 356.
- 2027 shadow tracking of head-to-head plus common opponents and nonlinear pairs.

## What I need back from you
You may not be able to run the code. If not, give me **one to three specific, untested experiments**, ranked. For each one:
- the hypothesis, and why it should beat the documented limits (in-sample linear ceiling 43 exact; the top bracketologists only 55-73% reproducible from free stats; misses not consistent in direction),
- the exact data, with a free, legal, automatic source that has seasons back to 2019 as of Selection Sunday,
- the exact algorithm, with settings fixed in advance,
- the pass/fail rule.

Don't propose anything in the "tried and failed" list or a reweighting of the same features. If you think the gap can't be closed with free data, say so and point to the specific evidence above.

## How to work
- Write each test's rules into a new `docs/NN-*.md`, commit it, then run.
- The control must reproduce 335 326 347 344 329 363 356.
- Report all seven seasons, the mean change, better/worse counts, the worst season, and Matrix percentiles. Append the results to the doc.
- Run with `PYTHONPATH=src .venv/bin/python research/<script>.py`.
- Don't run `wrangler deploy` by hand, and don't touch the production workflows.

## Team experience vs tournament results (2026-12-15, private/research/tourney_exp, gitignored)
- Data: Sports-Reference team season pages for all 949 tournament teams 2012-2026. Class FR=0..SR=3, weighted by conference-game minutes (all pre-tournament, no leakage). Also tested freshman minute share, senior minute share, and top-7 rotation class.
- Method: same as tourney_stats (leave-one-year-out log loss on top of KenPom net or the Covers line, 500 within-year permutations).
- Result: null. 0 of 36 tests reached p<0.05 (best p=0.13), and log loss got slightly worse in nearly every test. The more experienced team won 44% of 881 games (better KenPom won 72%). Experience correlates -0.15 with net within the field. Median champion was at the 37th experience percentile. Top-4 seeds by experience third: F4 16%/24%/16%. Not a model input; added to the Tournament Profiles doc.

## WAB as the lead December metric? (2026-12-15, research/blend_test.py, owner question)
- Same archived Decembers as docs/49 (seed-line error vs the real March S-curve, at-large misses). Current blend median(NET, BPI, KenPom, T-Rank, WAB) 1.456, 31 misses. WAB alone 2.184, 46 misses (worse all 4 seasons). WAB counted twice in the median 1.507, 32 misses (0/4 better). NET + WAB 1.993. Feb 2022: WAB alone 1.176 vs 0.971.
- WAB already carries the largest selection weight in v2.0 on Selection Sunday (rank-WAB coefficient -1.43). In December it is too noisy to lead. No change.

## Heavier WAB weight in the early board? (2026-12-24, research/wab_weight_test.py, owner question after comparing to another public projection)
- Outside rank = (1-a) x median(NET, BPI, KenPom, T-Rank) + a x WAB rank, same 0.8 blend, same archived Dec/Jan boards. Avg seed-line error / at-large misses over 2023-2026:
  current median-of-5 1.456/31; a=0% 1.493/33; 20% 1.529/32; 33% 1.610/35; 50% 1.713/35; 67% 1.831/38. Monotonic: more WAB is worse in Dec/Jan.
- Feb 2022 only (one season): heavier WAB slightly better (67%: 0.91/3 vs current 1.00/5). Hint that WAB matters more late; not evidence. Needs more archived February boards before any fade-in.
- No change.

## Nate Silver's tournament model vs KenPom (2026-12-17, private/research/silver, gitignored)
- Data: FiveThirtyEight's archived pre-tournament men's forecasts 2016-2019, 2021-2023 (Silver's model; free CSVs via the Internet Archive), first forecast date = Selection Sunday. KenPom-only odds = exact bracket simulation from pre-tournament KenPom net and tempo (p = Phi(margin/11)). Seed history = leave-one-year-out seed advancement rates 2012-2026. Market = Sports Odds History title odds at Round 1.
- Brier summed over teams, all rounds, per year: Silver 31.00, KenPom-only 30.86, seed 32.99. Log loss: Silver .2494, KenPom .2471. Silver beat KenPom-only in 2 of 7 tournaments. Silver slightly better in the round of 64 only.
- Champion: pre-tournament favorite won 1/7 for Silver (2018 Villanova), 1/7 for KenPom (2019 Virginia), 2/7 for the market. Average log-probability on the real champion: KenPom -2.34, Silver -2.40, market -2.51.
- In season: neither FiveThirtyEight nor Silver Bulletin published title odds before Selection Sunday; COOPER archive copies start March 2026, so no in-season test is possible. Market title favorite (2010-2026): Nov 1/16, Dec 1 1/14, Jan 1 2/16, Feb 1 1/16, Mar 1 5/16, Round 1 6/16.
- Silver Bulletin 2024-2026 forecasts are in the free part of the archived pages (Datawrapper charts), but the Internet Archive was partly offline on 2026-12-17; not yet scored.
