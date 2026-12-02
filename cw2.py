"""
F20SC CW2 - Chess data analytics.

Preprocessing:
    python cw2.py --raw-data=data/raw/small.pgn.zst --outfile=data/processed/games.csv

The analytics commands and the GUI (no arguments) are added by the rest of the group.
"""

import argparse
import sys

import zstandard

from src.preprocessing.processor import preprocess


def run_preprocessing(input_path, output_path):
    print(f"Preprocessing {input_path} ...")
    try:
        stats = preprocess(input_path, output_path)
    except (OSError, ValueError, zstandard.ZstdError) as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)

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


def main():
    parser = argparse.ArgumentParser(description="F20SC CW2 chess data analytics")
    parser.add_argument("--raw-data", help="input Lichess file (.pgn.zst)")
    parser.add_argument("--outfile", help="output CSV file")
    args = parser.parse_args()  # unknown arguments make argparse print an error and exit

    if args.raw_data and args.outfile:
        run_preprocessing(args.raw_data, args.outfile)
    elif args.raw_data or args.outfile:
        parser.error("--raw-data and --outfile must be used together")
    else:
        print("GUI not added yet.")


if __name__ == "__main__":
    main()
