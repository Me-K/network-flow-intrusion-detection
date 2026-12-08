import argparse
from pathlib import Path

import pandas as pd

from flows_from_pcaps import extract_flows_from_pcap


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract unlabeled flows from PCAP files.")
    parser.add_argument("--pcap-dir", type=Path, default=Path("TEST/TEST"))
    parser.add_argument("--output", type=Path, default=Path("TEST_flows.csv"))
    args = parser.parse_args()
    captures = sorted(args.pcap_dir.glob("*.pcap"))
    if not captures:
        parser.error(f"No PCAP files found in {args.pcap_dir}")

    frames = []
    for pcap in captures:
        print(f"Extracting {pcap} ...", flush=True)
        frames.append(extract_flows_from_pcap(pcap))

    out_df = pd.concat(frames, ignore_index=True)
    if out_df.empty:
        parser.error("The PCAP files contained no usable flows")
    out_df.to_csv(args.output, index=False)
    print(f"Saved {len(out_df)} TEST flows to {args.output}")


if __name__ == "__main__":
    main()
