"""Integration tests: python -m unittest discover -s tests -v."""
import csv
import io
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from moodmirror.nlp import LABELS, EmotionAnalyzer, load_examples, normalize_text
from moodmirror.web import create_app
from train import evaluate


class NLPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.analyzer = EmotionAnalyzer()

    def test_demo_is_balanced_and_distinct(self):
        texts, labels = load_examples()
        self.assertEqual(len(texts), 180)
        self.assertEqual(len({normalize_text(text) for text in texts}), 180)
        self.assertTrue(all(labels.count(label) == 30 for label in LABELS))

    def test_out_of_vocabulary_abstains(self):
        result = self.analyzer.analyze("xylqvr zxxpqr blrghxyz")
        self.assertEqual(result["emotion"], "uncertain")
        self.assertEqual(result["signals"], [])

    def test_probabilities_and_signals(self):
        result = self.analyzer.analyze("I feel anxious and nervous about my exam tomorrow.")
        self.assertEqual(result["candidate"], "fear")
        self.assertAlmostEqual(sum(result["scores"].values()), 1, places=5)
        self.assertTrue(all(term in normalize_text("I feel anxious and nervous about my exam tomorrow.") for term in result["signals"]))

    def test_negation_is_preserved(self):
        self.assertIn("not happy", normalize_text("I am NOT happy."))
        tokens = self.analyzer.vectorizer.build_analyzer()("I am not happy.")
        self.assertIn("not happy", tokens)

    def test_evaluation_has_real_holdout(self):
        with tempfile.TemporaryDirectory() as folder:
            result = evaluate(None, None, Path(folder))
            self.assertEqual(result["training_examples"], 144)
            self.assertEqual(result["test_examples"], 36)
            self.assertEqual(sum(map(sum, result["confusion_matrix"])), 36)
            self.assertTrue((Path(folder) / "test_predictions.csv").exists())

    def test_custom_csv_rejects_conflicting_labels(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.csv"
            path.write_text("text,label\nSame sentence,joy\nsame sentence,anger\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "conflicting"):
                load_examples(path)

    def test_explicit_test_set_rejects_leakage(self):
        texts, labels = load_examples()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "same.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["text", "label"])
                writer.writerows(zip(texts, labels))
            with self.assertRaisesRegex(ValueError, "leakage"):
                evaluate(path, path, Path(folder) / "output")


class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.database = Path(cls.directory.name) / "test.sqlite3"
        cls.app = create_app(cls.database)
        cls.client = TestClient(cls.app)
        cls.token = cls.client.get("/api/bootstrap").json()["csrf_token"]
        cls.headers = {"X-CSRF-Token": cls.token}

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        cls.directory.cleanup()

    def setUp(self):
        with self.app.state.store.connection() as db:
            db.execute("DELETE FROM entries")

    def create_entry(self, **overrides):
        payload = {"title": "A good day", "content": "I feel happy and proud after finishing my project.",
                   "entry_date": "2026-11-17", "self_rating": 4}
        payload.update(overrides)
        return self.client.post("/api/entries", json=payload, headers=self.headers)

    def test_home_and_assets(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("MoodMirror", response.text)
        self.assertEqual(self.client.get("/static/app.js").status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")

    def test_mutations_require_csrf_token(self):
        self.assertEqual(self.client.post("/api/analyze", json={"content": "I feel really happy today."}).status_code, 403)
        self.assertEqual(self.client.delete("/api/entries/1").status_code, 403)

    def test_validation(self):
        for overrides in [{"content": ""}, {"content": "12345678901234"}, {"content": "a" * 10001},
                          {"self_rating": 9}, {"self_rating": True}, {"entry_date": "bad-date"}]:
            with self.subTest(overrides=str(overrides)[:70]):
                self.assertEqual(self.create_entry(**overrides).status_code, 422)

    def test_create_search_and_persistence(self):
        response = self.create_entry()
        self.assertEqual(response.status_code, 201)
        self.assertIn("model_version", response.json()["analysis"])
        self.assertEqual(len(self.client.get("/api/entries?q=PROJECT").json()["entries"]), 1)
        self.assertEqual(self.client.get("/api/entries?q=missing").json()["entries"], [])
        from moodmirror.storage import JournalStore
        self.assertEqual(len(JournalStore(self.database).entries()), 1)

    def test_no_rating_is_kept_missing(self):
        self.create_entry(self_rating=None)
        summary = self.client.get("/api/summary?today=2026-11-17").json()
        self.assertIsNone(summary["timeline"][-1]["rating"])

    def test_daily_mean_streak_and_recent_window(self):
        self.create_entry(self_rating=4)
        self.create_entry(self_rating=2)
        self.create_entry(entry_date="2026-11-16", self_rating=5)
        self.create_entry(entry_date="2026-10-01")
        summary = self.client.get("/api/summary?today=2026-11-17").json()
        self.assertEqual(summary["total_entries"], 4)
        self.assertEqual(summary["recent_entries"], 3)
        self.assertEqual(summary["streak"], 2)
        self.assertEqual(len(summary["timeline"]), 14)
        self.assertEqual(summary["timeline"][-1]["rating"], 3)

    def test_correction_preserves_prediction_and_changes_summary(self):
        entry = self.create_entry().json()
        response = self.client.patch(f"/api/entries/{entry['id']}/emotion", json={"emotion": "sadness"}, headers=self.headers)
        self.assertEqual(response.json()["effective_emotion"], "sadness")
        self.assertEqual(response.json()["analysis"], entry["analysis"])
        self.assertEqual(len(self.client.get("/api/entries?emotion=sadness").json()["entries"]), 1)
        self.assertEqual(self.client.get("/api/summary?today=2026-11-17").json()["dominant_emotion"], "sadness")
        reset = self.client.patch(f"/api/entries/{entry['id']}/emotion", json={"emotion": None}, headers=self.headers).json()
        self.assertEqual(reset["effective_emotion"], entry["analysis"]["emotion"])

    def test_delete_and_not_found(self):
        entry = self.create_entry().json()
        url = f"/api/entries/{entry['id']}"
        self.assertEqual(self.client.delete(url, headers=self.headers).status_code, 204)
        self.assertEqual(self.client.delete(url, headers=self.headers).status_code, 404)
        self.assertEqual(self.client.get("/api/entries").json()["entries"], [])

    def test_exports_and_csv_formula_escaping(self):
        self.create_entry(title="=HYPERLINK(1)", content="@Example I feel happy and cheerful today.")
        export = self.client.get("/api/export?format=json")
        self.assertEqual(len(export.json()["entries"]), 1)
        self.assertIn("attachment", export.headers["content-disposition"])
        rows = list(csv.reader(io.StringIO(self.client.get("/api/export?format=csv").text)))
        self.assertTrue(rows[1][2].startswith("'="))
        self.assertTrue(rows[1][3].startswith("'@"))

    def test_unknown_emotion_and_host_rejected(self):
        self.assertEqual(self.client.get("/api/entries?emotion=invalid").status_code, 422)
        self.assertEqual(self.client.get("/", headers={"host": "evil.example"}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
