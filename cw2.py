"""
F20SC CW2 - Chess data analytics.

Preprocessing usage:
    python cw2.py --raw-data=data/raw/small.pgn.zst --outfile=data/processed/games.csv

Only the preprocessing command is implemented here so far. The analytics
commands and the GUI (started by running `python cw2.py` with no arguments)
are added by the other group members.
"""

import argparse
import sys

from src.preprocessing.processor import PreprocessingError, format_statistics, preprocess


def build_argument_parser():
    """Create the command-line parser. argparse rejects unknown arguments itself."""
    parser = argparse.ArgumentParser(description="F20SC CW2 chess data analytics")
    parser.add_argument("--raw-data", help="input Lichess games file (.pgn.zst)")
    parser.add_argument("--outfile", help="output CSV file for the processed games")
    return parser


def print_progress(games_read):
    # Progress goes to stderr so it does not mix with normal output.
    print(f"  ... {games_read:,} games read", file=sys.stderr)


def run_preprocessing(raw_data_path, output_path):
    """Run preprocessing and print a summary. Returns the process exit code."""
    print(f"Preprocessing {raw_data_path} -> {output_path}")
    try:
        statistics = preprocess(raw_data_path, output_path, progress_callback=print_progress)
    except PreprocessingError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print(format_statistics(statistics))
    if statistics["games_written"] == 0:
        print("Warning: no usable games were found; the CSV only contains the header row.",
              file=sys.stderr)
    else:
        print(f"Processed data written to {output_path}")
    return 0


def main(argv=None):
    parser = build_argument_parser()
    args = parser.parse_args(argv)

    if args.raw_data is not None or args.outfile is not None:
        if args.raw_data is None or args.outfile is None:
            parser.error("--raw-data and --outfile must be used together")
        return run_preprocessing(args.raw_data, args.outfile)

    # No arguments: this is where the GUI will be started (teammates' part).
    print("The GUI has not been added yet. To preprocess data run:\n"
          "  python cw2.py --raw-data=<file.pgn.zst> --outfile=<file.csv>", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
