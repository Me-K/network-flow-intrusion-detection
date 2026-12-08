"""
Flow extraction and labeling utilities for the challenge.
"""
from pathlib import Path
from typing import Iterable, List, Tuple

import numpy as np
import pandas as pd
from nfstream import NFStreamer


COLUMN_ALIASES = {
    "first_seen_ms": "first_timestamp_ms",
    "last_seen_ms": "last_timestamp_ms",
    "lab": "label",
}


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize column names to the expected schema."""
    df = df.rename(columns={k: v for k, v in COLUMN_ALIASES.items() if k in df.columns})
    expected = {
        "first_timestamp_ms",
        "last_timestamp_ms",
        "src_ip",
        "src_port",
        "dst_ip",
        "dst_port",
        "protocol",
    }
    missing = expected - set(df.columns)
    if missing:
        raise ValueError(f"Missing expected columns: {sorted(missing)}")
    return df


def merge_intervals(intervals: Iterable[Tuple[float, float]]) -> List[Tuple[float, float]]:
    merged: List[Tuple[float, float]] = []
    for start, end in sorted(intervals):
        if not merged or start > merged[-1][1]:
            merged.append((start, end))
        else:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    return merged


def label_by_intervals(flows: pd.DataFrame, gt_intervals: List[Tuple[float, float]]) -> pd.DataFrame:
    """Label flows as 1 if their interval overlaps any ground-truth interval, else 0."""
    flows = flows.copy()
    labels = np.zeros(len(flows), dtype=int)
    if gt_intervals:
        starts = np.array([s for s, _ in gt_intervals])
        ends = np.array([e for _, e in gt_intervals])
        flow_starts = flows["first_timestamp_ms"].astype(float).to_numpy()
        flow_ends = flows["last_timestamp_ms"].astype(float).to_numpy()
        idx = np.searchsorted(starts, flow_ends, side="right") - 1
        valid = idx >= 0
        overlap = valid & (ends[idx] >= flow_starts)
        labels[overlap] = 1
    flows["label"] = labels
    return flows


def extract_flows_from_pcap(pcap_path: Path) -> pd.DataFrame:
    """Convert a PCAP into bidirectional flow records using nfstream."""
    streamer = NFStreamer(source=str(pcap_path))
    rows = []
    for flow in streamer:
        rows.append(
            {
                "first_timestamp_ms": flow.bidirectional_first_seen_ms,
                "last_timestamp_ms": flow.bidirectional_last_seen_ms,
                "src_ip": flow.src_ip,
                "src_port": flow.src_port,
                "dst_ip": flow.dst_ip,
                "dst_port": flow.dst_port,
                "protocol": flow.protocol,
                # Enrich with additional traffic characteristics to aid classification.
                "bidirectional_packets": getattr(flow, "bidirectional_packets", None),
                "bidirectional_bytes": getattr(flow, "bidirectional_bytes", None),
                "src2dst_packets": getattr(flow, "src2dst_packets", None),
                "dst2src_packets": getattr(flow, "dst2src_packets", None),
                "src2dst_bytes": getattr(flow, "src2dst_bytes", None),
                "dst2src_bytes": getattr(flow, "dst2src_bytes", None),
                "bidirectional_mean_ps": getattr(flow, "bidirectional_mean_ps", None),
                "bidirectional_stddev_ps": getattr(flow, "bidirectional_stddev_ps", None),
                "bidirectional_min_ps": getattr(flow, "bidirectional_min_ps", None),
                "bidirectional_max_ps": getattr(flow, "bidirectional_max_ps", None),
                "bidirectional_mean_piat_ms": getattr(flow, "bidirectional_mean_piat_ms", None),
                "bidirectional_stddev_piat_ms": getattr(flow, "bidirectional_stddev_piat_ms", None),
            }
        )
    return pd.DataFrame(rows)


def build_labeled_flows(pcap_dir: Path, gt_path: Path, output: Path | None = None) -> pd.DataFrame:
    """Extract flows from pcaps and label them based on ground-truth time intervals."""
    pcap_files = sorted(pcap_dir.glob("*.pcap"))
    if not pcap_files:
        raise FileNotFoundError(f"No pcap files found in {pcap_dir}")

    gt_df = pd.read_csv(gt_path).rename(columns=COLUMN_ALIASES)
    intervals = merge_intervals(
        zip(gt_df["first_timestamp_ms"].astype(float), gt_df["last_timestamp_ms"].astype(float))
    )

    all_flows = []
    for pcap in pcap_files:
        print(f"Extracting flows from {pcap} ...")
        flows = extract_flows_from_pcap(pcap)
        if flows.empty:
            continue
        flows = normalize_columns(flows)
        flows = label_by_intervals(flows, intervals)
        all_flows.append(flows)

    if not all_flows:
        raise ValueError(f"No usable flows in the captures in {pcap_dir}")
    labeled = pd.concat(all_flows, ignore_index=True)
    if output:
        labeled.to_csv(output, index=False)
        print(f"Saved labeled flows to {output}")
    return labeled


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Extract and label flows from PCAPs.")
    parser.add_argument("--pcap-dir", type=Path, required=True, help="Directory containing training PCAPs.")
    parser.add_argument("--gt", type=Path, default=Path("TRAIN.gt"), help="Ground truth CSV.")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("TRAIN_flows.csv"),
        help="Output CSV for labeled flows.",
    )
    args = parser.parse_args()

    build_labeled_flows(args.pcap_dir, args.gt, args.output)


if __name__ == "__main__":
    main()
