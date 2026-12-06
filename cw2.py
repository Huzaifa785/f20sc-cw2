# F20SC CW2 - chess data analytics
#
#   python cw2.py                                     starts the gui
#   python cw2.py --raw-data=in --outfile=out
#   python cw2.py --datafile=file --popular-openings --time-control=TC --min-rating=X --max-rating=Y
#   python cw2.py --datafile=file --top10 --time-control=TC
#   python cw2.py --datafile=file --players-similar-to=name --time-formats
#   python cw2.py --datafile=file --players-similar-to=name --black-openings

import argparse
import sys

import matplotlib.pyplot as plt
import zstandard

from src.analytics.improvements import most_improved_players
from src.analytics.openings import opening_popularity, plot_opening_popularity
from src.analytics.similarity import METRICS, most_similar_players
from src.preprocessing.processor import preprocess, stats_summary
from src.utils.data_loader import load_games
from src.utils.validators import TIME_CONTROLS

DEFAULT_DATA = "data/processed/games.csv"


def print_table(title, table):
    print(title)
    print(table.to_string(index=False) if len(table) else "Nothing found.")


def run_popular_openings(games, time_control, min_rating, max_rating, chart_path):
    table = opening_popularity(games, time_control, min_rating, max_rating)
    lowest = "any" if min_rating is None else min_rating
    highest = "any" if max_rating is None else max_rating
    description = f"{time_control or 'all time controls'}, game rating {lowest} to {highest}"
    print_table(f"Openings used in at least 1% of games ({description}):", table)
    if len(table) == 0:
        return

    plot_opening_popularity(table, f"Opening popularity ({description})")
    if chart_path:
        plt.savefig(chart_path)
        print(f"Chart saved to {chart_path}")
    else:
        plt.show()


def build_parser():
    parser = argparse.ArgumentParser(description="F20SC CW2 chess data analytics")
    parser.add_argument("--raw-data", help="Lichess file (.pgn.zst) to preprocess")
    parser.add_argument("--outfile", help="where to save the preprocessed data (CSV)")
    parser.add_argument("--datafile", default=DEFAULT_DATA, help=f"preprocessed data (default: {DEFAULT_DATA})")
    parser.add_argument("--popular-openings", action="store_true", help="openings used in at least 1%% of games")
    parser.add_argument("--top10", action="store_true", help="top 10 most improved players")
    parser.add_argument("--time-control", choices=TIME_CONTROLS, help="bullet, blitz or rapid")
    parser.add_argument("--min-rating", type=int, help="lowest game rating for --popular-openings")
    parser.add_argument("--max-rating", type=int, help="highest game rating for --popular-openings")
    parser.add_argument("--players-similar-to", metavar="NAME", help="10 players most similar to NAME")
    parser.add_argument("--time-formats", action="store_true", help="compare by bullet/blitz/rapid percentages")
    parser.add_argument("--black-openings", action="store_true", help="compare by favourite opening as Black")
    parser.add_argument("--chart", help="save the --popular-openings chart to a file instead of showing it")
    return parser


def check_arguments(parser, args):
    # combinations argparse cannot check by itself
    preprocessing = args.raw_data or args.outfile
    similarity = args.players_similar_to is not None
    if not preprocessing and not (args.popular_openings or args.top10 or similarity):
        parser.error("nothing to do: give a task such as --popular-openings, --top10 or --players-similar-to")
    if preprocessing and not (args.raw_data and args.outfile):
        parser.error("--raw-data and --outfile must be used together")
    if args.top10 and args.time_control is None:
        parser.error("--top10 needs --time-control=bullet, blitz or rapid")
    if similarity and args.time_formats == args.black_openings:
        parser.error("--players-similar-to needs exactly one of --time-formats or --black-openings")
    if not similarity and (args.time_formats or args.black_openings):
        parser.error("--time-formats and --black-openings can only be used with --players-similar-to")
    if not args.popular_openings and (args.min_rating is not None or args.max_rating is not None or args.chart):
        parser.error("--min-rating, --max-rating and --chart can only be used with --popular-openings")


def main():
    if len(sys.argv) == 1:
        from src.gui.app import run_gui  # tkinter is only loaded when the gui is needed
        run_gui()
        return

    parser = build_parser()
    args = parser.parse_args()  # unknown arguments make argparse print an error and exit
    check_arguments(parser, args)

    try:
        if args.raw_data:
            print(f"Preprocessing {args.raw_data} ...")
            print(stats_summary(preprocess(args.raw_data, args.outfile)))
            print(f"Saved to {args.outfile}")
            if not (args.popular_openings or args.top10 or args.players_similar_to):
                return

        games = load_games(args.datafile)
        if args.popular_openings:
            run_popular_openings(games, args.time_control, args.min_rating, args.max_rating, args.chart)
        if args.top10:
            print_table(f"Top 10 most improved players ({args.time_control}):",
                        most_improved_players(games, args.time_control))
        if args.players_similar_to:
            metric = "time-formats" if args.time_formats else "black-openings"
            print_table(f"10 players most similar to {args.players_similar_to} ({metric}):",
                        most_similar_players(games, args.players_similar_to, METRICS[metric]))
    except (OSError, ValueError, zstandard.ZstdError) as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
