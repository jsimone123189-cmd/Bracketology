# 48. KenPom title contenders and matchup odds (research view)

**Owner, 2026-12-13**, after kenpom.com answered our requests with 403: "My rules don't say that. By all means, go ahead."
So KenPom ratings are read from the Internet Archive's copies of kenpom.com's public front page. We never ask the archive
to make a copy and never use the owner's login. A copy more than 3 days old is labelled stale.

## Champion study (research/kenpom/champions.json)
27 of the last 28 champions (1998 Kentucky has no archived page). Mid-December ranks for 21 seasons, final ranks for 27;
offense/defense ranks only from 2003 (final) and 2007 (December). Ranks are as KenPom showed them on the capture date;
KenPom has since recomputed old seasons, so today's site can differ by a few places. Final pages include tournament games.

- December: median net rank 3; 17 of 21 top 10; worst 2011 UConn (29). 12 of 18 top 20 in both offense and defense.
  6 of 18 were 14th or worse on defense (worst 52nd).
- Final: every champion top 10 net; 21 of 23 top 20 in both (Baylor 2021 D 22, UConn 2014 O 39).

## Contender screen (`python -m bracketology.contenders`)
Compares every team with past champions at the same point (December copies through January, final ratings from February).
"Title profile": net, offense and defense ranks all as good as 3 in 4 champions had. "Long shot": inside any champion's range.
Thresholds come straight from the champion data; nothing was tuned.

## Matchups (`python -m bracketology.contenders TeamA TeamB`)
KenPom's method: margin = net gap x average tempo / 100, win chance from an 11-point normal spread. **Not yet checked on past
tournaments here.** Before March it gets a backtest on archived pre-tournament ratings vs. real results; no accuracy claim before that.

Not a model input. Not in the daily workflow until the owner approves.
