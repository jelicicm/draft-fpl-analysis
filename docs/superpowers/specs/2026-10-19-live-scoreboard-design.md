# Live scoreboard: design

**Date:** 2026-10-19
**Status:** approved in conversation, ready to implement

## Purpose

A web page for the managers of a Draft FPL league, to follow the
gameweek live on their phones. It replaces the official app, whose
league totals are edge-cached for up to 48 hours. Success means opening
it during a Saturday 15:00 kickoff and trusting it more than the
official app.

## What the user asked for

- All 4 H2H matchups of the gameweek with live scores.
- A per-player breakdown of points ("Minutes 2, Goal 5, Bonus 2").
- Players whose match is in progress marked specially.
- Auto-subs that respect the formation rules, with clear notes when the
  score depends on a projected sub that could still change.
- Python backend, server-rendered frontend that auto-refreshes, hosted
  on Fly.io.
- Phone first. Anyone with the URL can view it; there is no login.
- Browse earlier gameweeks.
- Extras: a live league table, a strip of real PL fixtures, and a
  "still to play" count per team.

## Data sources (all unauthenticated, draft.premierleague.com/api)

| Endpoint | Used for | Edge cache | When fetched |
|---|---|---|---|
| `game` | current GW, finished flag | short | every poll |
| `event/{gw}/live` | every player's stats + `explain`, fixtures with per-fixture BPS | 300s | every poll |
| `bootstrap-static` | names, positions, teams, formation limits (`settings.squad`) | long | once per GW |
| `league/{id}/details` | league entries, H2H matches, past results | 48h | once per GW |
| `entry/{id}/event/{gw}` | 15-man squad in bench order | — | once per GW (squads lock at the deadline) |

After the first fetch of a gameweek, a poll costs 2 small requests
(`game` + `live`). The league endpoint's `*_points` for the current GW
are never displayed, because they go stale.

## Architecture (approach B: background poller)

New package `draft_fpl_live/` next to `draft_fpl_analysis/`, in the
same repo. The two packages share no code. The prototype
`draft_fpl_analysis/live.py` is deleted.

```
fetch.py    HTTP. One function per endpoint. No logic.
scoring.py  Pure functions: raw API dicts in, Scoreboard dataclass out.
poller.py   asyncio background task. Builds a Scoreboard, swaps it into State.
app.py      FastAPI routes + Jinja rendering.
templates/  base.html (page shell), board.html (htmx partial).
static/     style.css, app.js (keeps <details> open across refreshes).
```

### Poll cadence

`poller.next_interval(fixtures, now)` looks at this GW's fixtures and
next GW's (from `bootstrap-static` → `fixtures`). It polls every
**180s** in any of these cases:
- a fixture is in play;
- the 2-hour bonus window after a match is still open. The window ends
  at kickoff + 115 min + 2 h;
- a kickoff is 5 min away or less, or is late to start.

Otherwise it **sleeps until 5 min before the next kickoff, capped at
6 h**. The cap bounds how late we notice the gameweek being processed,
or a kickoff moved earlier. The bootstrap is re-fetched when older
than 6 h, so moved kickoff times are picked up. A fixture with no
kickoff time (postponed) is ignored. A failed poll retries after 180s.

The fixture's own `minutes` field stays 0 during play, so the live
minute shown is the most minutes any player has in that fixture.

The browser re-fetches `/partial/board` every 60s. That only reads
server memory.

### State

- `State.current`: the latest `Scoreboard` for the current gameweek,
  plus `updated_at`.
- `State.past[gw]`: computed on first request and kept permanently,
  because past gameweeks never change.
- League and squads are cached per (`current_event`, deadline passed,
  `current_event_finished`). The deadline is `bootstrap.events.data[gw].deadline_time`.
  Squads fetched before the deadline, if `current_event` moves on early,
  are fetched again on the first poll after it. In practice that is the
  wake-up 5 min before the first kickoff.

## Scoring rules

### Player state (per player, across all of their fixtures this GW)

| State | Condition |
|---|---|
| `live` | at least one fixture started and not `finished_provisional` |
| `played` | not live, minutes > 0 |
| `waiting` | 0 minutes, at least one fixture not yet started |
| `out` | 0 minutes, every fixture `finished_provisional`, or no fixture at all |

A `live` player with 0 minutes, such as an unused sub mid-match, is not
`out`: he can still come on.

### Points

- Base: `stats.total_points` from the live feed.
- Breakdown: `explain`, flattened per fixture into (label, points) rows.
- **Provisional bonus:** if a started fixture has an empty `bonus` stat
  list, award bonus from that fixture's `bps`. The top score gets 3,
  then 2, then 1. Tied players share the higher award, and the next
  award is skipped (3,3,1 / 3,2,2 / 3,3,3). It appears as a separate
  breakdown row tagged *provisional*.

### Auto-subs (current gameweek only, unless it is finished)

1. Go through starters in squad order (1→11). Only `out` starters are
   replaced.
2. Go through the bench in order (12→15). Pick the first bench player
   who is `played` or `live`, who has not been used yet, and whose swap
   keeps every position within `settings.squad` min/max. GK limits of
   1–1 mean a keeper can only be replaced by a keeper.
3. A `waiting` bench player is skipped for now ("best-known so far").
4. If nobody qualifies, the starter stays and scores 0.

**Locked vs may change.** A sub is **locked** when nothing still to play
can change it. That means no bench player ahead of the chosen one is
`waiting`, and no starter before the replaced one is `waiting`. Any
such player is listed as a *blocker*, and the sub is **may change**.

The loop order (starters outer, bench inner) is checked against the
game's real subs for GW1–6 (see Testing). If the real game turns out to
use bench outer, starters inner, this section changes.

### Final gameweeks

When `gw < current_event`, or the current GW is finished, the squads
from the API are already post-sub. They are shown as-is, and the API's
`subs` list is labelled *official*. No projection runs.

### Team display

- `score`: the projected XI's points.
- `score_without_unsure`: `score` minus the net contribution of
  *may change* subs. It is shown as "41 w/o" only when it differs.
- `playing`: players in the projected XI whose match is in play;
  `to_play`: those whose match hasn't kicked off. Shown as
  "3 playing · 1 to play".
- **Possible subs:** a player whose match is live but who is on 0′ is
  probably on the real bench. The projection is re-run with every such
  player treated as `out`. Any new subs are shown as blue *possible*
  notes ("? Le Fée in for Sávio if Sávio doesn't come on: 25 pts"). The
  resulting score is shown in brackets next to the main score, "21 (25)",
  when it differs. The main score and the table don't use it.

### Live league table

H2H points (3/1/0) are computed from the league's matches for every
event before the current one, plus the current GW's live results. The
tiebreak is total points scored. The table shows ▲/▼ against the table
before this gameweek.

## UI (layout A, one scroll)

1. Header: `◀ GW6 · GW7 · LIVE · GW8 ▶`, plus "updated HH:MM", which
   turns amber if the data is more than 10 minutes old while matches are
   in play.
2. Fixture strip, scrolling sideways: in-play first (green border, live
   minute), then upcoming (kickoff time in `DFPL_TIMEZONE`), then
   finished (FT).
3. Four matchup cards (`<details>`).
   - Collapsed: both team names, scores, "N to play", sub badges.
   - Expanded: two columns, one per team. Each row has the name, points
     and a meta line (POS · opponent · minutes or "yet to play").
     Starters come first, then subbed-out starters struck through, then
     the bench.
   - Each player row is its own `<details>` that opens the points
     breakdown.
   - Sub notes under the columns: green ✓ for locked, amber ⚠ with
     blockers named for may change.
4. Live league table.

Markers: ● green = in play · grey = yet to play · green ✓ = locked sub ·
amber ⚠ = may change · strikethrough = subbed out · *prov.* tag =
provisional bonus.

Refresh: htmx `hx-get="/partial/board" hx-trigger="every 60s"`.
`app.js` records the open `<details>` ids before the swap and reopens
them afterwards.

Routes: `/` (current GW), `/gw/{n}` (any GW ≤ current),
`/partial/board?gw=n`, `/healthz`.

## Error handling

| Situation | Behaviour |
|---|---|
| API error, timeout or bad JSON | Keep the last good scoreboard, log it, retry next cycle |
| Exception while building the scoreboard | Caught per cycle; the poller never dies |
| No data yet | Page shows "Waiting for FPL data…" |
| `current_event` changes, the deadline passes, or the GW is processed | Refetch league and squads |
| `/gw/{n}` beyond the current GW or below 1 | 404 |

## Hosting

Docker image (`python:3.12-slim`), uvicorn on port 8080. `fly.toml`
with one always-on machine (`auto_stop_machines = "off"`,
`min_machines_running = 1`). Each machine runs its own poller, so there
must only ever be one. Deploying is a manual `fly deploy` by the owner.

## Testing

1. **Snapshot tests:** the real GW7 data captured on 2026-10-19, saved
   in `draft_fpl_live/tests/fixtures/`. Expected: Echo Athletic 50, with a
   locked Isak-for-Lewis-Skelly sub. The other matchups score their
   starting XI.
2. **Historical check:** for GW1–6, rebuild each squad's pre-sub order
   by swapping the API `subs` back. Run the auto-sub function and
   compare with the real subs. That covers 48 team-gameweeks.
3. **Constructed cases:** keeper only for keeper, formation max
   enforced, blockers listed, a player with two fixtures, ties in
   provisional bonus.
4. **App smoke test:** TestClient renders `/` and `/partial/board` from
   a State preloaded with the snapshot.

## Out of scope (v1)

Notifications, login, multiple leagues, player price/ownership data,
and historical charts. The existing `dfpl` report pipeline is
unchanged.
