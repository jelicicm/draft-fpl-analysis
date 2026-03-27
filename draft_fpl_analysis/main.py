from draft_fpl_analysis import analysis, fpldata, output

def main():
    from argparse import ArgumentParser

    parser = ArgumentParser(description="Draft FPL Analysis")
    parser.add_argument('-p', '--player', type=int, help='Player ID to analyze', required=False)
    parser.add_argument('-f', '--fetch', action='store_true', help='Fetch player data from API', required=False)
    args = parser.parse_args()

    if args.fetch:
        fpldata.fetch_player_data()
        fpldata.fetch_human_teams()
    
    player_info = fpldata.player_data()
    human_teams, subs = fpldata.human_teams()

    if args.player:
        print(args.player)

    gw_scores = analysis.gameweek_scores(human_teams, player_info)
    output.print_scores(gw_scores, to_show=10, message='Best gameweek scores (first 11 players):')

    output.print_min_scores(gw_scores, to_show=10, message='Worst non-zero gameweek scores (first 11 players):')

    sub_performances = analysis.gameweek_scores(human_teams, player_info, indices=(11, 15))
    output.print_scores(sub_performances, to_show=10, message='Best gameweek scores (Bench):')

    substitution_benefits_list = analysis.substitution_benefits(subs, player_info)
    output.print_substitution_benefits(substitution_benefits_list, to_show=10, message='Top substitution benefits:')

    total_points_by_position = analysis.points_by_position(human_teams, player_info)
    output.print_total_points_by_position(total_points_by_position, message='Total points by position:')

    avg_points_by_position = analysis.average_points_by_position(human_teams, player_info, indices=(0, 11))
    output.print_average_points_by_position(avg_points_by_position, message='Average points by position:')

    lowest_score_by_gw = analysis.lowest_score_by_gameweek(human_teams, player_info)
    output.print_lowest_score_by_gw(lowest_score_by_gw, message='Lowest score by Gameweek')


if __name__ == "__main__":
    main()

