"""Evaluate the baseline with a leakage-checked, stratified held-out split.

Examples:
    python train.py
    python train.py --csv data/my_training.csv
    python train.py --csv data/train.csv --test-csv data/test.csv
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import sklearn
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split

from moodmirror.nlp import LABELS, ROOT, build_pipeline, load_examples, normalize_text


def evaluate(training_csv: Path | None, test_csv: Path | None, output: Path) -> dict:
    texts, labels = load_examples(training_csv)
    if test_csv:
        train_x, train_y = texts, labels
        test_x, test_y = load_examples(test_csv)
        overlap = {normalize_text(text) for text in train_x} & {normalize_text(text) for text in test_x}
        if overlap:
            raise ValueError(f"Train/test leakage: {len(overlap)} normalized texts occur in both files.")
        split = "Explicit separate training and test CSVs"
    else:
        if min(Counter(labels).values()) < 5:
            raise ValueError("Provide at least 5 unique examples per label for the stratified split.")
        train_x, test_x, train_y, test_y = train_test_split(
            texts, labels, test_size=0.2, random_state=42, stratify=labels
        )
        split = "80/20 stratified holdout; random_state=42"
    pipeline = build_pipeline()
    # Fit ALL feature extraction only on training data. Test text stays unseen.
    pipeline.fit(train_x, train_y)
    predictions = pipeline.predict(test_x)
    report = {
        "dataset": "Custom CSV" if training_csv else "Synthetic educational demo",
        "limitation": "Synthetic demo scores are not estimates of real journal performance." if not training_csv
                      else "Assess annotation quality and journal-domain validity before interpreting these scores.",
        "split": split, "training_examples": len(train_x), "test_examples": len(test_x),
        "sklearn_version": sklearn.__version__, "labels": list(LABELS),
        "accuracy": float(accuracy_score(test_y, predictions)),
        "macro_f1": float(f1_score(test_y, predictions, labels=LABELS, average="macro", zero_division=0)),
        "per_class": classification_report(test_y, predictions, labels=LABELS, output_dict=True, zero_division=0),
        "confusion_matrix": confusion_matrix(test_y, predictions, labels=LABELS).tolist(),
        "prediction_policy": "Evaluation uses the raw top class, before the app's uncertainty threshold.",
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "evaluation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    with (output / "test_predictions.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["text", "actual", "predicted"])
        writer.writerows(zip(test_x, test_y, predictions))
    with (output / "confusion_matrix.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["actual / predicted", *LABELS])
        writer.writerows([label, *row] for label, row in zip(LABELS, report["confusion_matrix"]))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, help="Training CSV with text,label columns")
    parser.add_argument("--test-csv", type=Path, help="Optional separate test CSV")
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts")
    args = parser.parse_args()
    if args.test_csv and not args.csv:
        parser.error("--test-csv requires --csv")
    try:
        result = evaluate(args.csv, args.test_csv, args.output)
    except (ValueError, OSError) as error:
        parser.exit(1, f"Training error: {error}\n")
    print(f"Dataset: {result['dataset']}")
    print(f"Train: {result['training_examples']} | Test: {result['test_examples']}")
    print(f"Accuracy: {result['accuracy']:.4f} | Macro-F1: {result['macro_f1']:.4f}")
    print(result["limitation"])
    print(f"Reports saved to: {args.output.resolve()}")
