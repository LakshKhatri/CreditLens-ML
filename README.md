# CreditLens - Credit Card Approval Prediction

An academic machine learning application that explains historical credit-card approval predictions and lets users explore hypothetical inputs. Built with React, FastAPI and six saved scikit-learn-compatible pipelines. CatBoost provides the primary decision.

**Repository:** https://github.com/LakshKhatri/CreditLens-ML  
**Live application:** https://creditlens-ml-q08s.onrender.com

## Features

- Approval-class score, saved decision threshold and individual feature contributions.
- Independent baseline and What-if Studio scenarios.
- Finite-grid income search with an interactive graph, exact tested points and nearest decision flips.
- Per-applicant comparison across Logistic Regression, Decision Tree, Random Forest, Extra Trees, XGBoost and CatBoost.
- Annual USD and INR lakh inputs using a pinned household-consumption PPP factor (a purchasing-power conversion, not market foreign exchange).
- Strict input validation, numerical missing-value handling and visible model limitations.
- Existing Streamlit interface retained as an optional local alternative.

## Evidence and model comparison

The experiment uses **1,055 original training applications** and **264 original test applications**. Nine application-time features enter each pipeline. Expenditure and share are excluded for potential leakage. Five-fold stratified, seed-42 out-of-fold (OOF) training predictions selected each configuration and threshold. The following are **selected OOF validation results**, not six held-out test results; selection on the same OOF predictions can be optimistic.

| Model | Accuracy | Balanced accuracy | ROC-AUC |
|---|---:|---:|---:|
| Logistic Regression | 0.7915 | 0.7546 | 0.8115 |
| Decision Tree | 0.7441 | 0.7391 | 0.7932 |
| Random Forest | 0.7166 | 0.7468 | 0.8175 |
| Extra Trees | 0.7289 | 0.7353 | 0.7976 |
| XGBoost | 0.7697 | 0.7526 | 0.8255 |
| CatBoost | 0.7602 | 0.7599 | 0.8181 |

CatBoost won on validation balanced accuracy. Its preserved threshold is **0.8195131625146552**. Saved final test results: accuracy **0.806818**, balanced accuracy **0.845432**, ROC-AUC **0.944440**. Confusion matrix, rows actual and columns predicted in [Rejected, Approved] order: `[[54, 5], [46, 159]]`. The test set was examined in earlier project work and is not a new external validation sample. Do not interpret scores as guaranteed decisions, calibrated credit risk or evidence of fairness.

The five comparison pipelines were previously rebuilt from recorded settings; the active CatBoost was preserved. `models/comparison/manifest.json` documents tiny floating-point differences, including Extra Trees' saved comparison threshold of 0.7744681536587786 versus historical OOF threshold 0.7744681536587785.

## Structure

```text
frontend/                 React/Vite UI and Node tests
api.py                    FastAPI endpoints and production static hosting
predict.py                Saved-pipeline inference and explanations
decision_tools.py         Income exploration and six-model registry
income_conversion.py      Shared input conversion
train.py                  Recorded training methodology; opt-in retraining
build_comparison_models.py Recorded comparison rebuild procedure
models/                   Six pipelines, metadata, folds and saved predictions
data/                     Original applications and pinned PPP metadata
documentation/            Word/PDF report, real figures, screenshots and verification
scripts/                  Reproducible documentation utilities
Dockerfile, render.yaml   Single-service free-tier deployment
requirements.txt          Full original Python environment
requirements-runtime.txt  Deployment dependencies only
```

## Installation

Use Python **3.14** and Node **24**. Keep the pinned ML versions for artifact compatibility. Download joblib files only from trusted sources: deserialization executes Python objects.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open http://127.0.0.1:8000. For frontend development run `npm.cmd --prefix frontend run dev` alongside the API; Vite proxies `/api` to port 8000. The original Windows launcher is retained. Optional Streamlit: `python -m streamlit run app.py`.

## Tests

```powershell
python -m unittest discover -v
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
python -m pip check
```

## Deployment

The Docker build compiles React, copies its static output into FastAPI and starts one Uvicorn worker on `$PORT` (default 7860). The browser uses same-origin `/api` URLs; no API key or frontend secret is required. `CREDITLENS_ORIGINS` optionally lists additional exact frontend origins, separated by commas. The free Render plan is explicit in `render.yaml`. Free services sleep after inactivity; a cold start can take time. No database or paid resource is provisioned.

Health endpoint: `/api/health`. Model facts: `/api/model`. Interactive API documentation: `/docs`. Predictions: `/api/analyse`, `/api/what-if`, `/api/income-search`, `/api/compare-models`. The app does not persist submitted applicants; the hosting provider processes network traffic. Use hypothetical inputs in the public demo.

## Data and reproducibility

`data/original_applications.csv` contains the 1,319 original experimental applications with the preserved split and source identifiers; `AER_credit_card_data.csv` retains the original local AER table. See [data provenance](data/DATA_PROVENANCE.md) and [data license](data/LICENSE-AER.txt). Expanded synthetic data with unverified generation provenance is excluded from publication and was never used for the preserved experiment. The original expanded-file checksum remains in model metadata as historical evidence, not a checksum of the redistributed original-only CSV.

Training defaults to the original-only experimental CSV when the original expanded file is absent. Retraining changes artifacts and is not necessary for inference. The comparison rebuild verifies either the historical expanded-file checksum or the checksum of the published original-only extract; use the six supplied pipelines for deployment. Saved folds, OOF probabilities and final test predictions support report reproduction without refitting. No claim is made that the complete expanded dataset was trained on.

## Documentation and screenshots

The [editable Word report](documentation/CreditLens_Final_Report.docx) and [30-page PDF report](documentation/CreditLens_Final_Report.pdf) contain the methodology, six model explanations, mathematical foundations, genuine figures and deployed screenshots. Historical implementation notes are retained for provenance; the current README and final report take precedence over historical local-only instructions.

![Deployed applicant prediction](documentation/screenshots/deployed_prediction.png)

![Deployed income exploration](documentation/screenshots/deployed_graph.png)

![Deployed six-model comparison](documentation/screenshots/deployed_studio.png)

Verification: **41 Python tests, 16 frontend tests, production build, dependency check, and 13 hosted API checks passed**. Live browser checks covered predictions, scenario selection, six-model comparison and currency conversion. All six model artifact hashes match the original project. Verification evidence and reproducible figure-generation scripts are included.

Submitted by Laksh Khatri (1024030345), Harshvardhan Singh (1024030341), and Abhiraj Singh (1024030350). Submitted to Deepti Gupta.
