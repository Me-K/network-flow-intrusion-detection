"""Generate benign captures and run the complete workflow without course data."""

import subprocess
import sys
from pathlib import Path

import pandas as pd
from scapy.all import Ether, IP, Raw, UDP, wrpcap

from enrich_flow_list import KEY_COLS

DEMO_DIR = Path(__file__).resolve().parents[1] / "out" / "demo"


def create_capture(path: Path, count: int, start: int) -> list[int]:
    packets = []
    sample_intervals = []
    for index in range(count):
        timestamp = start + 2 * index
        is_marked = index % 4 == 0
        packet = (
            Ether(src="02:00:00:00:00:01", dst="02:00:00:00:00:02")
            / IP(src="192.0.2.10", dst="198.51.100.10")
            / UDP(sport=12000 + index, dport=8001 if is_marked else 8000)
            / Raw(b"synthetic demo")
        )
        packet.time = timestamp
        packets.append(packet)
        if is_marked:
            sample_intervals.append(timestamp * 1000)
    wrpcap(str(path), packets)
    return sample_intervals


def run_script(name: str, *args: str) -> None:
    script = Path(__file__).resolve().with_name(name)
    subprocess.run([sys.executable, str(script), *args], cwd=DEMO_DIR, check=True)


def main() -> None:
    for folder in ("train", "test"):
        (DEMO_DIR / folder).mkdir(parents=True, exist_ok=True)

    intervals = create_capture(DEMO_DIR / "train" / "demo.pcap", 120, 1700000000)
    create_capture(DEMO_DIR / "test" / "demo.pcap", 24, 1700000600)
    pd.DataFrame({"first_timestamp_ms": intervals, "last_timestamp_ms": intervals}).to_csv(
        DEMO_DIR / "TRAIN.gt", index=False
    )

    run_script("flows_from_pcaps.py", "--pcap-dir", "train", "--gt", "TRAIN.gt", "--output", "train.csv")
    run_script("evaluate_models.py", "--train", "train.csv")
    run_script("extract_test_flows.py", "--pcap-dir", "test", "--output", "test.csv")

    pd.read_csv(DEMO_DIR / "test.csv")[KEY_COLS].to_csv(DEMO_DIR / "flow_list.csv", index=False)
    run_script("enrich_flow_list.py", "--flow-list", "flow_list.csv", "--test-flows", "test.csv",
               "--output", "flow_list_enriched.csv")
    run_script("train_and_predict.py", "--train-flows", "train.csv", "--flow-list", "flow_list_enriched.csv",
               "--model", "rf", "--output", "predictions.csv")
    run_script("format_checker.py", "predictions.csv", "--flow-list", "flow_list.csv")
    print(f"Demo results: {DEMO_DIR}")


if __name__ == "__main__":
    main()
