# MoodMirror: Emotion Tracking Through Journaling

## Abstract

MoodMirror is an educational natural language processing application that helps a user reflect on journal text and observe patterns over time. It combines a supervised emotion classifier with a journal interface, local storage, and a dashboard. A TF-IDF representation captures words and two-word phrases, while logistic regression predicts one of six emotion classes. Weak results are marked uncertain. Optional self-reported mood ratings and user corrections preserve the user's own interpretation. The included synthetic dataset makes the project runnable without API keys or model downloads, while a separate training interface supports larger labeled CSV datasets. Its outputs describe language patterns and are not psychological assessments.

## Problem statement

Journal entries contain useful personal reflections but become difficult to review as they accumulate. MoodMirror explores whether a lightweight text classifier can organize entries by suggested emotion while retaining the original writing and the user's own labels. It also provides a practical example of the full NLP lifecycle: data preparation, feature extraction, training, held-out evaluation, inference, persistence, and visualization.

## Objectives

1. Build an accessible interface for dated journal entries.
2. Implement a reproducible six-class supervised text classification pipeline.
3. Make model uncertainty and feature contributions visible.
4. Preserve optional user ratings and corrections separately from model predictions.
5. Visualize recent entry counts, mood check-ins, and writing activity.
6. Evaluate classification using a held-out split with no fitted vocabulary leakage.
7. Store and export user data locally.

## Scope

This implementation is a single-user localhost application for English text. The six learned labels are sadness, joy, love, anger, fear, and surprise. Uncertain is an abstention state. Neutral and disgust are not trained classes. The project does not implement clinical screening, sentiment-based diagnosis, cloud synchronization, authentication, or multilingual inference.

## Technology stack

| Component | Implementation |
|---|---|
| Development | Python 3.11/3.12 and VS Code |
| Backend | FastAPI with Uvicorn |
| NLP | scikit-learn TF-IDF and logistic regression |
| Persistence | SQLite via Python standard library |
| Frontend | HTML, CSS, JavaScript |
| Charts | Locally generated SVG and CSS bars |
| Testing | unittest and FastAPI TestClient/HTTPX |

## Architecture and data flow

1. The browser sends journal text to a FastAPI endpoint.
2. Pydantic validates the entry and optional self-rating.
3. Text normalization standardizes input.
4. A fitted TF-IDF vectorizer transforms the text.
5. Logistic regression produces six class scores.
6. An abstention policy checks maximum score, class margin, and known features.
7. The server saves the entry, original prediction, scores, model version, and optional rating in SQLite.
8. Read endpoints supply search results and daily aggregates to the dashboard.
9. User corrections update an independent field; the original model result remains available.

The classifier is trained from a bundled or user-selected dataset at startup. Journal entries and corrections are never automatically added to the training set.

## Dataset

The bundled dataset contains **180 authored synthetic English examples**, with **30 examples per class**. These are original demonstration examples created for this project, not collected from participants, not clinical annotations, and not a subset of DAIR-AI. They show the expected input format and let the application run independently of external services.

For a more credible experiment, obtain a permitted labeled dataset, document its provenance, review annotations and imbalance, and reserve untouched journal-domain test data. The external DAIR-AI emotion dataset uses these six labels and may be useful for research after reviewing its terms. Its social-media source introduces domain shift relative to journal writing.

## Preprocessing

- Apply Unicode NFKC normalization.
- Convert to lowercase and standardize apostrophes.
- Remove URLs and collapse whitespace.
- Preserve negation words and other stop words so that phrases such as “not happy” can become bigram features.
- Use the vectorizer's word tokenization; most standalone punctuation and emoji are not represented.

No stemming or lemmatization is used. Preserving surface forms keeps the baseline simple but reduces robustness to spelling and morphological variation.

## Feature extraction

TF-IDF increases the weight of terms that are informative within the training corpus. The vectorizer uses word unigrams and bigrams, sublinear term frequency, L2 normalization, and at most 25,000 features. Vocabulary and inverse document frequencies are learned only on training data during evaluation.

## Classification

Multiclass logistic regression computes a score from the weighted feature vector for each class and converts the logits into relative class probabilities. The implementation uses C=5.0, balanced class weights, a maximum of 1,500 solver iterations, and random seed 42. Parameters are illustrative defaults; they have not been selected through a separate validation experiment.

The interface labels the result uncertain if:

- No learned vocabulary feature occurs in the entry.
- The top class score is below 0.38.
- The margin between the two highest class scores is below 0.08.

The thresholds are heuristics, not calibrated error guarantees. Unknown or neutral text can still receive a confident incorrect class if it contains familiar vocabulary. Feature explanations report positive TF-IDF × coefficient contributions for the top candidate; they do not explain the author's psychology.

## Storage design

| Column | Purpose |
|---|---|
| id | Integer primary key |
| title | User's entry title |
| content | Full journal text |
| entry_date | User-selected calendar date |
| created_at | UTC creation timestamp |
| self_rating | Optional integer from 1 to 5 |
| user_emotion | Optional correction |
| analysis | JSON containing original emotion, scores, terms, count, and model version |

Entries are ordered by journal date and then ID. Daily mood averages include only self-reported ratings; missing values remain missing. Emotion counts use user corrections when present. A tied dominant emotion is displayed as mixed. The 14-day reporting window uses the browser's local date rather than the server's UTC date. A streak can continue from yesterday when no entry has yet been written today.

## Evaluation method

Run `python train.py`. The default experiment creates an 80/20 stratified split: 144 training entries and 36 test entries. The complete pipeline is fitted on training examples only. The script records accuracy, macro-F1, per-class precision/recall/F1, a confusion matrix, and individual test predictions.

Evaluation uses the raw top class, before abstention. To evaluate selective prediction properly, add a validation set for threshold selection and report coverage and accuracy among accepted predictions on an untouched test set. For longer-term research, use independent human annotations, inter-annotator agreement, appropriate consent, and a journal-domain benchmark.

Do not claim real-world or clinical accuracy from the synthetic experiment. Use the generated `artifacts/evaluation.json` for the actual values measured on your machine. A high score on a tiny, homogeneous synthetic set can reflect vocabulary overlap and does not establish generalization.

## Functional testing

The included tests verify accepted and rejected inputs, journal CRUD behavior, storage persistence, search, label corrections, export formats, missing ratings, daily averages, date windows, streaks, token enforcement, model scores, abstention on unfamiliar words, and exact train/test leakage detection. A manual browser checklist covers writing, analysis, saving, details, corrections, filtering, exports, and responsive layout. Automated browser startup was blocked in the execution environment, so visual/browser behavior remains unverified. See `VERIFICATION.md` for the recorded results.

## Limitations

The dataset is very small and synthetic. Single-label output cannot represent all the emotions in an entry. Language ambiguity, sarcasm, negation, neutral writing, multilingual text, and domain shift remain challenging. Scores are uncalibrated. Class weights do not remove dataset bias. The application has no authentication and stores unencrypted personal text, so it should remain on localhost for one person.

## Future work

Evaluate a transformer baseline against TF-IDF on a properly separated benchmark; support multiple emotion labels; calibrate probabilities; validate uncertainty thresholds; add encrypted storage and authenticated accounts; and explore multilingual models using suitable labeled data. Any mental health application would require separate design, evidence, and professional oversight beyond this project.

## Suggested presentation (8 slides)

1. Title, motivation, and problem statement.
2. Objectives and scope.
3. Architecture and live journal interface.
4. Dataset provenance and preprocessing.
5. TF-IDF, logistic regression, and uncertainty.
6. Held-out evaluation and limitations.
7. Live demo: write → analyze → rate → save → correct → dashboard.
8. Future work and questions.

## Viva questions and short answers

**Why is this NLP?** It learns statistical associations between natural-language features and labeled emotions.

**Why TF-IDF?** It provides a fast, interpretable numerical baseline for text classification.

**Why logistic regression?** It handles sparse features efficiently, supports multiple classes, and exposes coefficients and class scores.

**Why preserve stop words?** Removing “not” can reverse an entry's apparent meaning. Bigrams allow limited phrase information.

**Is the highest score the model's accuracy?** No. Accuracy is measured over labeled test examples; a prediction score is an uncalibrated output for one text.

**Why macro-F1?** It gives each class equal weight and exposes weaknesses hidden by a majority class's frequency.

**How is leakage reduced?** Exact normalized duplicate examples are removed before splitting, and the vectorizer is fitted only on training text. Explicit train/test overlap is rejected.

**What does uncertain mean?** A fixed heuristic found weak, overlapping, or unknown features. It is not a neutral class or a guarantee of reliability elsewhere.

**Why separate self-ratings from predicted emotions?** Text classification is not a measurement of someone's actual mood. Self-ratings preserve the user's direct input.

**Where is the data saved?** In an unencrypted SQLite database on the computer running the application.

**Did you use a large real-world dataset?** The supplied runnable baseline uses 180 synthetic examples. The CSV training interface supports larger permitted datasets; use only actual experiment results in a submission.

## References

- [FastAPI documentation](https://fastapi.tiangolo.com/tutorial/first-steps/)
- [scikit-learn TF-IDF documentation](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html)
- [scikit-learn logistic regression documentation](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html)
- [DAIR-AI emotion dataset card](https://huggingface.co/datasets/dair-ai/emotion), external dataset option only
