# Backward-compatibility shim -- tests still import from here.
# Will be deleted once tests are updated (Task 6).
from draft_fpl_analysis.api import (
    fetch_bootstrap_data,
    fetch_player_data,
    fetch_player_performance,
    fetch_human_teams,
)
from draft_fpl_analysis.data import (
    player_data,
    human_teams,
    player_performances_in_gws,
    team_in_gw,
    printable_team,
    team_points_in_gw,
)
