"""Check prediction columns, values and alignment with the input flow list."""

import argparse
from pathlib import Path

import pandas as pd

from flows_from_pcaps import normalize_columns


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("predictions", type=Path)
    parser.add_argument("--flow-list", type=Path, help="Original input used to check row order.")
    args = parser.parse_args()

    predictions = pd.read_csv(args.predictions)
    if not {"label", "proba_1"}.issubset(predictions) or predictions.empty:
        parser.error("Expected a non-empty CSV with label and proba_1 columns.")
    if not predictions["label"].isin([0, 1]).all():
        parser.error("Labels must be 0 or 1.")
    if not pd.to_numeric(predictions["proba_1"], errors="coerce").between(0, 1).all():
        parser.error("Probabilities must be numbers between 0 and 1.")
    if args.flow_list:
        flow_list = normalize_columns(pd.read_csv(args.flow_list)).drop(columns=["label", "proba_1"], errors="ignore")
        result = normalize_columns(predictions)
        try:
            pd.testing.assert_frame_equal(result[flow_list.columns], flow_list, check_dtype=False)
        except (AssertionError, KeyError):
            parser.error("Original flow columns or their row order differ from the input.")
    print(f"Validated {len(predictions)} predictions.")


if __name__ == "__main__":
    main()
