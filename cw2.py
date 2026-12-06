"""
F20SC CW2 - Chess data analytics.

Command line (coursework sections 2.1 - 2.3):
    python cw2.py --raw-data=in --outfile=out
    python cw2.py --datafile=filename --popular-openings --time-control=TC --min-rating=X --max-rating=Y
    python cw2.py --datafile=filename --top10 --time-control=TC

The GUI (no arguments) and player similarity are added by the rest of the group.
"""

import argparse
import sys

import matplotlib.pyplot as plt
import zstandard

from src.analytics.improvements import most_improved_players
from src.analytics.openings import opening_popularity, plot_opening_popularity
from src.preprocessing.processor import preprocess
from src.utils.data_loader import load_games
from src.utils.validators import TIME_CONTROLS

DEFAULT_DATA = "data/processed/games.csv"


def run_preprocessing(input_path, output_path):
    print(f"Preprocessing {input_path} ...")
    stats = preprocess(input_path, output_path)

    print(f"Games read:    {stats['games_read']}")
    print(f"Games written: {stats['games_written']}")
    print(f"Games skipped: {sum(stats['skipped'].values())}")
    for reason, count in stats["skipped"].items():
        print(f"    {reason}: {count}")
    print(f"Kept with missing post-game ratings: {stats['missing_post_ratings']}")
    print(f"Kept with unknown opening: {stats['unknown_openings']}")

    if stats["games_written"] == 0:
        print("Warning: no usable games found, the CSV only has the header row.")
    print(f"Saved to {output_path}")


def run_popular_openings(games, time_control, min_rating, max_rating, chart_path):
    table = opening_popularity(games, time_control, min_rating, max_rating)

    lowest = "any" if min_rating is None else min_rating
    highest = "any" if max_rating is None else max_rating
    description = f"{time_control or 'all time controls'}, game rating {lowest} to {highest}"
    print(f"Openings used in at least 1% of games ({description}):")
    if len(table) == 0:
        print("No games match these filters.")
        return
    print(table.to_string(index=False))

    plot_opening_popularity(table, f"Opening popularity ({description})")
    if chart_path:
        plt.savefig(chart_path)
        print(f"Chart saved to {chart_path}")
    else:
        plt.show()  # opens a window with the bar chart


def run_top10(games, time_control):
    table = most_improved_players(games, time_control)
    print(f"Top 10 most improved players ({time_control}):")
    if len(table) == 0:
        print("No players found for this time control.")
        return
    print(table.to_string(index=False))


def build_parser():
    parser = argparse.ArgumentParser(description="F20SC CW2 chess data analytics")

    parser.add_argument("--raw-data", help="Lichess file (.pgn.zst) to preprocess")
    parser.add_argument("--outfile", help="where to save the preprocessed data (CSV)")

    parser.add_argument("--datafile", default=DEFAULT_DATA,
                        help=f"preprocessed data used by the analysis (default: {DEFAULT_DATA})")
    parser.add_argument("--popular-openings", action="store_true",
                        help="bar chart of openings used in at least 1%% of games")
    parser.add_argument("--top10", action="store_true", help="top 10 most improved players")
    parser.add_argument("--time-control", choices=TIME_CONTROLS,
                        help="bullet, blitz or rapid (optional for --popular-openings: all if left out)")
    parser.add_argument("--min-rating", type=int, help="lowest game rating for --popular-openings")
    parser.add_argument("--max-rating", type=int, help="highest game rating for --popular-openings")
    parser.add_argument("--chart", help="save the --popular-openings chart to this image file "
                                        "instead of showing it, e.g. openings.png")
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()  # unknown arguments make argparse print an error and exit

    preprocessing = args.raw_data or args.outfile
    analysis = args.popular_openings or args.top10

    if not preprocessing and not analysis:
        print("GUI not added yet.")
        return
    if preprocessing and not (args.raw_data and args.outfile):
        parser.error("--raw-data and --outfile must be used together")
    if args.top10 and args.time_control is None:
        parser.error("--top10 needs --time-control=bullet, blitz or rapid")
    if not args.popular_openings:
        for name, value in [("--min-rating", args.min_rating), ("--max-rating", args.max_rating),
                            ("--chart", args.chart)]:
            if value is not None:
                parser.error(f"{name} can only be used with --popular-openings")

    try:
        if preprocessing:
            run_preprocessing(args.raw_data, args.outfile)
        if analysis:
            games = load_games(args.datafile)
            if args.popular_openings:
                run_popular_openings(games, args.time_control, args.min_rating, args.max_rating, args.chart)
            if args.top10:
                run_top10(games, args.time_control)
    except (OSError, ValueError, zstandard.ZstdError) as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
