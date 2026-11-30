"""CLI entry point. Network access happens only under --fetch or --post."""
from argparse import ArgumentParser
from pathlib import Path

import draft_fpl_config as config
from draft_fpl_analysis import api, charts, data, fileops, publish, report


def _cached_current_gw():
    """Last settled gameweek already in the cache, or 0 if there is none."""
    try:
        return data.load().current_gw
    except (data.MissingCacheError, OSError, KeyError):
        return 0


def _write_charts(season, stem, enabled=True):
    """Draw the position charts beside the report, returning their names.

    Returns bare filenames, not paths: the Markdown links them relatively
    and the images sit in the same directory as the report. Nothing is
    drawn before a gameweek has settled -- an empty chart helps no one.
    """
    if not enabled or not season.current_gw:
        return {}

    directory = fileops.report_dir()
    names = {'h2h': f'{stem}-h2h.png', 'classic': f'{stem}-classic.png'}
    charts.h2h_position_chart(season, directory / names['h2h'])
    charts.classic_position_chart(season, directory / names['classic'])
    return names


def main():  # noqa: C901
    parser = ArgumentParser(description='Draft FPL analysis and report generation')
    parser.add_argument('-f', '--fetch', action='store_true',
                        help='refresh all cached data from the API (slow)')
    parser.add_argument('-o', '--output',
                        help='write the report to this filename instead of the default')
    parser.add_argument('--stdout', action='store_true',
                        help='print the report instead of writing it to a file')
    parser.add_argument('--post', action='store_true',
                        help='send the report to the blog as a draft')
    parser.add_argument('--publish', action='store_true',
                        help='with --post, publish the post live instead of drafting it')
    parser.add_argument('--no-charts', action='store_true',
                        help='skip generating the position charts')
    parser.add_argument('--check', action='store_true',
                        help='ask the API whether the current gameweek has settled, '
                             'then exit (one small request)')
    parser.add_argument('--if-settled', action='store_true',
                        help='with --fetch, skip the fetch unless the current '
                             'gameweek has settled and is not already cached')
    parser.add_argument('--gw', type=int,
                        help='build the report as it stood after this gameweek, '
                             'instead of the latest settled one (must already '
                             'be cached)')
    args = parser.parse_args()

    if args.publish and not args.post:
        parser.error('--publish only applies together with --post')

    if args.gw is not None and args.post:
        parser.error('--gw produces a historical report and cannot be combined '
                     'with --post')

    if args.check:
        status = api.fetch_game_status()
        state = 'settled' if status['finished'] else 'not settled yet'
        print(f"GW {status['current_gw']} is {state}.")
        if not status['finished']:
            print('Scores are incomplete until automatic substitutions run.')
        return 0 if status['finished'] else 1

    if args.fetch:
        if args.if_settled:
            status = api.fetch_game_status()
            if not status['finished']:
                print(f"GW {status['current_gw']} has not settled yet — "
                      f"skipping fetch.")
                return 1

        try:
            api.fetch_all()
        except config.ConfigError as exc:
            parser.error(str(exc))

    try:
        season = data.load()
    except data.MissingCacheError as exc:
        parser.error(str(exc))

    if args.gw is not None:
        if args.gw < 1 or args.gw > season.current_gw:
            parser.error(f'--gw {args.gw} is not cached yet; the latest '
                         f'settled gameweek is {season.current_gw}')
        season = season.as_of(args.gw)

    if season.unsettled_gws:
        pending = ', '.join(str(gw) for gw in season.unsettled_gws)
        print(f'Note: GW {pending} played but not yet settled by the API. '
              f'Automatic substitutions have not run, so those scores are '
              f'incomplete and are excluded from the report.')

    if args.stdout:
        # Nothing to link the images from, so skip drawing them.
        print(report.build(season))
    else:
        filename = args.output or f'gw{season.current_gw:02d}.md'
        chart_names = _write_charts(season, Path(filename).stem,
                                    enabled=not args.no_charts)
        markdown = report.build(season, charts=chart_names)
        path = fileops.write_report(markdown, filename)
        print(f'Report written to {path}')
        for name in chart_names.values():
            print(f'Chart written to {path.parent / name}')

    if args.post:
        if not season.current_gw:
            parser.error('Refusing to post: no gameweek has been settled yet, '
                         'so the report has no data.')
        try:
            result = publish.upsert_report(report.build(season), season.current_gw,
                                           publish=args.publish)
        except publish.PublishError as exc:
            parser.error(str(exc))

        state = 'published' if result['published'] else 'saved as a draft'
        print(f"Post {result['action']} and {state}: "
              f"{result['title']} -> {result['url']}")

    return 0


if __name__ == '__main__':
    raise SystemExit(main())
