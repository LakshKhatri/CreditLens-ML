# Credit card approval project status

Updated: 2026-11-28 (Asia/Calcutta)
Project folder: `C:\ML Project`

## Decision search, graph and six-model agreement - 2026-11-28

All three features are part of **What-if Studio** in the React/Vite app, below the existing manual scenario form. The primary prediction stays tied to the unchanged CatBoost artifact and its full-precision cutoff **0.8195131625146552**. Normal prediction and explanations remain available; the main result now shows distance above/below the cutoff in percentage points.

### Use the tools

1. Submit the main form with **Analyse application** (the Predict action). The tools use that submitted **Original application**. Main-form edits are marked as unsubmitted and do not replace it. A successful new prediction resets search results, selected points and comparison rows.
2. Under **Find and explore a decision flip**, edit lower/upper income bounds, positive step size and **Higher incomes only / Lower incomes only / Either direction**. Click **Find nearest approval** after a rejection, or **Find nearest rejection** after an approval.
3. Review the **closest tested income** or both equally close tested incomes. Results include original/scenario income, signed income difference, both scores and decisions, cutoff, score change and step. This is a finite-grid result, not a continuous optimum or a salary recommendation.
4. Click a tested-point marker or use **Choose a tested income** with the keyboard. The graph plots only evaluated markers and the full-precision cutoff line, with a diamond for the original, rings for nearest flips and a square for the selection. It does not smooth or interpolate an untested boundary. The selector and textual details provide a non-mouse, non-colour route to every point. A no-flip result keeps the graph available.
5. Choose **Compare this scenario across six models** or **Return to original application** and **Compare original application across six models**. The heading identifies the input set. Model agreement counts available models only. CatBoost is marked as active; agreement does not replace its primary decision or measure approval confidence. Selecting a graph point never rewrites the main form. A context change clears old model rows and invalidates pending replies.

### Search contract and units

`POST /api/income-search` accepts the same raw `applicant` and explicit `income_mode` as `/api/analyse`, plus numeric `lower`, `upper`, `step` and `direction` (`higher`, `lower`, `either`). Bounds must be finite and nonnegative, upper >= lower, and step > 0. The range must include the known original income; a missing original income is valid for normal inference but cannot define a nearest-income search. Blank, boolean/text bounds, invalid directions and oversized requests return validation errors. The limit is **2,001 tested points total, including the exact original income**. Increase the step or narrow the range when over the limit. Grids start at the lower bound; the upper bound is scored only when on that grid or equal to the original. Direction filters apply before the point limit. The exact original is always included, even off-grid. Duplicate float values from a step too small for numeric precision are rejected.

Defaults span the **original training incomes USD 2,100 to 135,000**, extended to include an original income outside that span, divided into 100 intervals. These are defaults, not hard input maxima or a recommended salary range. No test/synthetic income distribution sets the defaults. Every point is scored in one CatBoost `predict_proba` batch; there is no binary search or early stop. The entire result is inspected for opposite decisions, and decimal grid differences determine nearest points and ties.

Search and graph units stay in the submitted baseline's active mode: **annual USD** or **annual ? lakh (PPP)**. The tools reuse `income_conversion.model_units`; each raw point reaches model income units through the same conversion exactly once. Other eight raw inputs stay fixed, and existing validation/age cleaning is reused before batching. The saved household PPP metadata/year is unchanged. The details explicitly show model income in units of $10,000. UI scores are rounded; backend decisions always use `score >= saved_threshold` at full precision. A range/step edit does not relabel old results: they retain their **Last tested range**.

`POST /api/compare-models` accepts the same `applicant,income_mode` request as normal prediction. Validation produces one canonical input row for all models; each fitted pipeline then applies its own saved preprocessing. Registry checks verify model identity, fitted classifier settings, ordered features, preprocessor feature order, approval-class mapping and threshold consistency. Pipelines are cached once per process. Missing or incompatible comparison artifacts produce an **Unavailable** row with no substitute score/default cutoff; the agreement denominator shows how many models succeeded. Restart CreditLens after deliberately regenerating artifacts.

### Comparison model provenance

Only the active CatBoost pipeline had originally been saved. `build_comparison_models.py` generated the other five, using recorded candidate settings and cloned preprocessing from the completed experiment. It used **1,055 original training rows only**, the same saved/recreated seed-42 five-fold assignment, preprocessing fitted inside each fold, original-only OOF probabilities, the same balanced-accuracy threshold objective and full-original-training refits. No synthetic rows or held-out test rows entered fitting, threshold selection or performance evaluation. The active CatBoost artifact and its metadata were not modified (SHA-256 checked).

| Model | Source | Saved threshold |
|---|---|---:|
| Logistic Regression | Rebuilt from recorded settings; validation threshold reproduced exactly | 0.7564612667969042 |
| Decision Tree | Rebuilt from recorded settings; validation threshold reproduced exactly | 0.8529411764705882 |
| Random Forest | Rebuilt from recorded settings; validation threshold reproduced exactly | 0.8029109750586925 |
| Extra Trees | Rebuilt and newly validated; threshold differs from recorded value | 0.7744681536587786 |
| XGBoost | Rebuilt from recorded settings; validation threshold reproduced exactly | 0.7782059311866760 |
| CatBoost | Existing active artifact, preserved unchanged | 0.8195131625146552 |

All five fitted comparison pipelines and individual provenance/threshold metadata are in `models/comparison/`; `manifest.json` records sources and reproduction checks. Logistic Regression, Decision Tree and XGBoost OOF scores reproduced exactly. Random Forest and Extra Trees OOF scores differed by at most **3.3306690738754696e-16**, consistent with parallel floating-point accumulation. Random Forest's threshold reproduced exactly. Extra Trees' freshly validation-selected threshold is **0.7744681536587786**, versus recorded **0.7744681536587785**; this artifact is explicitly labeled rebuilt and newly validated. No previous fitted versions of those five pipelines existed for a bitwise final-pipeline comparison. Serialization checks tolerate 1e-14 for parallel tree prediction, without rounding scores or decisions. Rebuild, if needed, with:

```powershell
Set-Location 'C:\ML Project'
.\.venv\Scripts\python.exe build_comparison_models.py
```

This command preserves the active model, reads recorded settings/folds/OOF evidence, and does not run final test evaluation. It replaces only comparison artifacts; restart the app afterward. No new dependencies were required for the three features.

### Reproducible live demo

Load the existing example, change **Derogatory credit reports** to **0**, and retain USD mode. Exact submitted inputs:

```json
{"reports":0,"age":30.75,"income":23150,"dependents":1,"months":17,"majorcards":1,"active":8,"owner":"no","selfemp":"no"}
```

Click **Analyse application**. Actual original result: **Approved**, score **93.18384078292717%**, cutoff **81.95131625146552%**, **+11.232524531461651 percentage points** above cutoff.

Set lower **2100**, upper **135000**, step **1000**, direction **Either direction**. Click **Find nearest rejection**. The original 23150 is off-grid and included exactly: **134 points** are scored. The closest tested rejection is annual income **USD 14,100**, a change of **-USD 9,050**. Its CatBoost score is **76.87653092066488%**, change **-16.307309862262297 percentage points**, decision **Rejected**. Only income changes. Select that point with the graph/selector or **Select this closest tested income**, then click **Compare this scenario across six models**:

| Model | Approval-class score at USD 14,100 | Own cutoff | Decision |
|---|---:|---:|---|
| Logistic Regression | 86.3934% | 75.6461% | Approved |
| Decision Tree | 88.5246% | 85.2941% | Approved |
| Random Forest | 73.9366% | 80.2911% | Rejected |
| Extra Trees | 81.6437% | 77.4468% | Approved |
| XGBoost | 79.4623% | 77.8206% | Approved |
| CatBoost | 76.8765% | 81.9513% | Rejected |

Actual model agreement: **4 of 6 predict Approved**, while primary CatBoost predicts Rejected. Return to the original and compare again: **6 of 6 predict Approved**. These are illustrative model associations, not financial recommendations. Complete inputs, full-precision scores and responses are saved in `models/decision_demo.json`.

### Verification and limits

**39 Python tests and 16 frontend tests passed; production build and `pip check` passed.** Coverage includes real model baseline/point equivalence, both income modes, distinct class mappings/thresholds, unavailable models, one-feature isolation, no flips, non-monotonic multiple crossings, tied nearest flips, off-grid original, directions, single-point search, full-precision near-cutoff decisions, range/size validation, and stale-response/context reset guards. Existing API, explanations, manual What-if and Streamlit tests passed. No held-out performance was rerun.

The normal launcher was restarted, and the browser exercised the real Vite/API proxy, actual graph clicks, keyboard point selection, scenario/original model comparisons, main-form edit warnings and new-submission reset. A delayed selected-scenario comparison was released after returning to the original and was correctly ignored. Oversized requests returned HTTP 422 with an increase-step/narrow-range correction. The unmodified original example (`reports=2`) produced a no-flip result on the same range, with the graph intact. An INR example (`reports=0`, income 15 lakh) scored **91.79335685524285%**; its nearest rejection on a 1?30 lakh, 0.25-lakh grid was **2.75 lakh**, score **76.87653092066488%**, and its selected scenario also had 4/6 approval agreement. Layout was inspected at desktop 1440px and mobile 375px; page-level horizontal overflow was absent and the model table scrolls within its labeled region. Browser interaction is not a full screen-reader/assistive-technology audit. Multiple crossings and exact ties were verified using controlled score fixtures rather than claimed for this live applicant.

CreditLens runs at **http://127.0.0.1:5173**. Exact launcher command:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\ML Project\Start-CreditLens.ps1"
```

## INR lakh income input - 2026-11-27

The main CreditLens form and What-if Studio offer **USD (annual US dollars)** and **INR (annual ? lakh, PPP)**. In INR mode the field reads **Annual income (? lakh)**: enter `15` for ?15,00,000 per year. A live preview shows the estimated international-dollar purchasing-power equivalent with the PPP observation year. Switching modes converts the displayed amount to preserve purchasing power, rather than relabeling the same number. Baseline inputs retain their submitted mode; a scenario may use a different mode. Load example/reset explicitly returns the main form to USD. The standalone Streamlit alternative remains USD-only.

The saved production factor is **19.8389160640447 INR per international dollar, year 2025**, from World Bank WDI household/NPISH consumption indicator **PA.NUS.PRVT.PP** (not GDP PPP or market FX). It was retrieved on 2026-11-27; the response identifies its source update as 2026-11-11. Value, year, units, indicator and source URLs are stored together in `data/india_household_ppp.json`; the fetched World Bank response is preserved in `data/india_household_ppp.worldbank.json`. The UI obtains this same metadata from `/api/model` (`income_ppp`). No external request is made while entering applicant data. To deliberately refresh the factor later, verify the World Bank data, update that metadata together, restart the API, and reload the page.

Sources: [World Bank India household-consumption PPP](https://data.worldbank.org/indicator/PA.NUS.PRVT.PP?locations=IN), [indicator definition and units](https://databank.worldbank.org/metadataglossary/world-development-indicators/series/PA.NUS.PRVT.PP), [retrieved API query](https://api.worldbank.org/v2/country/IND/indicator/PA.NUS.PRVT.PP?format=json&per_page=10&mrv=5).

Conversion in `income_conversion.py`: **INR lakh ? 100,000 ? PPP factor ? 10,000**. Python performs the division by 10,000 exactly once. Browser conversions are previews and changes between display currencies; request values remain raw annual USD or raw INR lakh, tagged with `income_mode: "usd" | "inr_lakh"`. USD is the default for backward compatibility. What-if sends `changes_income_mode` independently; if omitted it inherits `income_mode`. Clients cannot supply an arbitrary factor. Missing numeric income remains null and uses existing saved imputation. Direct `predict.py` functions and response explanation/comparison income values remain model units. Income comparison displays are labeled as the US-dollar model equivalent. The UI says this is an approximate input for a historical US model, not FX or historical inflation adjustment.

Example request:

```json
{"applicant":{"reports":2,"age":30.75,"income":15,"dependents":1,"months":17,"majorcards":1,"active":8,"owner":"no","selfemp":"no"},"income_mode":"inr_lakh"}
```

With the requested **test factor 19.90**, `15` means ?15,00,000, previews **75,377 international dollars** (about 75,400), and reaches the fitted model as **7.5376884422110555**. A real browser test exercised the rendered main form, actual API, existing CatBoost pipeline, mode switch to USD 75,376.88442211055, identical prediction after switching, and What-if with a USD baseline and INR scenario. The fixture factor existed only in a separate test server's memory on port 8001; the persisted production rate was never replaced. That fixture server was stopped. With production PPP 2025, the same INR entry previews **75,609** international dollars and reaches the model as **7.560896952019184**. Production What-if (15 -> 16 lakh) also passed through the normal Vite/API proxy.

Verification: **31 Python tests passed**, **11 frontend tests passed**, production build passed, browser form/payload checks passed for both fixture and production factors, and a 375px mobile screenshot/overflow check passed. The saved CatBoost artifact and metadata SHA-256 hashes are unchanged; no training or held-out evaluation ran. Normal CreditLens was restarted to load the API change and remains available at **http://127.0.0.1:5173**. Reproducible checks:

```powershell
Set-Location 'C:\ML Project'
.\.venv\Scripts\python.exe -m unittest test_income test_api test_what_if test_app test_training -v
npm.cmd test --prefix frontend
npm.cmd run build --prefix frontend
```

## Current training results - 2026-11-27 (Asia/Calcutta)

**CatBoost is installed**, selected by original-training validation balanced accuracy. Its saved approval threshold is **0.8195131625146552**. Training and the notebook execution completed in the project's `.venv`. This section supersedes earlier model results and restrictions below.

The default file is `AER_CreditCard_15000.csv`, left intact (SHA-256 `4bd258c7fb1b0ddaa8912bf2882d72e6d13816a8ae49c6fd0f6c42334edda05d`). Its 1,319 original applications match the project's existing AER CreditCard data within floating-point roundoff. The project identifies the original source as AER's `CreditCard` data (Greene's credit-card application dataset); existing source references are preserved in the historical status below. The expanded CSV adds 13,681 synthetic rows with independent `SYN-*` IDs. No generator or verified synthetic-to-original mapping exists in the project. Following the user's explicit fallback, **all synthetic rows were excluded**. Their generation provenance could not be verified.

| Split | Origin | Approved | Rejected | Total | Used in this run |
|---|---|---:|---:|---:|---:|
| train | original | 818 | 237 | 1,055 | 1,055 |
| train | synthetic | 10,608 | 3,073 | 13,681 | 0 |
| test | original | 205 | 59 | 264 | 264 |
| test | synthetic | 0 | 0 | 0 | 0 |
| all | all | 11,631 | 3,369 | 15,000 | 1,319 |

Target: `card`, yes = Approved (1), no = Rejected (0). Exactly nine inputs: `reports`, `age`, `income`, `dependents`, `months`, `majorcards`, `active`, `owner`, `selfemp`. `share` and `expenditure` are excluded as post-approval leakage; `index`, `source_application_id`, `split`, `row_origin` and audit row IDs never enter the fitted pipeline. Ages below 1 become missing; training-fitted medians, scaling and binary category encoding remain inside each pipeline.

The CSV's existing split is preserved: **1,055 original training rows, 264 original test rows**. No test source ID appears in training. Five fixed folds stratify original training applications, grouped by source ID; there is one original row per source in this run. Every model uses the same folds, with preprocessing fitted only on fold training data. Validation uses only original applications. Thresholds maximize pooled OOF balanced accuracy; ties prefer the cutoff closest to 0.5, then the lower cutoff. Model/configuration selection uses balanced accuracy, then ROC-AUC, then declared order. Test rows are excluded from all selection.

| Model | Approval threshold | Validation accuracy | Validation balanced accuracy | Validation ROC-AUC |
|---|---:|---:|---:|---:|
| Logistic Regression | 0.756461 | 79.1469% | 75.4640% | 0.811535 |
| Decision Tree | 0.852941 | 74.4076% | 73.9062% | 0.793218 |
| Random Forest | 0.802911 | 71.6588% | 74.6810% | 0.817462 |
| Extra Trees | 0.774468 | 72.8910% | 73.5276% | 0.797633 |
| XGBoost | 0.778206 | 76.9668% | 75.2569% | 0.825467 |
| CatBoost | 0.819513 | 76.0190% | 75.9942% | 0.818081 |

Each comparison row uses that model's configuration and threshold selected by balanced accuracy. **Logistic Regression** has the highest accuracy in this six-row comparison (79.1469%); **CatBoost** has the highest balanced accuracy (75.9942%). Across all searched candidates, XGBoost's depth-4 candidate reached 83.2227% validation accuracy but only 74.4960% balanced accuracy, so it was not its retained configuration. All candidate scores are recorded in metadata. These validation numbers are used for selection and are not unbiased nested-CV estimates.

CatBoost was refitted on all 1,055 original training applications, then evaluated **once** on the 264 original test applications:

- Accuracy: **80.6818%** (213/264 correct).
- Balanced accuracy: **84.5432%**.
- ROC-AUC: **0.944440**.

Confusion matrix: **rows are actual outcomes; columns are predicted outcomes**.

| Actual outcome / Predicted outcome | Rejected | Approved |
|---|---:|---:|
| Rejected | 54 | 5 |
| Approved | 46 | 159 |

The original test applications were evaluated in earlier project work. They were held out from this run's model and threshold selection, but this is not a never-before-seen benchmark. The supplied split differs from the earlier project's random split, so old/new test results are not an identical-split comparison. Balanced accuracy weights the two outcome classes equally; it does not establish demographic fairness or suitability for lending.

Reproduction: fixed seed **42**, CPU, four worker threads. CatBoost winner: **200 iterations, depth 4, learning rate 0.05, L2 leaf regularization 5**, no file-writing or early stopping. XGBoost searched `(estimators, depth, learning rate)` = `(150, 2, .05)`, `(200, 3, .05)`, `(200, 4, .03)`. CatBoost searched `(iterations, depth)` = `(150, 3)`, `(200, 4)`, `(200, 5)`, each at learning rate .05 and L2 5. Full settings/default parameters, versions, dataset hash and every candidate's scores are saved in `models/credit_card_approval.metadata.json`. Non-finite default parameter values are strings such as `"nan"` in JSON; the fitted joblib pipeline preserves the actual values.

Train without executing the notebook:

```powershell
Set-Location 'C:\ML Project'
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe train.py
```

To train and refresh all notebook outputs in a **single run**, use this instead of the last command:

```powershell
.\.venv\Scripts\python.exe -m ipykernel install --sys-prefix --name creditlens --display-name 'CreditLens (.venv)'
.\.venv\Scripts\python.exe run_notebook.py
```

`train.py` defaults to originals only. Including synthetic rows is a separate explicit opt-in (`--include-synthetic --source-map PATH`) and refuses training without verified parent links. Do not infer those links from feature similarity. The CSV is never rewritten. Package additions are pinned in `requirements.txt`, including XGBoost 3.4.1 and CatBoost 1.2.10.

The old model and metadata were backed up before replacement at `models/backups/20261127T143349250020Z/` (and an earlier `pre_migration_*` safety copy); the old notebook is `models/backups/notebook_before_15000.ipynb`. The saved joblib contains the fitted pipeline, feature order, class labels, threshold and run metadata. `models/training_folds.csv`, `validation_predictions.csv`, `validation_comparison.csv`, and `final_test_predictions.csv` preserve audit evidence. Model serialization was checked with identical probabilities after reload. The executed notebook contains the data audit, all candidate results, six-model comparison, winners, final evaluation, labeled matrix and saved-model example.

The API and both frontends use the fitted artifact and saved threshold. Model identity, evaluation, data counts and comparison are read from artifact metadata. Explanations now use **exact single-reference Shapley contributions**, scoring all 512 subsets of nine raw inputs in one batch; this supports CatBoost and other trees without assuming coefficients. Reference = training numeric medians plus `owner=no`, `selfemp=no`. Contributions are approval-probability percentage points and add to the reference probability to reconstruct the prediction. They depend on that reference and can include unusual correlated-feature combinations; they are not causal effects or bank decision reasons. Imputation flags are preserved. What-if still calls the same backend for both applicants and uses the same saved threshold.

Verification: **27 Python tests passed, no skips**, including split/fold isolation, original-only audit counts, all six saved OOF metrics/threshold optima, winner selection, feature contract, threshold boundary, explanation additivity, API validation/units and Streamlit workflows. **6 frontend state tests passed**, Vite production build passed, `pip check` passed. The normal launcher started real FastAPI/Vite services. Live API/proxy checks verified CatBoost and threshold `0.8195131625146552` against the on-disk pipeline. Browser automation loaded the example, rendered nine explanation contributions, checked the six-model table and ran What-if Studio: **21.9290% -> 29.1183%**, **+7.1893 percentage points**, both Rejected, threshold **81.9513%**. This is an illustration, not an income recommendation. Runtime evidence is saved in `models/live_verification.json` and launcher logs. Shutdown was verified using the normal `-Stop` command; no services were left running.

Limitations: synthetic lineage/generation could not be verified and those rows were excluded. Comprehensive mobile, assistive-technology, and hands-on Q/Ctrl+C/browser-auto-open checks were not repeated in this training task. See earlier launcher history for prior coverage. No new test tuning or second final evaluation was performed during verification; tests audit saved OOF evidence and exercise inference.

Launch CreditLens from any PowerShell directory:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\ML Project\Start-CreditLens.ps1"
```


## Archived project history before the 2026-11-27 training update

Earlier model results and instructions below are historical and superseded by the current training update above.

## Purpose and working agreement

Beginner learning project predicting recorded credit-card application outcomes: `card` maps `yes` to approved (1) and `no` to rejected (0). Predictions do not establish whether historical decisions were fair or appropriate.

Explain the purpose and new syntax before implementation. Preserve existing notebook cells and saved results. Use the existing `.venv`; explain any necessary installation.

The latest 2026-11-13 request authorized CreditLens: a local React/Vite frontend and small FastAPI wrapper around the existing backend, with the working Streamlit app preserved as an alternative. Keep all ML calculations in Python. Do not deploy, retrain, change the threshold, modify the dataset, or duplicate preprocessing/prediction logic.

## Files and environment

| File | Purpose |
|---|---|
| `credit_card_approval.ipynb` | Saved experiments, final test evaluation, model restoration, coefficient explanation, and artifact save/load checks |
| `AER_credit_card_data.csv` | Original local data: 1,319 rows and 12 columns |
| `predict.py` | Reusable prediction, individual score-explanation, and what-if functions, plus runnable examples |
| `test_what_if.py` | Eight regression tests for what-if comparisons and compatibility |
| `app.py` | Local Streamlit applicant form, prediction, explanation chart, and hypothetical comparison |
| `test_app.py` | Seven Streamlit AppTest workflow tests using the actual saved backend |
| `requirements.txt` | Pinned ML, Streamlit/chart, and local API/test dependencies |
| `api.py` | Stateless local FastAPI wrapper; API income is annual USD |
| `test_api.py` | Seven real-backend HTTP integration tests |
| `frontend/` | CreditLens React/Vite source, responsive styling, lockfile, and six state tests |
| `README.md` | CreditLens setup, launch, API units, verification, and Streamlit alternative |
| `.streamlit/config.toml` | Loopback-only server, disabled usage telemetry, restrained light theme |
| `models/credit_card_approval.joblib` | Fitted final pipeline, saved threshold, ordered input columns, and class labels |
| `models/credit_card_approval.metadata.json` | Versions used to save the artifact |
| `.venv/Scripts/python.exe` | Existing project Python interpreter |

Absolute artifact paths:

- `C:\ML Project\models\credit_card_approval.joblib`
- `C:\ML Project\models\credit_card_approval.metadata.json`
- `C:\ML Project\predict.py`

Recorded versions: Python 3.14.6; scikit-learn 1.9.1; pandas 3.1.0; NumPy 2.5.4; joblib 1.6.0.

## Data preparation and validation

- Excluded `expenditure` and `share` because of potential outcome leakage.
- Ages below 1 become missing values; seven such records exist in the source CSV.
- Original split: `test_size=0.20`, `random_state=42`, `stratify=y`.
- Training: 1,055 rows (237 rejected, 818 approved). Test: 264 rows (59 rejected, 205 approved).
- Numerical columns: `reports`, `age`, `income`, `dependents`, `months`, `majorcards`, `active`.
- Numerical preprocessing: median imputation followed by `StandardScaler`.
- Categorical columns: `owner`, `selfemp`; encoder settings: `drop="if_binary"`, `handle_unknown="ignore"`.
- Preprocessing stays inside each model pipeline and is fitted within each cross-validation fold.
- Validation: `StratifiedKFold(n_splits=5, shuffle=True, random_state=42)` using training data only.
- The prediction wrapper rejects missing/unexpected fields and categorical misspellings. Numerical missing values (`None`/`NaN`) use saved imputation. Numerical strings, booleans, and infinities are rejected. Integer-coded inputs must be nonnegative whole numbers; `majorcards` is restricted to 0 or 1. These are current wrapper rules, not proof of universal domain bounds.

## Completed training experiments

Metrics below are pooled out-of-fold results on training rows, rounded; they are not test results. The notebook also preserves original fold-averaged logistic-regression metrics.

| Approach | Accuracy | Balanced accuracy |
|---|---:|---:|
| Original logistic regression | 85.5% | 71.0% |
| Logistic regression, balanced class weights | 80.1% | 75.8% |
| Original logistic regression, threshold 0.80 | 76.9% | 76.7% |
| Decision tree | 84.1% | 68.9% |
| Original random forest | 84.8% | 68.0% |
| Random forest, balanced class weights | 79.7% | 73.7% |

Logistic approval thresholds 0.50, 0.60, 0.70, 0.80, and 0.90 were explored using training OOF probabilities only.

Decision tree: `max_depth=4`, `min_samples_leaf=10`, `random_state=42`.
Random forest: `n_estimators=200`, `max_depth=4`, `min_samples_leaf=10`, `max_features="sqrt"`, `bootstrap=True`, `class_weight=None`, `random_state=42`. The balanced-forest experiment changed only `class_weight` to `"balanced"`.

## Selected final approach and executed test evaluation

Selected approach: original logistic regression pipeline, `LogisticRegression(max_iter=1000)`, `class_weight=None`, with the original preprocessing. Main metric: balanced accuracy.

**Approval threshold is fixed at 0.80.** Apply `(approval_probability >= saved_threshold).astype(int)`; do not use the classifier's default `predict()` cutoff.

`final_model` was cloned from the verified original `model` and fitted on `X_train` and `y_train` only. The approval probability column was explicitly selected using class 1 in `classes_`, whose ordering was verified as `[0, 1]`.

The selected approach has already been evaluated on the held-out test set:

| Test metric | Result |
|---|---:|
| Accuracy | 0.754 (75.4%) |
| Balanced accuracy (main metric) | 0.733 (73.3%) |
| ROC-AUC, using approval probabilities | 0.793 |

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Rejected (0) | 0.466 | 0.695 | 0.558 | 59 |
| Approved (1) | 0.898 | 0.771 | 0.829 | 205 |

Confusion matrix: rows actual, columns predicted; labels `[0, 1]`:

```text
[[ 41  18]
 [ 47 158]]
```

These are executed results, not estimates or expectations. The test set is no longer unseen. Do not use it to tune thresholds, settings, model choice, or what-if scenarios. Do not rerun test evaluation as part of the next task.

## Model persistence and reusable prediction

The artifact dictionary contains:

- `model`: fitted final preprocessing/classifier pipeline.
- `threshold`: 0.80.
- `feature_columns`: `reports`, `age`, `income`, `owner`, `selfemp`, `dependents`, `months`, `majorcards`, `active`, in that order.
- `class_labels`: `{0: "Rejected", 1: "Approved"}`.

The fitted object was initially lost when its temporary kernel ended. With explicit authorization, the identical pipeline was restored on the original training split solely for explanation, without another test evaluation. That restored pipeline was then saved in the artifact. Reuse the artifact rather than refitting. Live kernel state can disappear after restarting VS Code; the artifact preserves the fitted model.

Save/load verification passed on `X_train.head(5)`: approval probabilities were exactly identical and saved-threshold predictions matched. This was a serialization check, not a performance evaluation.

`predict_application(applicant)` in `predict.py` loads the artifact relative to the script location, validates/cleans raw input, preserves saved column order, selects class-1 probability via `classes_`, and returns `approval_probability`, `predicted_label`, `predicted_outcome`, and `threshold`.

The example is the actual training applicant at CSV index 647:

```python
{"reports": 2, "age": 30.75, "income": 2.315, "owner": "no",
 "selfemp": "no", "dependents": 1, "months": 17, "majorcards": 1, "active": 8}
```

Executed output: approval probability `0.18450547250047958`, label `0`, outcome `Rejected`, threshold `0.8`. It exactly matched direct saved-pipeline prediction. Missing-field errors, invalid categories, numerical validation, age cleaning, and execution outside the project directory were verified.

## Completed explainability

Global coefficients and fitted encoder reference groups are saved in the notebook. Class ordering and feature/coefficient alignment were verified. Strongest positive coefficient: `active` (+0.835102); strongest negative: `reports` (-2.549148). Numerical coefficients correspond to a one-training-standard-deviation increase after imputation. Binary retained categories are `yes`, with `no` as the dropped reference for both `owner` and `selfemp`.

`explain_application(applicant)` shares the original validation and cleaning with `predict_application`. It returns raw and processed inputs, coefficients, individual score contributions, directions, fitted references, imputation flags/reasons/substituted values, the separate intercept, and the three largest positive and negative contributions.

Each contribution is `transformed_value * coefficient`. For the example:

- Intercept: `1.2050527300113947`.
- Contributions sum: `-2.691168317152462`.
- Reconstructed score: `-1.4861155871410672`, matching `decision_function`.
- Sigmoid probability: `0.18450547250047958`, matching prediction.
- Largest positive contributions: `active` (+0.124795), `majorcards` (+0.068644), `months` (+0.030530).
- Largest negative contributions: `reports` (-2.717413), `income` (-0.221697), `dependents` (-0.004756).

Numerical contributions are relative to training means after imputation and scaling; binary contributions are relative to dropped categories. Zero contribution at one input does not imply universal irrelevance. Contributions describe terms in the model's score, not causal effects, bank rejection reasons, or probability-point changes. Use wording such as "model predicts rejected". Flag imputed values so they are not presented as known applicant facts. The earlier definitions review left script prose stale; the what-if implementation now points that prose to the verified definitions below. Existing validation rules are preserved.

PowerShell examples, runnable from any terminal folder:

```powershell
& "C:\ML Project\.venv\Scripts\python.exe" "C:\ML Project\predict.py"
& "C:\ML Project\.venv\Scripts\python.exe" "C:\ML Project\predict.py" --explain
```

## Verified input definitions and sources

Sources:

1. [AER CreditCard documentation](https://search.r-project.org/CRAN/refmans/AER/html/CreditCard.html).
2. [Greene's original variable descriptions, Table F21.4](https://pages.stern.nyu.edu/~wgreene/Text/tables/tablelist5.htm).
3. [Original Table F21.4 data](https://pages.stern.nyu.edu/~wgreene/Text/tables/TableF21-4.txt).
4. [AER CSV export used for an additional comparison](https://vincentarelbundock.github.io/Rdatasets/csv/AER/CreditCard.csv).

Local files had no separate source data dictionary. All 1,319 CSV rows were compared with the original Greene table. After mapping column names and numeric indicators to yes/no, and excluding the original unused `Inc_per` column, the data matched in row order within floating-point precision. The AER CSV export also matched. Definitions and units come from documentation, not inference from ranges or column names.

| Input | Documented meaning | Unit / coding | Observed CSV values and caveats |
|---|---|---|---|
| `reports` | Count of major derogatory credit-history reports | Report count | Whole numbers 0-14; lookback period and detailed derogatory-report criteria are not established by the consulted sources |
| `age` | Applicant age, years plus twelfths | Years; one month is 1/12 year | 0.1666667-83.5; seven suspicious values below 1 become missing under our cleaning rule |
| `income` | Annual income | USD 10,000 units | 0.21-13.5; `2.315` means USD 23,150 per year |
| `owner` | Whether the individual owns their home | `"yes"` / `"no"` | Both categories occur; original source codes ownership as 1 and nonownership/renting as 0 |
| `selfemp` | Whether the individual is self-employed | `"yes"` / `"no"` | Both categories occur |
| `dependents` | AER favors dependent count; Greene describes an offset of one | Count, interpretation disputed | Whole numbers 0-6; unresolved, do not add or subtract one |
| `months` | Duration at current residential address | Months | Whole numbers 0-540; not employment duration or credit-history length |
| `majorcards` | Documented as count of major credit cards held | Count in documentation; observed binary coding | Only 0/1 in local CSV and original data; whether 1 means exactly one or at least one is unverified |
| `active` | Count of credit accounts recorded as active | Account count | Whole numbers 0-46; not documented as exclusively credit cards; detailed active-account criteria are unverified |

Observed ranges are not universal domain limits or validated what-if bounds. Sources do not establish gross versus net income, individual versus household income, or a price-adjustment basis. Do not infer additional units or meanings.

Unresolved issues to retain explicitly:

- `dependents`: Greene states `1 + number of dependents`; AER questions this and favors the unshifted count. Keep current encoded values; do not silently reinterpret or recode.
- `majorcards`: documentation calls it a count, but original data and this CSV contain only 0/1. Do not claim 1 means exactly one or at least one, or change validation to allow arbitrary counts without resolving this ambiguity.

## Completed what-if analysis (2026-11-13)

Implemented `what_if_application(applicant, changes)` in `predict.py`. It compares the existing applicant with a hypothetical version containing only the supplied changes. `applicant.copy()` creates a separate dictionary; `modified.update(changes)` replaces just the supplied fields. Neither caller dictionary is changed.

- `changes` must be a dictionary; unknown names raise a clear error before any comparison.
- Both original and modified applications use `_prepare_application`, the existing validation and cleaning helper. An invalid original cannot be silently repaired by the changes.
- Both predictions call `predict_application`; the already loaded fitted artifact supplies the pipeline and threshold. There is no separate hardcoded threshold.
- Results contain `changes` (raw original/updated values), `original` and `updated` prediction dictionaries, `probability_change_percentage_points`, `label_changed`, and `threshold`.
- The probability difference is `(updated probability - original probability) * 100`, in percentage points, not a relative percentage increase.
- `imputed_fields` lists numerical fields requiring saved median substitution for each application, including ages below 1. Missing raw values become JSON `null`; supported NumPy/Real scalar inputs become JSON-compatible values. Supplied fields are reported even if their values are unchanged.
- `interpretation` describes hypothetical model predictions, not causal effects, financial advice, or guaranteed real approval. There are no automatic recommendations to change personal attributes or open accounts.
- The function has no interactive input or printing and can later be called by a webpage. No webpage was built.
- Script documentation now uses the verified annual income units and points to the unresolved encoding notes. Existing validation was not broadened or tightened.

The existing default prediction and `--explain` example remain available. Added mutually exclusive `--what-if` mode, using the same actual training applicant at CSV index 647. Only income is hypothetically changed from `2.315` (USD 23,150 annually) to `3.0` (USD 30,000 annually). This example was not selected to cross a threshold and is not an income recommendation.

Exact PowerShell command, usable from any terminal folder:

```powershell
& "C:\ML Project\.venv\Scripts\python.exe" -B "C:\ML Project\predict.py" --what-if
```

Actual executed output:

```json
{
  "changes": {
    "income": {"original": 2.315, "updated": 3.0}
  },
  "original": {
    "approval_probability": 0.18450547250047958,
    "predicted_label": 0,
    "predicted_outcome": "Rejected",
    "threshold": 0.8
  },
  "updated": {
    "approval_probability": 0.2068678571633133,
    "predicted_label": 0,
    "predicted_outcome": "Rejected",
    "threshold": 0.8
  },
  "probability_change_percentage_points": 2.2362384662833716,
  "label_changed": false,
  "threshold": 0.8,
  "imputed_fields": {"original": [], "updated": []},
  "interpretation": "Hypothetical changes in the model's prediction, not causal effects, financial advice, or guaranteed real-world approval. Imputed fields use saved training medians, not known applicant facts."
}
```

### Verification

Using the existing `.venv`, all eight tests in `test_what_if.py` passed:

1. Empty changes preserve both predictions exactly and return zero probability difference.
2. The income scenario agrees exactly with direct `predict_application` calls, calculates percentage points correctly, leaves both input dictionaries unchanged, and serializes with `json.dumps(..., allow_nan=False)`.
3. Numerical strings, booleans, infinities, invalid integer encodings/categories, and unknown change names are rejected without mutating the applicant.
4. Invalid, missing, and unexpected original fields are rejected even if changes could repair them.
5. Non-dictionary applicants and changes produce clear type errors.
6. Missing values (`None`, NaN, pandas NA), NumPy missing values, and age cleaning keep existing prediction behavior, flag imputation, preserve the raw input, and serialize as strict JSON.
7. Supported NumPy/Fraction numbers, several simultaneous changes, and supplied-but-unchanged fields work correctly.
8. Existing individual explanations still match prediction and pass their score/probability reconstruction checks.

Run the checks from the project directory:

```powershell
Set-Location "C:\ML Project"
& ".\.venv\Scripts\python.exe" -B -m unittest -v test_what_if
```

The `--what-if` CLI was executed separately to capture the actual output above. Saved-model, metadata, notebook, and dataset SHA-256 checks confirmed they were unchanged. No installation, refitting, threshold change, test-set evaluation, or tuning was performed.

### Remaining issues and later work

- `dependents`: conflicting source interpretations remain unresolved; preserve existing values without adding/subtracting one.
- `majorcards`: count wording versus observed 0/1 coding remains unresolved; preserve existing binary validation without assuming what 1 means.
- Existing wrapper rules are not validated real-world scenario bounds; this task retains them. Large or unusual hypothetical changes may be outside representative training inputs.
- The subsequent local Streamlit phase now consumes these returned dictionaries; see below.


## Completed local Streamlit interface (2026-11-13)

The latest request authorized building the local webpage. `app.py` calls the existing `predict_application(applicant)`, `explain_application(applicant)`, and `what_if_application(applicant, changes)` functions without modifying `predict.py`. All cleaning, imputation, preprocessing, probability calculations, label decisions, and comparisons remain in the existing backend. The saved threshold is read from that artifact, never separately configured by the interface.

### Interface and state behavior

- A nine-input applicant form uses readable labels and source-based help. Numerical fields can be blank for saved median imputation. Categories are the fitted yes/no choices; major cards preserves 0/1 or missing. Existing validation handles invalid submissions, with readable errors and no displayed stack traces.
- Annual income is entered in USD. The `to_model_units` adapter divides by 10,000 exactly once at each submission boundary, for either a baseline or a scenario subset. Display conversion goes the other direction only to format saved values; it never modifies the stored baseline.
- Dependents retains the recorded value without offset adjustment. Major cards explicitly retains the unresolved 0/1 code, without claiming whether 1 means exactly one or at least one.
- **Load example applicant** fills the form with the existing CSV-index-647 example; it does not submit or overwrite a baseline. The form displays its annual income as USD 23,150.
- **Predict application** calls prediction and explanation. Only after both succeed does the app save a copy as the new baseline in `st.session_state`, Streamlit's per-session memory dictionary. Successful submission clears all previous scenario results and scenario input widgets. Invalid baseline submissions preserve the last successful baseline, clearly labelled as such.
- Prediction displays `Model prediction: Approved/Rejected`, the model probability as a percentage, and the saved threshold. Missing-value notices use explanation flags, reasons, and saved median substitutes, with annual-USD formatting for income. Ages below 1 are explicitly reported as treated as missing.
- The horizontal contribution chart uses the backend's individual signed contributions, with a zero reference line, readable feature labels, a legend, and tooltips. It labels units as model log-odds score contributions, not probability-point changes. It displays the largest positive/negative contributions and separate intercept, and explains the training-mean and dropped-category references.
- The what-if tab allows zero, one, or several selected inputs. Scenario defaults come from the last successful baseline in display units. **Compare scenario** calls only the reusable what-if backend. It shows both probabilities and labels, percentage-point difference, label-change status, threshold, imputed fields, and a table of exactly the supplied fields, including whether each value actually differs.
- Running a scenario never overwrites the baseline. An invalid scenario removes a previous comparison rather than showing stale success. Draft edits are explicitly distinguished from the last submitted result. Empty selections compare the baseline with itself.
- A compact expandable model-information section reports the recorded test accuracy (75.4%), balanced accuracy (73.3%), ROC-AUC (0.793), data/split sizes, saved threshold, and documented limitations. These overall metrics are explicitly distinguished from individual probabilities. They are transcribed from existing project records, with no evaluation rerun.
- All model results are educational historical-data estimates, not bank decisions, causal effects, financial advice, or guaranteed approval. No automatic recommendations are made to change attributes or open accounts.

### Local operation and privacy

Applicant dictionaries and results stay only in the current session's memory. The app has no applicant file writes, disk caching, external API calls, or external assets. Session values can disappear on disconnect/restart; this is not persistent storage. Separate sessions were tested to have separate baselines.

`.streamlit/config.toml` binds to `127.0.0.1`, disables usage-statistics collection, uses system sans-serif fonts, disables source-file watching, and suppresses detailed browser error traces. No Site registration, publication, hosting, or deployment was performed. Use the project directory when launching so its local configuration is loaded.

### Environment and exact launch instructions

Streamlit was not previously installed and no dependency file existed. Added `requirements.txt`, preserving the existing ML versions: NumPy 2.5.4, pandas 3.1.0, SciPy 1.18.1, scikit-learn 1.9.1, and joblib 1.6.0. Installed Streamlit **1.67.0** and Altair **6.3.0** plus their dependencies into the existing `.venv`, and pinned these two UI versions after verification. No existing ML package was upgraded. Python remains 3.14.6.

Dependencies are already installed in this environment. To reproduce installation if needed:

```powershell
Set-Location "C:\ML Project"
& "C:\ML Project\.venv\Scripts\python.exe" -B -m pip install -r "C:\ML Project\requirements.txt"
```

Launch the local app in PowerShell:

```powershell
Set-Location "C:\ML Project"
& "C:\ML Project\.venv\Scripts\python.exe" -B -m streamlit run "C:\ML Project\app.py" --server.address=127.0.0.1 --server.headless=true --browser.gatherUsageStats=false
```

Open `http://127.0.0.1:8501` in a browser (or the local URL printed by Streamlit). The server stays in the terminal; stop it with Ctrl+C. It does not automatically open a browser.

Example workflow:

1. Click **Load example applicant**, then **Predict application**. The model probability is **18.4505%**, label **0 / Rejected**, threshold **80%**.
2. In **What-if comparison**, select **Annual income (USD)** and enter **30000**, then **Compare scenario**.
3. The updated probability is **20.6868%**, change **+2.2362 percentage points**, updated label **0 / Rejected**, label changed **No**. The submitted-change table shows USD 23,150/year to USD 30,000/year. These reproduce the existing backend's exact results recorded above; the scenario does not need to cross the threshold.

### Checks performed and verification limits

All **15 tests passed** with the existing virtual environment: all eight original `test_what_if.py` tests and seven new `test_app.py` integration tests. The new tests use Streamlit's AppTest API with the actual saved backend and cover:

1. Example load/submission, probability and explanation agreement, horizontal bar-chart specification and log-odds axis label, exact income-only backend comparison, displayed probabilities/difference, USD change table, and unchanged baseline.
2. Successful new baseline clears previous scenario results/selection and resets defaults to the new applicant.
3. Invalid baseline input shows useful validation and retains the last successful applicant/prediction.
4. Invalid scenario input clears the prior scenario result while preserving the baseline.
5. Blank income and age below 1 display understandable imputation notices; scenario imputation lists match the backend.
6. Empty comparisons and simultaneous income/category/code changes agree with the existing what-if function.
7. Initial required-category validation, exactly nine form inputs, and separation of independent sessions.

Run all checks:

```powershell
Set-Location "C:\ML Project"
& "C:\ML Project\.venv\Scripts\python.exe" -B -m unittest discover -v
& "C:\ML Project\.venv\Scripts\python.exe" -B -m pip check
```

`pip check` returned **No broken requirements found**. A real temporary loopback-only Streamlit server was started successfully on a free local port; `/_stcore/health` returned HTTP 200 with `ok`, and `/` returned HTTP 200 with the HTML page. The local configuration values were checked at runtime. The owned smoke-test server was stopped afterward; launch using the command above when ready.

AppTest verified the form/explanation/scenario workflows and chart specification. No browser-based visual inspection, screenshot review, or responsive-layout testing was available; appearance and actual browser rendering remain to be reviewed locally. The tests are not a claim of browser visual verification. AppTest prints its usual missing-ScriptRunContext warning in its simulated environment; no app exceptions occurred in the passing tests.

Saved model, model metadata, dataset, and notebook SHA-256 hashes still match the previous verified values. `predict.py` and `test_what_if.py` were not edited during the Streamlit phase. No model fitting, threshold change, held-out performance evaluation, test-set tuning, dataset modification, deployment, or publishing occurred.

Files added in this phase: `app.py`, `test_app.py`, `requirements.txt`, `.streamlit/config.toml`. File updated: `PROJECT_STATUS.md`. Environment change: installed the recorded UI dependencies in `.venv`.

Remaining dataset issues are unchanged: dependents has conflicting source definitions; majorcards count semantics are unresolved; input ranges do not establish universal real-world bounds. The interface preserves these limitations in help text and model information.


## Completed CreditLens React/FastAPI application (2026-11-13)

The latest request transformed the presentation into **CreditLens ? Understand the prediction.** Added a React frontend using Vite and a small FastAPI wrapper. The prior Streamlit app remains an unchanged alternative entry point. There was no deployment, training, threshold adjustment, dataset change or test-set evaluation/tuning.

### Architecture and implementation

- `api.py` loads the existing `predict` module, so the saved pipeline is still loaded and used in Python. `/api/analyse` calls `predict_application` and `explain_application`; `/api/what-if` calls `what_if_application`. No model logic is copied into JavaScript or the API.
- `GET /api/model` returns the threshold from the saved artifact and presentation facts transcribed from these verified local records: AER CreditCard, 1,319 rows, 1,055 training, 264 held-out test; test accuracy 0.754, balanced accuracy 0.733, ROC-AUC 0.793. This does not rerun evaluation.
- API request income is **annual actual USD**. `model_units()` copies the request dictionary and divides income by 10,000 once per application/change object before the existing functions run. React sends annual USD unchanged. Returned backend explanations and changed-field values keep the existing model units; React multiplies returned income only to format annual-USD display values.
- Request envelopes use raw dictionary values without coercing numerical strings or booleans. Existing validation is authoritative. Invalid inputs return readable HTTP 422 errors. Malformed request errors avoid echoing request bodies. Unexpected model-operation failures return a generic HTTP 500 message.
- The API is stateless: each scenario sends the successful baseline plus explicitly selected changes. All applicant data is transient browser/server memory. There are no applicant disk writes, localStorage/sessionStorage, external APIs, analytics or external fonts. Launch commands disable Uvicorn access logs; the app does not log request bodies.
- Browser origins are restricted to `http://127.0.0.1:5173` and `http://localhost:5173`; other explicit origins receive 403. Response headers include `Cache-Control: no-store`. Both servers bind only to loopback. Vite proxies `/api` to the local Python API.

### Presentation and interactions

- Navy background, layered slate panels, teal accents, restrained amber for negative outcomes, compact CreditLens branding and an educational-model note. System typography and local SVG icons avoid external assets.
- Balanced desktop form/results columns; responsive stacking below 850px and mobile adjustments below 560px. Includes labelled fields, keyboard focus indicators, a skip link, focusable help tooltips, status/error announcements, and reduced-motion handling.
- The nine inputs are grouped as Applicant profile, Credit record, and Household & residence. Annual income uses actual USD; recorded dependents and majorcards uncertainties remain explicit. Blank numerical values retain saved median imputation behavior.
- **Load example** fills the draft from the documented CSV-index-647 applicant exposed by the API. **Reset** clears the workspace. **Analyse application** submits the captured applicant and displays actual prediction/explanation responses.
- Prediction uses an explicit model label, two-decimal probability, saved threshold, and a probability bar with a visible threshold marker. Probability is never called model accuracy or confidence.
- Explanation uses all actual backend contributions in a signed horizontal chart with labels, precise tooltips, log-odds units, separate intercept and backend-derived strongest positive/negative associations. It explains references, noncausal interpretation and any imputed values/substitutions.
- The what-if studio supports zero, one or multiple selected fields, backend comparison, probabilities, percentage-point difference, both decisions/labels, label-change flag, threshold, imputation notes and exact changed-field table. Supplied unchanged values are marked. It does not recommend personal changes or opening accounts.
- React state keeps the draft separate from the successful submitted baseline. A visible banner marks unsubmitted edits; an expandable baseline lists the values that generated the displayed results. Scenarios preserve this baseline. Only a successful new baseline clears previous comparisons, selections and scenario defaults.
- Request IDs prevent late responses from restoring reset results or stale scenarios after a new submission. Failed baseline requests keep the previous successful baseline; failed scenarios remove old comparisons. Purposeful empty, loading, validation and connection-error/retry states are implemented.
- Model details are compact and expandable, with overall evaluation metrics clearly separated from applicant probabilities, the saved operating threshold explanation and documented limitations.

### Runtime and dependencies

Verified existing **Node.js 24.16.0** and **npm 11.13.0**. PowerShell blocks `npm.ps1`; use **npm.cmd** (verified working) without changing execution policy. Vite's installed runtime requirement is Node 20.19+ or 22.12+ compatible versions; the available runtime satisfies it.

The existing `.venv` is used. Added pinned **FastAPI 0.162.5**, retained **Uvicorn 0.54.0** and **httpx 0.28.1**, and installed FastAPI's dependencies. Existing ML and Streamlit pins remain unchanged. Frontend dependencies are pinned to **React/React DOM 19.3.1**, **Vite 8.3.8**, and **@vitejs/plugin-react 6.3.0**, with `frontend/package-lock.json` for reproducibility. npm installation reported zero vulnerabilities; `pip check` reported no broken requirements.

### Setup and launch (PowerShell)

Dependencies are already installed here. To reproduce setup:

```powershell
Set-Location "C:\ML Project"
& "C:\ML Project\.venv\Scripts\python.exe" -B -m pip install -r "C:\ML Project\requirements.txt"
Set-Location "C:\ML Project\frontend"
npm.cmd ci
```

Terminal 1 ? Python API:

```powershell
Set-Location "C:\ML Project"
& "C:\ML Project\.venv\Scripts\python.exe" -B -m uvicorn api:app --host 127.0.0.1 --port 8000 --no-access-log
```

Terminal 2 ? React frontend:

```powershell
Set-Location "C:\ML Project\frontend"
npm.cmd run dev
```

Open **http://127.0.0.1:5173**. Keep both terminals running; Ctrl+C stops each server. Ports 8000 and 5173 must be available; Vite intentionally does not choose a different port. Start the API first. No servers were left running after verification.

The existing Streamlit launch command above is still valid (`http://127.0.0.1:8501`). Full setup, API contract and alternative launch instructions are also in `README.md`.

### Checks performed

- **22 Python tests passed**: all 15 existing backend/Streamlit tests plus seven `test_api.py` HTTP integration tests with the real saved model. New checks cover exact prediction and explanation agreement, single income conversion, threshold reuse, empty changes, input immutability, invalid/raw types, unknown fields, invalid originals, safe malformed-request errors, imputation, origin restrictions, no-store headers and generic internal failures.
- **Six frontend state tests passed**, covering annual-USD request values, blank inputs, draft/result separation, scenario baseline preservation, clearing old comparisons on successful submission, reset and stale-response rejection, and failed-request behavior. These treat model responses as opaque; they do not fabricate predictions or explanations.
- **`npm.cmd run build` passed** and produced local build assets. This was a build check, not deployment.
- **`pip check` passed**, and npm installation audited its dependencies with zero vulnerabilities reported.
- A real loopback-only Uvicorn API and Vite dev server were started together. The Vite page and transformed React module returned HTTP 200. Requests through the actual Vite proxy reached FastAPI, using the allowed frontend origin. Both explanation reconstruction checks passed; successful responses included no-store headers. Both owned servers were stopped afterward.
- Live proxy example: annual USD **23,150 ? 30,000** returned approval probabilities **0.18450547250047958 ? 0.2068678571633133**, change **+2.2362384662833716 percentage points**. Both model predictions remained label **0 / Rejected**. This reproduces **18.4505% ? 20.6868%, +2.2362 pp** before display rounding. CreditLens intentionally displays **18.45% ? 20.69%, +2.24 pp** while retaining full response precision.
- SHA-256 comparisons confirmed the saved model, metadata, dataset, notebook, `predict.py`, `app.py`, `test_app.py` and `test_what_if.py` are unchanged from the start of this phase.

Commands to repeat the automated checks:

```powershell
Set-Location "C:\ML Project"
& "C:\ML Project\.venv\Scripts\python.exe" -B -m unittest discover -v
& "C:\ML Project\.venv\Scripts\python.exe" -B -m pip check
Set-Location "C:\ML Project\frontend"
npm.cmd test
npm.cmd run build
```

### Verification limits and remaining issues

No browser-control tools were available, so desktop/mobile visual inspection, real browser interactions, responsive screenshots and assistive-technology checks remain pending. HTTP integration, state tests and successful compilation do not substitute for visual/browser QA. The installed Starlette TestClient emits a deprecation notice for its existing httpx integration, and Streamlit AppTest emits its usual simulated-context warning; all tests still pass.

Existing dataset uncertainties remain: dependents offset definitions conflict, majorcards count semantics are unresolved, income basis is partly unspecified, and observed ranges are not universal scenario bounds. The new UI preserves these limitations. The API is a loopback development service, not a deployed or authenticated public service.

Files added: `api.py`, `test_api.py`, `README.md`, `.gitignore`, `frontend/package.json`, `frontend/package-lock.json`, `frontend/vite.config.js`, `frontend/index.html`, `frontend/public/favicon.svg`, `frontend/src/main.jsx`, `frontend/src/App.jsx`, `frontend/src/fields.js`, `frontend/src/state.js`, `frontend/src/api.js`, `frontend/src/styles.css`, `frontend/tests/state.test.js`. Updated: `requirements.txt`, `PROJECT_STATUS.md`. Generated/installed locally: frontend `node_modules/` and `dist/` (ignored), and API dependencies in `.venv`.


## CreditLens layout polish (2026-11-13)

- Moved the What-if studio out of the results column into a full-width section immediately below the main applicant/results grid. This avoids an empty left column alongside the studio. Existing mobile breakpoints still stack the applicant/results grid, and scenario inputs retain their single-column mobile layout.
- Comparison outcomes now display only Approved or Rejected, without the internal numeric label suffix. Backend label values and label-change calculations remain unchanged.
- Probability change uses a single unit: for example, **+2.24 percentage points**. Removed the duplicate `pp` wording; retained the existing signed, two-decimal display formatter and full-precision calculation.
- Preserved the visual theme, input validation, API requests, reducer, baseline/scenario behavior, saved model, Python backend and Streamlit alternative. No model changes or deployment were made.

Changed files: `frontend/src/App.jsx`, `frontend/src/styles.css`, `PROJECT_STATUS.md`. The local build regenerated ignored frontend `dist/` assets.

Verification: all **6 existing frontend tests passed** (`npm.cmd test`), including input handling, baseline preservation, clearing scenarios on successful new submission, reset and stale-response behavior. **`npm.cmd run build` passed**. Source inspection confirmed the studio is a sibling after the main grid, numeric label suffixes are removed, and the probability-change unit appears only once. No new tests were added for these presentation-only edits.

Verification limit: browser-control tools were unavailable, so actual desktop/mobile visual inspection and browser interaction remain pending. Successful compilation and state tests do not constitute visual verification. Existing local launch commands are unchanged.


## CreditLens Windows launcher and responsive review (2026-11-14)

The 2026-11-14 request authorized a local Windows launcher, responsive layout fixes, documentation and existing checks. Current implementation was confirmed by reading this status, README, API/backend, React components, styles, field/state code, Vite configuration and tests before editing.

### Completed work

- Added `Start-CreditLens.ps1` for Windows PowerShell 5.1+. Paths resolve from `$PSScriptRoot`, independent of the terminal folder. It uses the existing `.venv` and `npm.cmd`; checks required files/dependencies, Vite-compatible Node and both fixed ports; and imports the existing API/model as a preflight check without fitting or performance evaluation.
- Starts hidden, loopback-only FastAPI and Vite processes. Waits for HTTP 200 plus expected health/page content from the backend, frontend and proxied health route before opening a browser. Missing prerequisites, occupied ports, early/runtime exits and readiness timeout produce clear errors and nonzero exit status. Startup logs live in a unique temporary folder; log tails appear on failure. No installs or deployment occur during launch.
- Tracks and cleans up its own server process trees, including npm children. Supports `-NoBrowser`, auto-cleaning `-SmokeTest`, configurable `-StartupTimeoutSeconds`, and `-Stop` from another terminal in the same Windows session. A workspace-specific Windows event handles shutdown without storing PIDs or applicant information on disk. The interactive loop also supports Q/Ctrl+C; forced termination of the launcher can bypass cleanup.
- Responsive review fixed tablet forms squeezing long field/options into three columns; uses two columns and full-width long fields. Mobile selects use 16px text. Narrow phones use one form column, wrapped headers/results, stacked contribution labels and summary cards, and tooltips anchored within fields. Submitted-baseline details expand in normal flow on mobile. Grid children can shrink and long returned values wrap.
- Preserved the existing desktop theme and full-width What-if studio below the main grid. Scenario inputs become one column on mobile. Comparison overflow stays inside a keyboard-focusable, named scroll region. Only presentation markup/CSS changed in React; input parsing, requests, state and validation remain untouched.
- README now includes exact setup, launch, readiness, logs, troubleshooting and shutdown commands; optional modes; manual two-terminal fallback; and verification limits. Earlier dated launch instructions above describe the prior implementation; README and this section describe the current launcher.

### Verification and preserved files

- All **22 existing Python tests passed** (`.venv\Scripts\python.exe -B -m unittest discover -v`). **pip check passed** with no broken requirements. Existing Starlette/httpx deprecation and Streamlit simulated-context warnings remain nonfatal.
- All **6 existing frontend state tests passed** (`npm.cmd test`). **Frontend production build passed** (`npm.cmd run build`); generated local `frontend/dist` only, with no deployment.
- Real launcher readiness smoke test passed from `C:\`, outside the project path containing a space: backend health, frontend HTML and proxied health returned HTTP 200. Both process trees were stopped afterward. Final `-Stop` verification confirmed shutdown and release of ports 8000/5173. Occupying each port separately produced exit 1 and identified that port without stopping its existing listener. A temporary launcher copy without `.venv` produced exit 1 with setup guidance. An intentional failure of the owned backend produced exit 1, identified FastAPI, printed service log tails and cleaned up the frontend. Inactive `-Stop` produced the expected clear error and exit 1. Final smoke-test mode and PowerShell syntax parsing passed; no test services were left running.
- SHA-256 comparisons matched the initial values for `predict.py`, `api.py`, `app.py`, original Python tests, saved model, metadata, dataset and notebook. No model, 0.80 threshold, prediction calculation, dataset, validation behavior or saved notebook results changed. No held-out performance evaluation or retraining ran.

### Remaining limitations

- No browser-control tools are available. Actual desktop/mobile visual inspection, screenshots, tooltip positioning in real browsers, keyboard/assistive-technology checks and touch behavior remain pending. Compilation/state/HTTP checks do not constitute browser visual verification. Manual review should cover 320/375px phones, 560/768/850px transitions and desktop, including populated results, all scenario fields, long/missing values and the comparison table.
- Automatic browser opening and interactive Q/Ctrl+C shutdown still need a normal local-terminal check; tool-terminal keystrokes were not reliable. The external `-Stop` shutdown path is provided and verified. Forced window termination can leave child services; prefer documented shutdown.
- Existing dependents/majorcards source ambiguities, partly unspecified income basis and unvalidated real-world scenario bounds remain. The API remains a local development service without public authentication or deployment.

Files changed: `Start-CreditLens.ps1` (new), `frontend/src/styles.css`, `frontend/src/App.jsx`, `README.md`, `PROJECT_STATUS.md`. No dependency versions changed.


## CreditLens shutdown diagnosis and fix (2026-11-14)

This section supersedes the previous launcher's shutdown guarantees. The user reported that Q and Ctrl+C appeared ineffective and `-Stop` printed a request message while CreditLens continued to load. Inspection found the manually started legacy launcher plus its real Uvicorn/npm/Vite descendants; an elevated local reproduction confirmed that signalling `-Stop` did not terminate them. That exact legacy tree was subsequently stopped after matching its launcher PID, command line and creation time. No unrelated Python/Node processes were selected.

### Diagnosis

- The old `-Stop` returned exit 0 immediately after setting an event; it had no completion acknowledgement or process/port verification. Its message proved only that a signal was sent.
- Cleanup skipped roots that had already exited, allowing descendants to survive; taskkill output was discarded, failures only warned, and an unconditional "cleanup finished" message was printed without waiting for exit.
- The main loop accessed console input before checking the stop event. Console reads could prevent event processing; the exact blocked stack in the user's old terminal was not captured. Automated testing separately reproduced ignored Q input when standard input was redirected even though an attached Windows console existed.
- Earlier smoke tests did not cover these manual-console conditions. They are historical results, not evidence that the reported manual failure was harmless.

### Implementation

- Added `launcher/WindowsProcessHost.cs`, loaded in memory by PowerShell `Add-Type`. Uses Windows Job Objects with kill-on-close. Each service root is created suspended, assigned to the job, then resumed; all Python/npm/Vite descendants inherit ownership. Cleanup does not depend on finding a live root or matching executable names/PIDs after the fact.
- `-Stop` opens only this workspace/session's named v2 job, signals the launcher, directly terminates that job, waits for job active-process count zero and launcher cleanup acknowledgement, then verifies ports have no listeners. No unrelated process is killed, including unrelated port owners. Missing job, failed termination, missing acknowledgement, cleanup failure or persistent listener returns exit 1 and a clear failure. Successful verified shutdown returns exit 0.
- Normal cleanup also empties and verifies the job before acknowledging success, and propagates cleanup failure to exit status. Windows can release sockets briefly after process exit, so port verification uses a bounded wait for live LISTEN sockets rather than treating TCP TIME_WAIT as a running service.
- Console input is read on a separate native thread through `CONIN$`, independent of redirected standard input. Q and Ctrl+C key records request shutdown; a native console-control handler also handles Ctrl+C/Break. Quick Edit selection pauses are disabled while reading and the previous console mode is restored. The PowerShell supervision loop never reads console input.
- Added `-ShutdownTimeoutSeconds` (default 20, range 5-120) and exact verified-success/failure documentation in README. An old launcher cannot be adopted as a v2 job; missing ownership fails safely.

### Automated verification

The repeatable `launcher/Test-Shutdown.ps1` suite passed **six integration checks** against the real local services:

1. External `-Stop`: verified zero exit status, launcher exit, every captured descendant gone (PID plus creation-time checks), both HTTP endpoints unreachable, and no listeners on ports 8000/5173.
2. Force-exited a service root wrapper, leaving its descendants to test orphan handling: launcher returned runtime failure and job cleanup removed all captured descendants.
3. Synthetic Q input in an isolated Windows console stopped launcher and descendants successfully, including with redirected standard input/output.
4. Generated Ctrl+C console-control event in an isolated console stopped launcher and descendants successfully.
5. Deliberately unresponsive supervisor: external `-Stop` independently emptied its job but returned exit 1 for the missing completion acknowledgement within the configured timeout, without claiming success.
6. Inactive `-Stop`: clear failure and exit 1, without touching other processes.

Unrelated Python and Node sentinel processes remained alive across the successful/error shutdown checks and were stopped only by test cleanup. A real `-SmokeTest` passed readiness for backend, frontend and API proxy, then verified automatic job/process and port cleanup. Automated tests use `launcher/Send-TestConsoleInput.py` solely to attach to the isolated test console and inject Q/Ctrl+C. No browser or model performance evaluation runs in this suite.

Repeat from any folder with ports 8000/5173 free:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\ML Project\launcher\Test-Shutdown.ps1"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\ML Project\Start-CreditLens.ps1" -SmokeTest
```

### Limits and preserved scope

Synthetic Windows console input is automated coverage. Hands-on Q/Ctrl+C behavior in the user's IDE/VS Code/Windows Terminal remains to be checked, as does automatic browser opening. Hosts without an attached Windows console or that intercept input should use `-Stop` and require the verified-success message. Desktop/mobile visual QA remains pending from the earlier task; no frontend design changes were made here.

Changed: `Start-CreditLens.ps1`, `README.md`, `PROJECT_STATUS.md`. Added: `launcher/WindowsProcessHost.cs`, `launcher/Test-Shutdown.ps1`, `launcher/Send-TestConsoleInput.py`. Model artifacts, threshold 0.80, dataset, prediction/validation code, API and frontend source remain unchanged. No deployment or dependency installation. Existing model/frontend suites were not rerun for this launcher-only change; the relevant launcher integration suite and readiness smoke test were run.
