# Verification record

Verified on 17 November 2026 using Python 3.12.14, FastAPI 0.141.1, Uvicorn 0.52.1, scikit-learn 1.8.0, and HTTPX 0.28.1 on Linux.

## Automated tests

Command: `python -m unittest discover -s tests -v`

Result: **17 tests passed**. The tests cover journal creation, persistence, search, corrections, deletion, export escaping, validation, daily aggregation, streaks, date windows, token checks, unfamiliar text, negation features, and evaluation separation.

Command: `node --check static/app.js`

Result: JavaScript syntax check passed.

Additional source checks confirmed 43 unique HTML element IDs, valid references for all 42 JavaScript ID selectors, valid favicon SVG, and the presence of every linked local asset. Python compilation checks passed.

## Live server checks

A temporary Uvicorn server was launched with a separate disposable database. Requests over local HTTP verified server startup, page and asset serving, entry creation, emotion inference, summary values, label correction, JSON/CSV exports, and deletion. All of these checks passed. They exercise the running server but do not replace a browser interaction test.

## Model evaluation

Command: `python train.py`

| Measurement | Result |
|---|---:|
| Dataset | Synthetic educational demo |
| Total examples | 180 |
| Training examples | 144 |
| Test examples | 36 |
| Accuracy | 0.4444 |
| Macro-F1 | 0.4003 |

The result is modest and should be reported as measured. The synthetic holdout is small, with only six test examples per class. It does not estimate real journal performance. The app fits on all 180 examples for interactive inference; the evaluation model fits on only the training partition. Evaluation predicts raw classes before the uncertainty rule.

Full measured metrics, confusion matrix, and individual held-out predictions are included in `artifacts/` and can be regenerated.

## Browser limitation

An automated Chromium launch was attempted, but the execution environment blocked a browser socket operation before a page could open. Desktop/mobile rendering and interactive browser behavior were **not visually verified**. No browser screenshots or browser-test pass claims are included.

The frontend has been reviewed for local asset paths, safe text insertion, chart handling of missing values, and consistent element IDs. It should still be checked manually in your installed browser using the following checklist.

## Manual browser checklist

1. Run `python run.py`, open http://127.0.0.1:8000, and check the empty dashboard.
2. Open New reflection, enter at least ten characters of English text, and run Reflect with NLP.
3. Confirm six relative class scores appear; an uncertain result is valid.
4. Choose a self-rating, save the entry, and confirm it appears in the list and dashboard.
5. Open the entry, change its emotion label, and confirm the original prediction remains visible.
6. Search by a title word and filter by the corrected emotion.
7. Download JSON and CSV; check the saved content.
8. Refresh the page and restart the app; confirm the entry persists.
9. Delete the test entry after accepting the confirmation, and verify counts update.
10. Resize the browser to mobile width; check navigation, chart labels, and editor controls.

Windows/macOS execution has not been tested in this environment. The supplied platform-specific setup commands use Python virtual environments and avoid requiring PowerShell activation.
