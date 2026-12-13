"""An inspectable supervised text classifier; no journal text leaves the app."""
from __future__ import annotations

import csv
import hashlib
import json
import re
import unicodedata
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parents[1]
LABELS = ("sadness", "joy", "love", "anger", "fear", "surprise")
COLORS = {"joy": "#d9a321", "sadness": "#688bc4", "anger": "#d97467",
          "fear": "#a08bc4", "love": "#d58ba5", "surprise": "#76a995",
          "uncertain": "#93978e"}


def normalize_text(text: str) -> str:
    """Keep negation, punctuation and stop words available to the tokenizer."""
    text = unicodedata.normalize("NFKC", text).lower().replace("’", "'")
    text = re.sub(r"https?://\S+|www\.\S+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def load_examples(path: Path | None = None) -> tuple[list[str], list[str]]:
    """Read the synthetic demo set or a user-supplied text,label CSV."""
    pairs: list[tuple[str, str]] = []
    if path is None:
        data = json.loads((ROOT / "data/demo_emotions.json").read_text(encoding="utf-8"))
        pairs = [(text, label) for label, texts in data.items() for text in texts]
    else:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            if not {"text", "label"}.issubset(reader.fieldnames or []):
                raise ValueError("Training CSV needs text and label columns.")
            for row in reader:
                raw_label = (row.get("label") or "").strip().lower()
                label = LABELS[int(raw_label)] if raw_label in set("012345") else raw_label
                pairs.append(((row.get("text") or "").strip(), label))
    # Deduplicate before splitting, and reject conflicting labels.
    unique: dict[str, tuple[str, str]] = {}
    for text, label in pairs:
        key = normalize_text(text)
        if not re.search(r"[a-z]", key):
            raise ValueError("Every training example must contain English text.")
        if label not in LABELS:
            raise ValueError(f"Unsupported label: {label}. Expected one of {LABELS}.")
        if key in unique and unique[key][1] != label:
            raise ValueError("The same normalized text has conflicting labels.")
        unique[key] = (text, label)
    if set(label for _, label in unique.values()) != set(LABELS):
        raise ValueError("Training data must include all six emotion labels.")
    return [pair[0] for pair in unique.values()], [pair[1] for pair in unique.values()]


def build_pipeline() -> Pipeline:
    return Pipeline([
        ("tfidf", TfidfVectorizer(preprocessor=normalize_text, ngram_range=(1, 2),
                                  sublinear_tf=True, max_features=25000)),
        ("classifier", LogisticRegression(C=5.0, max_iter=1500,
                                           class_weight="balanced", random_state=42)),
    ])


class EmotionAnalyzer:
    def __init__(self, training_csv: Path | None = None):
        texts, labels = load_examples(training_csv)
        self.pipeline = build_pipeline().fit(texts, labels)
        self.vectorizer = self.pipeline.named_steps["tfidf"]
        self.classifier = self.pipeline.named_steps["classifier"]
        self.features = self.vectorizer.get_feature_names_out()
        fingerprint = hashlib.sha256(json.dumps(list(zip(texts, labels))).encode()).hexdigest()[:12]
        self.metadata = {
            "name": "TF-IDF + Logistic Regression",
            "version": f"tfidf-lr-v1-{fingerprint}",
            "dataset": "Custom CSV" if training_csv else "Synthetic educational demo (180 examples)",
            "demo": training_csv is None,
            "training_examples": len(texts),
            "labels": list(LABELS),
            "note": "Model scores are uncalibrated. They do not measure emotional intensity or your actual feelings.",
        }

    def analyze(self, text: str) -> dict:
        cleaned = normalize_text(text)
        vector = self.vectorizer.transform([cleaned])
        probabilities = self.classifier.predict_proba(vector)[0]
        ranked = np.argsort(probabilities)[::-1]
        top_index = int(ranked[0])
        candidate = str(self.classifier.classes_[top_index])
        score = float(probabilities[top_index])
        margin = score - float(probabilities[ranked[1]])
        unknown = vector.nnz == 0
        uncertain = unknown or score < 0.38 or margin < 0.08
        # Contributions are learned linear terms, not psychological explanations.
        contributions = vector.multiply(self.classifier.coef_[top_index]).tocoo()
        positive = sorted(zip(contributions.col, contributions.data), key=lambda x: x[1], reverse=True)
        signals = [str(self.features[i]) for i, value in positive if value > 0][:5]
        all_scores = {str(label): round(float(value), 6)
                      for label, value in zip(self.classifier.classes_, probabilities)}
        return {
            "emotion": "uncertain" if uncertain else candidate,
            "candidate": candidate,
            "uncertain": bool(uncertain),
            "score": round(score, 6),
            "scores": all_scores,
            "signals": signals,
            "word_count": len(re.findall(r"\b[\w']+\b", text)),
            "model_version": self.metadata["version"],
            "message": ("There is not enough familiar language to suggest an emotion." if unknown else
                        "The model found overlapping or weak signals. Your own reflection matters most." if uncertain else
                        f"The language in this entry most resembles {candidate} examples in the training data."),
        }
