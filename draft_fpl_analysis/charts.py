"""Chart rendering. Writes PNG files, returns their paths.

Kept apart from `analysis` (which stays pure) and `report` (which only
returns strings), because drawing is the one part of the pipeline that
has to touch the disk.

The backend is forced to Agg before pyplot is imported so this works
headless -- under cron, over ssh, anywhere without a display.
"""
from collections import defaultdict

import matplotlib

matplotlib.use('Agg')

import matplotlib.pyplot as plt  # noqa: E402  (must follow the backend choice)
from matplotlib.ticker import MultipleLocator  # noqa: E402

from draft_fpl_analysis import analysis  # noqa: E402

TOTAL_GWS = 38
FIGSIZE = (14, 8)
DPI = 140

# Eight managers, eight visually distinct hues. Okabe-Ito derived: chosen
# to stay distinguishable for the common forms of colour blindness, since
# a line chart with eight overlapping series has nothing but colour to
# separate them.
PALETTE = (
    '#0072b2', '#d55e00', '#009e73', '#cc79a7',
    '#e69f00', '#56b4e9', '#8c564b', '#525252',
)
MARKERS = ('o', 's', '^', 'D', 'v', 'P', 'X', '*')


def _style(entry_index):
    """Colour and marker for one manager, stable across both charts."""
    return {
        'color': PALETTE[entry_index % len(PALETTE)],
        'marker': MARKERS[entry_index % len(MARKERS)],
    }


def _label_endpoints(ax, season, endpoints):
    """Name each line at its final point, keeping tied managers readable.

    Managers level on points share a position under "1224" ranking, so
    their lines end on exactly the same coordinate. Labelling them
    independently overprints one name on the other, so tied managers get
    a single combined label instead.
    """
    tied = defaultdict(list)
    for gw, position, entry_id, colour in endpoints:
        tied[(gw, position)].append((entry_id, colour))

    for (gw, position), managers in tied.items():
        managers.sort(key=lambda m: season.name(m[0]))
        names = [season.name(entry_id) for entry_id, _ in managers]

        if len(managers) == 1:
            # The common case: one name, in that manager's own colour.
            ax.annotate(names[0], xy=(gw, position),
                        xytext=(8, 0), textcoords='offset points',
                        va='center', ha='left', fontsize=9.5,
                        color=managers[0][1], fontweight='bold', zorder=4)
            continue

        # Tied managers share the point. One neutral label listing both
        # avoids overprinting, and stays honest that the tie is shared:
        # colouring it after one of them would misattribute the position.
        ax.annotate(', '.join(names), xy=(gw, position),
                    xytext=(8, 0), textcoords='offset points',
                    va='center', ha='left', fontsize=9.5,
                    color='#333333', fontweight='bold', zorder=4)


def position_chart(season, path, table_fn=analysis.h2h_table, title=None):
    """Draw manager positions across the season and save it to `path`.

    The x-axis always spans the full 38 gameweeks even though only a few
    have been played -- the empty stretch is the season still to come.
    Lines simply stop after the last settled gameweek rather than being
    extended, so the chart never implies data that does not exist.
    """
    history = analysis.position_history(season, table_fn)
    played = season.played_gws
    num_teams = season.num_teams

    fig, ax = plt.subplots(figsize=FIGSIZE, dpi=DPI)

    last_gw = played[-1] if played else 0

    endpoints = []
    for index, entry_id in enumerate(season.entry_ids):
        by_gw = history[entry_id]
        gws = [gw for gw in played if gw in by_gw]
        positions = [by_gw[gw] for gw in gws]
        if not gws:
            continue
        style = _style(index)
        ax.plot(gws, positions,
                linewidth=2.6, markersize=8, markeredgecolor='white',
                markeredgewidth=1.2, label=season.name(entry_id),
                zorder=3, **style)
        endpoints.append((gws[-1], positions[-1], entry_id, style['color']))

    _label_endpoints(ax, season, endpoints)

    # Position 1 at the top: a league table reads downwards.
    ax.set_ylim(num_teams + 0.5, 0.5)
    ax.set_yticks(range(1, num_teams + 1))
    ax.set_ylabel('Pozicija', fontsize=12, labelpad=10)

    ax.set_xlim(0.5, TOTAL_GWS + 0.5)
    ax.xaxis.set_major_locator(MultipleLocator(1))
    ax.tick_params(axis='x', labelsize=8)
    ax.tick_params(axis='y', labelsize=11)
    ax.set_xlabel('Gameweek', fontsize=12, labelpad=10)

    # Horizontal rules per position, drawn explicitly rather than via
    # grid(): one line per league position reads as table rows, which is
    # what the y-axis actually is.
    for position in range(1, num_teams + 1):
        ax.axhline(position, color='#c8c8c8', linewidth=0.7,
                   alpha=0.5, zorder=0)
    ax.grid(True, which='major', axis='x',
            linestyle='-', linewidth=0.6, alpha=0.2, zorder=0)
    ax.set_axisbelow(True)
    for spine in ('top', 'right', 'left'):
        ax.spines[spine].set_visible(False)

    # Mark where the played season currently ends.
    if last_gw and last_gw < TOTAL_GWS:
        ax.axvline(last_gw + 0.5, color='#999999', linewidth=1.0,
                   linestyle='--', alpha=0.7, zorder=1)
        ax.text(last_gw + 0.9, 0.35, 'odigrano → predstoji',
                fontsize=8.5, color='#777777', va='bottom', ha='left')

    if title:
        ax.set_title(title, fontsize=15, pad=16, fontweight='bold')

    fig.tight_layout()
    fig.savefig(path, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    return path


def h2h_position_chart(season, path):
    return position_chart(
        season, path, analysis.h2h_table,
        title='Kretanje na tabeli kroz gameweekove (head-to-head)',
    )


def classic_position_chart(season, path):
    return position_chart(
        season, path, analysis.classic_table,
        title='Kretanje na tabeli kroz gameweekove (klasicno bodovanje)',
    )
