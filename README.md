# Draft FPL Analysis

Stats and Markdown reports for our 8-manager Draft Fantasy Premier League
(league `958`), published to a Mataroa blog.

## Usage

```bash
pip install -e .

dfpl --fetch      # refresh all cached data from the API (slow, ~700 requests)
dfpl              # build the report from cache -> reports/2627/gwNN.md
dfpl --stdout     # print the report instead of writing it

dfpl --no-charts  # skip the position charts
dfpl --post           # send to the blog as a DRAFT (nothing goes live)
dfpl --post --publish # publish it live

dfpl --check              # has the gameweek settled? (one ~150 byte request)
dfpl --fetch --if-settled # fetch only if it has
```

`--check` and `--if-settled` exit `1` when the gameweek has not settled
and `0` when it has, so they compose in a shell:

```bash
dfpl --fetch --if-settled && dfpl --post
```

That costs one small request when there is nothing to do, instead of
~700.

**Network access happens only under `--fetch` and `--post`.** A plain
`dfpl` run is entirely offline, so reports are fast and reproducible.

Typical weekly flow, once the gameweek has settled:

```bash
dfpl --fetch && dfpl --post
```

## Layout

| Module | Responsibility |
|---|---|
| `api.py` | Draft FPL HTTP requests. |
| `fileops.py` | Reading and writing the season cache. |
| `data.py` | The `Season` object: everything assembled from cache. |
| `analysis.py` | Pure stat functions — `Season` in, data out. |
| `report.py` | Markdown rendering. Returns strings, never prints. |
| `charts.py` | Position charts. Writes PNGs, returns their paths. |
| `publish.py` | Mataroa blog client. |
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

Team names and entry IDs both change between seasons; regenerating avoids
the stale-mapping class of bug entirely.

### Roster positions are post-substitution

`/entry/{id}/event/{gw}` returns the lineup *after* automatic
substitutions. A subbed-in player already occupies a starting slot
(0–10), and the player they replaced has been moved to the bench
(11–14). So:

- slots 0–10 are the points that counted
- slots 11–14 are points genuinely left unused on the bench
- `substitution_benefits` is a *counterfactual* — what the auto-sub
  rescued versus leaving the absent player in

### Wait for settlement

Automatic substitutions run only when the API marks a gameweek
`finished`. Before that, a non-playing starter scores 0 instead of being
replaced by their bench player, so the totals are **wrong, not merely
provisional**. Unsettled gameweeks are excluded from every stat, and
`dfpl` prints a note when it finds one.

To check settlement cheaply, `GET /api/game` returns about 150 bytes:

```json
{"current_event": 1, "current_event_finished": false,
 "next_event": 2, "waivers_processed": false}
```

`current_event_finished` is the authoritative flag. This is what
`--check` and `--if-settled` use — no league ID, no auth, and 225x
smaller than `/league/958/details`.

## Ranking

All ranked tables use standard competition ranking ("1224"): tied rows
share the lower rank and the next distinct value skips ahead. A "top 5"
means everyone ranked 5th or better, which may be more than five rows.

## Publishing

Credentials live in `mataroa.env` (gitignored — never commit it):

```
export MATAROA_API_ENDPOINT=https://mataroa.blog/api/
export MATAROA_API_KEY=...
```

Environment variables override the file if both are set.

Posts are titled `GW<NN> analiza` (zero-padded). Re-running `--post` for
the same gameweek **updates the existing post** rather than creating a
duplicate, matched by exact title.

`--post` alone creates a **draft**: Mataroa treats a post without
`published_at` as unpublished, so nothing goes live until you add
`--publish`. Posting is refused outright when no gameweek has settled, so
an empty report can never reach the blog.

## Tests

```bash
pytest draft_fpl_analysis/tests/
```

Tests run against synthetic fixtures, never the live cache or network, so
they stay valid across seasons and refetches.

## Running on a schedule

`run-weekly.sh` fetches and posts once, when a gameweek settles. It is
safe to run every 10 minutes: `--if-settled` costs one ~150 byte request
and exits immediately unless there is a newly settled gameweek, so there
is no cost between runs and no resident process.

Install with `crontab -e`:

```cron
*/10 * * * * /Users/serbia14/Documents/draft-fpl-analysis/run-weekly.sh >> /Users/serbia14/Documents/draft-fpl-analysis/cron.log 2>&1
```

Two guards make this idempotent, so it acts exactly once per gameweek:

1. **not settled** — skip (scores would be wrong)
2. **already cached** — skip (nothing new to report)

Without the second guard a loop would refetch and repost every 10
minutes forever once a gameweek settled.

The script posts a **draft**. Publishing stays manual — review the draft,
then run `dfpl --post --publish`. To publish automatically instead,
change `--post` to `--post --publish` in `run-weekly.sh`.

On macOS, cron needs Full Disk Access for `/usr/sbin/cron` under System
Settings → Privacy & Security if the job cannot read the project
directory. Check `cron.log` if a run seems to have done nothing.

## Charts

A plain `dfpl` run writes two PNGs next to the report and links them
from the Markdown:

```
reports/2627/
  gw02.md
  gw02-h2h.png       # league position by gameweek, head-to-head
  gw02-classic.png   # the same, under imaginary classic scoring
```

Both span the full 38 gameweeks; each manager's line stops after the
last settled gameweek rather than being extended, and a dashed rule
marks the boundary. Managers level on points share a position
("1224" ranking) and are labelled together.

`--stdout` and `--no-charts` skip drawing them.

**Mataroa's API has no image endpoint** (posts, pages and comments
only), so `--post` deliberately sends the report *without* the image
links — a relative link would render as a broken image on the blog.
Upload the two PNGs through the Mataroa web UI if you want them in the
published post.

## Live scoreboard

`draft_fpl_live/` is a separate web app: a phone-first page with the
current gameweek's four matchups, scored live with projected auto-subs.
It shares no code with `dfpl`. The design is in
`docs/superpowers/specs/2026-10-19-live-scoreboard-design.md`.

```bash
pip install -e '.[live]'
dfpl-live                                    # http://localhost:8080 ($PORT, $HOST)
uvicorn draft_fpl_live.app:app --reload      # development, auto-reload
pytest draft_fpl_live/                       # offline, captured GW1-7 data
```

Deploy on Fly.io from the dashboard: launch from the GitHub repo. Fly
picks up the `Dockerfile` and `fly.toml` in the root, and the image runs
`dfpl-live` on port 8080.

It is **network-first**, unlike `dfpl`. A background poller fetches
`/api/game` and `/api/event/{gw}/live` (every 180s during matches), and
squads once per gameweek. It never shows the league endpoint's
current-GW points, because those are edge-cached for 48 hours and lag
behind.

Keep Fly at **one machine**. Each machine runs its own poller.

`python -m draft_fpl_live.tests.capture 1 2 3` re-captures test
fixtures from the live API.
