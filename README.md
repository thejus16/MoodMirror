# MoodMirror

**Local-first emotion tracking through journaling — a complete, inspectable NLP web app built with FastAPI, scikit-learn, SQLite, and vanilla HTML/CSS/JS.**

Write dated journal entries, preview an emotion prediction with visible word/phrase signals, record your own 1–5 mood check-in, and explore 14-day patterns over time. Everything runs locally on your computer with zero external API keys, cloud accounts, or pretrained model downloads.

---

## What is MoodMirror?

Personal journals are rich with context, yet hard to review once entries pile up. **MoodMirror** explores how a lightweight, transparent supervised NLP classifier can help organize journal reflections by emotion while keeping the writer in control:

- **Transparent classification, not a black box:** Uses a TF-IDF (unigrams + bigrams) and multiclass logistic regression pipeline in `moodmirror/nlp.py` across six emotions (**joy, sadness, love, anger, fear, surprise**), exposing class probability scores and the top contributing words/bigrams for each prediction.
- **Explicit uncertainty abstention:** Rather than forcing a guess on weak, overlapping, or out-of-vocabulary text, the model reports **uncertain** when no vocabulary terms match, the top score is below `0.38`, or the margin between the top two classes is below `0.08`.
- **Human-in-the-loop reflection:** Your self-reported mood rating (1–5) and manual emotion corrections are stored separately from the model's original prediction—mood timeline charts use *your* ratings, never arbitrary numerical weights derived from emotion labels.
- **Local & offline by design:** Ships with a 180-example synthetic dataset (`data/demo_emotions.json`) so it starts immediately without downloading weights or calling external APIs, while supporting larger custom CSV datasets via CLI flags and environment variables.

> **Disclaimer:** MoodMirror is an educational NLP baseline and personal journaling tool. Its outputs describe surface language patterns—it does not diagnose conditions, measure emotional intensity, or provide mental health care.

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Backend & Validation** | FastAPI (`0.141.1`), Uvicorn (`0.52.1`), Pydantic |
| **NLP & Machine Learning** | scikit-learn (`1.8.0`) — `TfidfVectorizer` + `LogisticRegression` |
| **Persistence** | SQLite (`sqlite3` standard library) |
| **Frontend & Visualization** | Vanilla HTML, CSS, JavaScript, local SVG/CSS charts (no CDNs) |
| **Testing** | Python `unittest` + FastAPI `TestClient` / `httpx` (`0.28.1`) |

---

## Architecture & Data Flow

1. **Browser UI (`static/`):** Sends journal entries, search queries, and local date parameters to the FastAPI backend with per-session CSRF token headers (`X-CSRF-Token`).
2. **API & Security Layer (`moodmirror/web.py`):** Validates payloads with Pydantic (`10–10,000` characters, at least 5 alphabetic characters, optional `1–5` integer rating), enforces `TrustedHostMiddleware` (`127.0.0.1`, `localhost`), `Cache-Control: no-store`, and a strict Content Security Policy.
3. **NLP Pipeline (`moodmirror/nlp.py`):** Normalizes text, extracts TF-IDF unigram/bigram features, computes six class scores, applies the abstention policy, and extracts top positive linear term contributions (`TF-IDF × coefficient`).
4. **Storage & Aggregation (`moodmirror/storage.py`):** Persists entries, original analysis JSON, optional self-ratings, and optional user corrections in `instance/journal.sqlite3`; computes 14-day timelines, emotion counts, word counts, and writing streaks anchored to the browser's local date.

### Key API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/` | Serve the single-page journal dashboard |
| `GET` | `/api/bootstrap` | Return session CSRF token, model metadata, and emotion color palette |
| `POST` | `/api/analyze` | Preview emotion prediction, class scores, and signal terms without saving |
| `GET` / `POST` | `/api/entries` | List/search/filter entries (`?q=&emotion=`) or create a new saved entry |
| `PATCH` | `/api/entries/{entry_id}/emotion` | Save or reset a user emotion correction (`null` resets to model prediction) |
| `DELETE` | `/api/entries/{entry_id}` | Delete an entry by ID |
| `GET` | `/api/summary?today=YYYY-MM-DD` | Get 14-day mood timeline, emotion distribution, streaks, and word counts |
| `GET` | `/api/export?format=json\|csv` | Export all entries (with spreadsheet formula-injection protection in CSV) |

---

## Features

- Write dated journal entries with an optional mood check-in rating from **1 to 5**.
- Preview NLP emotion predictions before saving, or inspect class scores and top word/bigram signals afterward.
- Six candidate emotion labels (**joy, sadness, love, anger, fear, surprise**) plus an **uncertain** abstention state.
- Override any predicted emotion with your own label while preserving the original prediction and model version.
- View a 14-day mood check-in timeline, emotion counts, writing streaks, and total word counts.
- Search entries by keyword and filter by effective emotion.
- Export your journal as JSON or CSV, or delete individual entries with confirmation.
- Responsive UI with zero external fonts, JavaScript CDNs, cloud APIs, or telemetry.

---

## Quick Start

### Windows (VS Code or PowerShell)

1. Install **Python 3.11 or 3.12**, VS Code, and the Microsoft **Python** extension (enable **"Add Python to PATH"** during Python setup).
2. Open the `moodmirror_project` folder (containing `run.py`) in VS Code and open **Terminal → New Terminal**.
3. Create a virtual environment, install dependencies, and start the server:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe run.py
```

If you installed Python 3.11, replace `py -3.12` with `py -3.11` (or use `python -m venv .venv` if `py` is unavailable). The commands above do not require PowerShell script activation.

4. Open **http://127.0.0.1:8000** in your browser. Keep the terminal running and press **Ctrl+C** to stop.
5. Optional in VS Code: **Ctrl+Shift+P → Python: Select Interpreter → `.venv`**, then press **F5** (**Run MoodMirror**).

### macOS / Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py
```

If port `8000` is already in use, pass `--port 8001` and open **http://127.0.0.1:8001**.

---

## Try the App

1. Click **New reflection → Try a sample entry → Reflect with NLP** (samples are not saved unless you click **Save reflection**).
2. Try your own text, for example:
   > *I feel nervous about my exam tomorrow. I am worried I will forget everything, even though I have been studying.*
3. Add a 1–5 mood rating to plot a point on the 14-day mood timeline.

---

## How the NLP Pipeline Works

Unlike keyword-matching scripts, `moodmirror/nlp.py` trains a supervised text classifier on startup:

1. **Normalization:** Applies Unicode NFKC normalization, lowercasing, apostrophe standardization, URL removal, and whitespace collapsing.
2. **Tokenization & N-grams:** Preserves negation and stop words (so phrases like *"not happy"* remain intact) and extracts word unigrams and bigrams (`ngram_range=(1, 2)`, `sublinear_tf=True`, `max_features=25000`).
3. **Classification:** Fits a multiclass `LogisticRegression` model (`C=5.0`, `class_weight="balanced"`, `max_iter=1500`, `random_state=42`).
4. **Abstention & Explainability:** Returns `uncertain` if zero vocabulary features match, top probability `< 0.38`, or top-two margin `< 0.08`; otherwise returns the top class and up to 5 highest positive linear feature contributions.

The default app fits on the 180 bundled synthetic examples (`data/demo_emotions.json`) at startup—no pickle files or external downloads are needed.

---

## Evaluate & Train on a Larger Dataset

Run held-out evaluation with `train.py` (fits TF-IDF only on the training split to prevent leakage):

```bash
python train.py
```

Generated reports in `artifacts/`:

- `evaluation.json`: accuracy, macro-F1, per-class precision/recall/F1, and confusion matrix.
- `confusion_matrix.csv`: actual classes (rows) vs. predicted classes (columns).
- `test_predictions.csv`: held-out texts alongside true and raw predicted labels.

> **Note:** The default 180-example synthetic split (144 train / 36 test, stratified, seed 42) is for demonstration only and evaluates raw top-class predictions prior to the abstention policy. Do not treat synthetic metrics as real-world journal accuracy.

### Using a Custom CSV Dataset

Provide a UTF-8 CSV with `text,label` columns covering all six classes (`sadness`, `joy`, `love`, `anger`, `fear`, `surprise`, or numeric `0–5` using the DAIR-AI mapping: `0` sadness, `1` joy, `2` love, `3` anger, `4` fear, `5` surprise). Normalized duplicates are deduplicated, and conflicting labels or train/test overlap are rejected.

```bash
python train.py --csv data/my_training.csv
python train.py --csv data/my_training.csv --test-csv data/my_test.csv
```

To run the web app with your custom CSV (or a custom SQLite path via `MOODMIRROR_DATABASE`):

```powershell
$env:MOODMIRROR_TRAIN_CSV = "data/my_training.csv"
.venv\Scripts\python.exe run.py
```

```bash
MOODMIRROR_TRAIN_CSV=data/my_training.csv .venv/bin/python run.py
```

Previously saved entries retain their original prediction and `model_version`. User corrections do not automatically retrain the classifier.

The [DAIR-AI emotion dataset](https://huggingface.co/datasets/dair-ai/emotion) shares these six labels and can be used for external experiments after reviewing its dataset card and terms (it is not bundled or downloaded automatically, and social-media text differs from private journals).

---

## Run Tests

```bash
python -m unittest discover -s tests -v
```

The test suite (`tests/test_project.py`) covers input validation, CRUD operations, SQLite persistence, search/filtering, emotion corrections, deletion, JSON/CSV exports (including CSV formula neutralization), daily averages, streaks, uncertainty abstention, class scores, CSRF protection, and train/test leakage checks. Manual browser verification is documented in `docs/VERIFICATION.md`.

---

## Project Structure

```text
moodmirror_project/
├── run.py                     # CLI entry point to start the Uvicorn server
├── train.py                   # Leakage-checked held-out evaluation script
├── requirements.txt           # Pinned Python dependencies
├── START_HERE.txt             # Quick-start summary
├── moodmirror/
│   ├── __init__.py
│   ├── web.py                 # FastAPI app, routes, validation, security headers
│   ├── nlp.py                 # Normalization, TF-IDF + Logistic Regression, abstention
│   └── storage.py             # SQLite persistence, search, 14-day summaries
├── static/
│   ├── index.html             # Single-page dashboard, editor, entry viewer
│   ├── styles.css             # Responsive visual styling
│   ├── app.js                 # Frontend state, local charts, API requests
│   └── favicon.svg
├── data/
│   └── demo_emotions.json     # 180 synthetic labeled examples (30 per class)
├── docs/
│   ├── PROJECT_REPORT.md      # Academic project report and viva questions
│   └── VERIFICATION.md        # Test and verification log
├── tests/
│   └── test_project.py        # Unit and API integration tests
└── .vscode/                   # VS Code F5 launch and test configuration
```

`instance/journal.sqlite3` and `artifacts/` are created at runtime and excluded from version control via `.gitignore`.

---

## Privacy, Data & Limitations

- **Single-user localhost design:** There is no login or multi-user isolation. Keep the server bound to localhost (`127.0.0.1`) and do not expose it to a public network.
- **Unencrypted local storage:** Entries are stored locally as plain text in `instance/journal.sqlite3` and in any JSON/CSV exports you download. Deleting an entry removes the active SQLite row but does not securely wipe disk pages or backups.
- **Model scope:** English-only, single-label baseline. It can misclassify sarcasm, complex negation, neutral prose, mixed emotions, typos, or unfamiliar topics, and its probability scores are uncalibrated.

---

## Troubleshooting

| Issue | Resolution |
|---|---|
| `No module named fastapi` / `sklearn` | Run `pip` and `run.py` using the same `.venv` Python interpreter. |
| PowerShell blocks script activation | Invoke `.venv\Scripts\python.exe` directly instead of `Activate.ps1`. |
| `Address already in use` | Stop the existing server or run with `--port 8001`. |
| Browser cannot connect | Ensure `run.py` is still running and open the printed `http://127.0.0.1:...` URL. |
| Changes return *"Reload MoodMirror"* | Refresh the browser page after restarting the server (a fresh CSRF token is generated per run). |
| Predictions feel weak on real entries | The bundled 180-example dataset is a small synthetic demo; train on a larger reviewed CSV via `MOODMIRROR_TRAIN_CSV`. |
| Need a backup | Use **Export JSON** in the app, or stop the server and copy `instance/journal.sqlite3`. |

---

## Further Reading & References

- [docs/PROJECT_REPORT.md](docs/PROJECT_REPORT.md) — Full academic report outline, architecture notes, and viva questions.
- [docs/VERIFICATION.md](docs/VERIFICATION.md) — Automated test results and manual verification checklist.
- [FastAPI documentation](https://fastapi.tiangolo.com/)
- [scikit-learn `TfidfVectorizer`](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html) & [`LogisticRegression`](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html)
- [DAIR-AI Emotion Dataset](https://huggingface.co/datasets/dair-ai/emotion)
