"""
Enrich FLOW_LIST_1.csv with features extracted from TEST pcaps (TEST_flows.csv).
Matches flows by timestamp, IPs, ports, and protocol.
"""
from pathlib import Path
import pandas as pd

KEY_COLS = [
    "first_timestamp_ms",
    "last_timestamp_ms",
    "src_ip",
    "src_port",
    "dst_ip",
    "dst_port",
    "protocol",
]


def normalize(df: pd.DataFrame) -> pd.DataFrame:
    return df.rename(columns={"first_seen_ms": "first_timestamp_ms", "last_seen_ms": "last_timestamp_ms", "lab": "label"})


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Enrich flow list with TEST flow features.")
    parser.add_argument("--flow-list", type=Path, default=Path("FLOW_LIST_1.csv"), help="Flow list to enrich.")
    parser.add_argument("--test-flows", type=Path, default=Path("TEST_flows.csv"), help="Extracted TEST flows with features.")
    parser.add_argument("--output", type=Path, default=Path("FLOW_LIST_1_enriched.csv"), help="Output enriched CSV.")
    args = parser.parse_args()

    flow_df = normalize(pd.read_csv(args.flow_list))
    test_df = normalize(pd.read_csv(args.test_flows))

    merged = flow_df.merge(
        test_df.drop_duplicates(subset=KEY_COLS),
        on=KEY_COLS,
        how="left",
        suffixes=("", "_test"),
        validate="many_to_one",
        indicator=True,
    )
    matched = merged.pop("_merge").eq("both").sum()
    merged.to_csv(args.output, index=False)
    print(f"Saved {len(merged)} flows to {args.output} ({matched} matched)")


if __name__ == "__main__":
    main()
