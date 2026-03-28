from draft_fpl_analysis import api, data, analysis, output


def main():
    from argparse import ArgumentParser

    parser = ArgumentParser(description="Draft FPL Analysis")
    parser.add_argument('-p', '--player', type=int, help='Player ID to analyze', required=False)
    parser.add_argument('-f', '--fetch', action='store_true', help='Fetch player data from API', required=False)
    args = parser.parse_args()

    if args.fetch:
        api.fetch_player_data()
        api.fetch_human_teams()

    player_info = data.player_data()
    human_teams, subs = data.human_teams()

    if args.player:
        print(args.player)

    gw_scores = analysis.gameweek_scores(human_teams, player_info)
    output.print_ranked_scores(gw_scores, to_show=15, message='Najbolji broj poena po gw:')

    output.print_ranked_scores(gw_scores, to_show=15, message='Najgori broj poena po gw:', best=False)

    sub_performances = analysis.gameweek_scores(human_teams, player_info, indices=(11, 15))
    output.print_ranked_scores(sub_performances, to_show=15, message='Najvise poena ostavljeno na klupi:')

    substitution_benefits_list = analysis.substitution_benefits(subs, player_info)
    output.print_substitution_benefits(substitution_benefits_list, to_show=5, message='Najmanje poena pokupljeno s klupe:')

    total_substitution_benefits = analysis.total_substitution_benefits_by_team(subs, player_info)
    output.print_total_substitution_benefits(total_substitution_benefits, message='Ukupno poena pokupljeno s klupe:')

    total_points_by_position = analysis.points_by_position(human_teams, player_info)
    output.print_points_by_position(
        total_points_by_position,
        headers=['Team', 'GK', 'DEF', 'MID', 'FWD'],
        extract_fn=lambda v: v,
        message='Ukupno poena po liniji tima:')

    avg_points_by_position = analysis.average_points_by_position(human_teams, player_info, indices=(0, 11))
    output.print_points_by_position(
        avg_points_by_position,
        headers=['Team', 'GK Avg', 'DEF Avg', 'MID Avg', 'FWD Avg'],
        extract_fn=lambda v: v['average'],
        message='Prosecno poena po liniji tima:')

    lowest_score_by_gw = analysis.lowest_score_by_gameweek(human_teams, player_info)
    output.print_lowest_score_by_gw(lowest_score_by_gw, message='Najgori skor u svakom GW')

    score_stats = analysis.team_score_statistics(human_teams, player_info)
    output.print_score_stats(score_stats, message='Min/Max/Avg statistika poena po timu')


if __name__ == "__main__":
    main()
