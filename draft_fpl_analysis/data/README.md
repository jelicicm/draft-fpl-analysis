# Draft FPL Analysis

Stats and Markdown reports for our 8-manager Draft Fantasy Premier League
(league `958`), written for publishing to a Mataroa blog.

## Usage

```bash
pip install -e .

dfpl --fetch      # refresh all cached data from the API (slow, ~700 requests)
dfpl              # build the report from cache -> reports/2627/gwNN.md
dfpl --stdout     # print the report instead of writing it
```

**All network access happens under `--fetch` and nowhere else.** A plain
`dfpl` run is entirely offline, so reports are fast and reproducible.
Typical weekly flow: `dfpl --fetch` once after the gameweek finishes,
then `dfpl` as often as you like.

## Layout

| Module | Responsibility |
|---|---|
| `api.py` | HTTP requests. The only module that touches the network. |
| `fileops.py` | Reading and writing the season cache. |
| `data.py` | The `Season` object: everything assembled from cache. |
| `analysis.py` | Pure stat functions — `Season` in, data out. |
| `report.py` | Markdown rendering. Returns strings, never prints. |
| `main.py` | CLI. |

## Data

Cache files are season-stamped under `draft_fpl_analysis/data/<season>/`,
so a refetch never overwrites a previous season. `2526/` holds last
season; `2627/` is current.

`managers.yml` is **generated** from the league API — do not hand-edit it.
It resolves the three competing identifiers the API uses:

| Identifier | Used by |
|---|---|
| `entry_id` | `/entry/{id}/event/{gw}` |
| `league_entry` | league matches and standings |
| `team_idx` | our roster array row |

Team names change between seasons; regenerating avoids the stale-mapping
class of bug entirely.

### Roster positions are post-substitution

`/entry/{id}/event/{gw}` returns the lineup *after* automatic
substitutions. A subbed-in player already occupies a starting slot
(0–10), and the player they replaced has been moved to the bench
(11–14). So:

- slots 0–10 are the points that counted
- slots 11–14 are points genuinely left unused on the bench
- `substitution_benefits` is a *counterfactual* — what the auto-sub
  rescued versus leaving the absent player in

## Tests

```bash
pytest draft_fpl_analysis/tests/
```

Tests run against synthetic fixtures in `conftest.py`, not the live
cache, so they stay valid across seasons and refetches.
