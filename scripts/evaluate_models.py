"""
Evaluate multiple classifiers on a labeled flow dataset and report common metrics.
"""
import argparse
import ipaddress
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier

from flows_from_pcaps import normalize_columns


def ip_to_int(value: str) -> int:
    return int(ipaddress.ip_address(value))


def build_features(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
    df = df.copy()
    df["duration_ms"] = df["last_timestamp_ms"] - df["first_timestamp_ms"]
    for col in ["src_ip", "dst_ip"]:
        df[f"{col}_int"] = df[col].apply(ip_to_int)
    feature_cols = [
        "first_timestamp_ms",
        "last_timestamp_ms",
        "duration_ms",
        "src_port",
        "dst_port",
        "protocol",
        "src_ip_int",
        "dst_ip_int",
    ]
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


def evaluate_model(model_name: str, df: pd.DataFrame, test_size: float, seed: int) -> Dict[str, float]:
    df, feature_cols = build_features(df)
    X = df[feature_cols]
    y = df["label"].astype(int)
    X_train, X_val, y_train, y_val = train_test_split(X, y, test_size=test_size, stratify=y, random_state=seed)

    model = build_model(model_name, y_train, len(y_train))
    model.fit(X_train, y_train)

    proba = model.predict_proba(X_val)
    clf = model.named_steps.get("clf", None)
    classes = getattr(clf, "classes_", None)
    if proba.shape[1] == 1 and classes is not None:
        class_value = int(classes[0])
        preds = np.full(len(y_val), class_value, dtype=int)
        proba_1 = np.ones(len(y_val)) if class_value == 1 else np.zeros(len(y_val))
    else:
        proba_1 = proba[:, 1]
        preds = (proba_1 >= 0.5).astype(int)

    metrics = {
        "accuracy": accuracy_score(y_val, preds),
        "precision": precision_score(y_val, preds, zero_division=0),
        "recall": recall_score(y_val, preds, zero_division=0),
        "f1": f1_score(y_val, preds, zero_division=0),
    }
    if len(np.unique(y_val)) > 1:
        metrics["roc_auc"] = roc_auc_score(y_val, proba_1)
    else:
        metrics["roc_auc"] = float("nan")
    metrics["model"] = model_name
    return metrics


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate classifiers on labeled flow data.")
    parser.add_argument("--train", type=Path, default=Path("data/TRAIN_flows.csv"), help="Labeled flow CSV.")
    parser.add_argument("--test-size", type=float, default=0.2, help="Validation split fraction.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for split.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    df = pd.read_csv(args.train)
    df = normalize_columns(df)

    models = ["knn", "nb", "rf", "mlp"]
    results = []
    for name in models:
        print(f"Evaluating {name} ...")
        results.append(evaluate_model(name, df, args.test_size, args.seed))

    out_df = pd.DataFrame(results)[["model", "accuracy", "precision", "recall", "f1", "roc_auc"]]
    print("\nValidation metrics:")
    print(out_df.to_string(index=False, float_format=lambda v: f"{v:.4f}" if pd.notna(v) else "nan"))


if __name__ == "__main__":
    main()
