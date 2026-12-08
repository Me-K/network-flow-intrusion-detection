"""
Train a supervised model on labeled flows and generate a prediction CSV.
The model now trains on the flow duration (period) instead of separate start/end
timestamps. The output preserves the original FLOW_LIST_* columns, replacing the
label value with the model prediction and appending proba_1 (probability of class 1).
"""
import argparse
import ipaddress
from pathlib import Path
from typing import List, Tuple

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.impute import SimpleImputer
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier

from flows_from_pcaps import build_labeled_flows, normalize_columns


def ip_to_int(value: str) -> int:
    return int(ipaddress.ip_address(value))


def build_features(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
    df = df.copy()
    df["duration_ms"] = df["last_timestamp_ms"] - df["first_timestamp_ms"]
    # Drop explicit start/end times; we keep only the period for training.
    df = df.drop(columns=["first_timestamp_ms", "last_timestamp_ms"])
    for col in ["src_ip", "dst_ip"]:
        df[f"{col}_int"] = df[col].apply(ip_to_int)
    base_cols = [
        "duration_ms",
        "src_port",
        "dst_port",
        "protocol",
        "src_ip_int",
        "dst_ip_int",
    ]
    extra_cols = [
        "bidirectional_packets",
        "bidirectional_bytes",
        "src2dst_packets",
        "dst2src_packets",
        "src2dst_bytes",
        "dst2src_bytes",
        "bidirectional_mean_ps",
        "bidirectional_stddev_ps",
        "bidirectional_min_ps",
        "bidirectional_max_ps",
        "bidirectional_mean_piat_ms",
        "bidirectional_stddev_piat_ms",
    ]
    non_empty_extras = [c for c in extra_cols if c in df.columns and df[c].notna().any()]
    feature_cols = base_cols + non_empty_extras
    return df, feature_cols


def build_model(model_name: str, y: pd.Series, n_samples: int) -> Pipeline:
    if y.nunique() == 1:
        return Pipeline([
            ("prep", SimpleImputer(strategy="median")),
            ("clf", DummyClassifier(strategy="constant", constant=int(y.iloc[0]))),
        ])

    name = model_name.lower()
    if name == "knn":
        k = min(5, n_samples)
        clf = KNeighborsClassifier(n_neighbors=k, weights="distance", n_jobs=-1)
        prep = Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())])
        return Pipeline([("prep", prep), ("clf", clf)])
    if name == "nb":
        clf = GaussianNB()
        prep = SimpleImputer(strategy="median")
        return Pipeline([("prep", prep), ("clf", clf)])
    if name == "rf":
        clf = RandomForestClassifier(
            n_estimators=200,
            max_features="sqrt",
            n_jobs=-1,
            random_state=42,
        )
        prep = SimpleImputer(strategy="median")
        return Pipeline([("prep", prep), ("clf", clf)])
    if name == "mlp":
        clf = MLPClassifier(
            hidden_layer_sizes=(64,),
            max_iter=80,
            early_stopping=True,
            n_iter_no_change=5,
            random_state=42,
        )
        prep = Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())])
        return Pipeline([("prep", prep), ("clf", clf)])
    raise ValueError(f"Unsupported model '{model_name}'")


def load_flows(path: Path, expect_label: bool) -> pd.DataFrame:
    df = pd.read_csv(path)
    df = normalize_columns(df)
    if expect_label and "label" not in df.columns:
        raise ValueError("Training data must include a label column")
    return df


def train_model(train_df: pd.DataFrame, model_name: str) -> Tuple[Pipeline, List[str]]:
    train_df, feature_cols = build_features(train_df)
    X = train_df[feature_cols]
    y = train_df["label"].astype(int)
    model = build_model(model_name, y, len(train_df))
    model.fit(X, y)
    return model, feature_cols


def predict(model: Pipeline, feature_cols: List[str], df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
    df, _ = build_features(df)
    # Ensure all expected feature columns exist; add as NaN if missing.
    for col in feature_cols:
        if col not in df.columns:
            df[col] = np.nan
    X_test = df[feature_cols]
    proba = model.predict_proba(X_test)
    clf = model.named_steps.get("clf", None)
    classes = getattr(clf, "classes_", None)
    if proba.shape[1] == 1 and classes is not None:
        class_value = int(classes[0])
        labels = np.full(len(X_test), class_value, dtype=int)
        proba_1 = np.ones(len(X_test)) if class_value == 1 else np.zeros(len(X_test))
    else:
        proba_1 = proba[:, 1]
        labels = (proba_1 >= 0.5).astype(int)
    return labels, proba_1


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train and predict flow labels.")
    parser.add_argument("--train-flows", type=Path, help="Pre-built labeled training flows CSV.")
    parser.add_argument("--pcap-train-dir", type=Path, help="Directory with training PCAPs to build flows from.")
    parser.add_argument("--gt", type=Path, default=Path("TRAIN.gt"), help="Ground truth CSV for labeling pcaps.")
    parser.add_argument("--flow-list", type=Path, default=Path("FLOW_LIST_1.csv"), help="Flow CSV to label.")
    parser.add_argument(
        "--original-flow-list",
        type=Path,
        help="Optional path to the original (non-enriched) flow list; used to define output columns. Defaults to a non-enriched sibling of --flow-list when available.",
    )
    parser.add_argument(
        "--model",
        choices=["knn", "nb", "rf", "mlp", "all"],
        default="all",
        help="Classifier to use; 'all' runs knn, nb, rf, and mlp.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("predictions_knn.csv"),
        help="Output CSV with the original flow columns and label replaced by predictions. With --model all, writes predictions_<model>.csv files.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    original_flow_path = args.original_flow_list
    if original_flow_path is None and args.flow_list.name.endswith("_enriched.csv"):
        candidate = args.flow_list.with_name(args.flow_list.name.replace("_enriched", ""))
        if candidate.exists():
            original_flow_path = candidate
    if original_flow_path is None:
        original_flow_path = args.flow_list

    if args.train_flows:
        train_df = load_flows(args.train_flows, expect_label=True)
    elif args.pcap_train_dir:
        train_df = build_labeled_flows(args.pcap_train_dir, args.gt)
    else:
        raise ValueError("Provide either --train-flows or --pcap-train-dir")

    test_df = load_flows(args.flow_list, expect_label=False)
    models_to_run = ["knn", "nb", "rf", "mlp"] if args.model == "all" else [args.model]
    base_output = args.output
    base_suffix = base_output.suffix or ".csv"

    for model_name in models_to_run:
        model, feature_cols = train_model(train_df, model_name)
        labels, proba = predict(model, feature_cols, test_df)
        if args.model == "all":
            out_path = base_output.with_name(f"predictions_{model_name}{base_suffix}")
        else:
            out_path = base_output
        # Start from the original flow list to preserve columns/order, replace label with predictions, and append proba_1.
        output_df = pd.read_csv(original_flow_path).drop(columns="lab", errors="ignore")
        output_df["label"] = labels
        output_df["proba_1"] = proba
        output_df.to_csv(out_path, index=False, header=True, float_format="%.6f")
        print(f"Wrote predictions to {out_path}")


if __name__ == "__main__":
    main()
