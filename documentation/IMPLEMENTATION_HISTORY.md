# CreditLens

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

Understand the prediction. A local React/Vite dashboard and FastAPI wrapper around the existing saved credit-card approval model. The original Streamlit app remains available.

## Prerequisites

- Existing project Python environment: `.venv\Scripts\python.exe` (verified Python 3.14.6).
- Node.js 20.19+ or 22.12+ compatible with Vite; verified here with Node **24.16.0** and npm **11.13.0**.
- Use `npm.cmd` in PowerShell: this machine blocks `npm.ps1`. No execution-policy change is needed.
- Keep `models/credit_card_approval.joblib` and its metadata in their existing locations.

## Setup

```powershell
Set-Location "C:\ML Project"
& "C:\ML Project\.venv\Scripts\python.exe" -B -m pip install -r "C:\ML Project\requirements.txt"
Set-Location "C:\ML Project\frontend"
npm.cmd ci
```

## Launch and shutdown (Windows PowerShell)

Run this from **any folder**, including paths containing spaces:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\ML Project\Start-CreditLens.ps1"
```

`-ExecutionPolicy Bypass` applies only to this PowerShell process; it does not change your stored execution policy. The launcher resolves everything relative to its own location, uses the existing `.venv\Scripts\python.exe` and `npm.cmd`, and does not install anything. Keep this terminal open while using CreditLens.

It checks Python/model files, installed frontend dependencies, Node compatibility, and ports **8000** and **5173**. It starts hidden loopback-only FastAPI and Vite processes, then waits up to 60 seconds for the backend health endpoint, the frontend HTML, and health through the Vite API proxy. Only then does it open **http://127.0.0.1:5173** in your default browser. An occupied port causes an error; existing services are never stopped or reused. Vite keeps its strict port and existing API origin restrictions.

To stop both services, run this in a second terminal in the **same Windows session**:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\ML Project\Start-CreditLens.ps1" -Stop
```

`-Stop` now waits for a verified result. Success prints:

```text
Shutdown verified: launcher acknowledged completion, all owned processes exited, and ports 8000/5173 are free.
```

Exit code **0** requires zero live processes in the launcher's Windows Job Object, a successful cleanup acknowledgement from the launcher, and no remaining listeners on either service port. A failed kill, missing launcher, acknowledgement timeout, or occupied port returns **1** with `CreditLens shutdown FAILED` and a specific reason. The default shutdown timeout is 20 seconds per verification stage; `-ShutdownTimeoutSeconds 30` can increase it (5-120 seconds). A request message alone is no longer treated as success.

The launcher contains the backend, npm/Vite and all descendants in one Windows Job Object. Each service root starts suspended, joins the job, and then runs, so its children cannot escape ownership during startup. `-Stop` can terminate that job independently of console input or the launcher's main loop, then waits for confirmation. It never selects processes by Python/Node name or kills an unrelated port owner. If an unrelated program occupies a service port during cleanup, shutdown reports that failure and leaves that program alone.

You can also press **Q** or **Ctrl+C** in the launcher terminal. Q reads the attached Windows console directly, even when standard input is redirected; Ctrl+C has a native console handler. Keyboard polling runs separately from shutdown supervision. If the terminal has no attached Windows console or intercepts keys, use `-Stop` from the second terminal. Keep `launcher/WindowsProcessHost.cs` next to the script in its `launcher` subfolder; PowerShell compiles this small Windows API helper in memory with `Add-Type`, with no extra package or C# compiler installation.

Browser tabs may stay open after the services stop. Closing a tab does not stop the servers. Normal shutdown verifies exit; Windows job cleanup also contains descendants when the launcher process exits unexpectedly. If a terminal host retains a live launcher process after its window closes, use `-Stop` in the same Windows session.

The corrected launcher cannot adopt jobs from the older launcher version. Stop any old instance before starting the corrected script. A missing v2 job produces an explicit error and does not guess process ownership. The legacy instance reproduced during this debugging session was stopped using its verified launcher PID, creation time, command line, and descendant tree.

Optional commands:

```powershell
# Start normally without opening a browser.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\ML Project\Start-CreditLens.ps1" -NoBrowser

# Check real HTTP readiness, then automatically stop both services; no browser.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\ML Project\Start-CreditLens.ps1" -SmokeTest

# Allow slower startup (5-300 seconds; default 60).
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\ML Project\Start-CreditLens.ps1" -StartupTimeoutSeconds 120
```

Failures return exit code 1 and name the missing prerequisite, occupied port, failed process, or readiness timeout. Runtime process exits are also detected and the other service is stopped. Once service startup begins, output is captured in a unique `%TEMP%\CreditLens-<id>` folder printed by the launcher; failures print the last 20 lines of each service log. These are operational logs; Uvicorn access logging remains disabled. For missing dependencies, repeat **Setup** above; do not recreate the saved model or change its environment pins. If browser opening fails, open the printed URL manually. No browser is opened in smoke-test mode.

### Manual two-terminal alternative

Terminal 1, backend:

```powershell
Set-Location "C:\ML Project"
& ".\.venv\Scripts\python.exe" -B -m uvicorn api:app --host 127.0.0.1 --port 8000 --no-access-log
```

Terminal 2, frontend:

```powershell
Set-Location "C:\ML Project\frontend"
npm.cmd run dev
```

Open **http://127.0.0.1:5173** after both services start. Stop each terminal with **Ctrl+C**. The launcher `-Stop` option only controls services started by the launcher. The frontend proxies `/api` to `http://127.0.0.1:8000`; if the API is unavailable, the interface shows an error and Retry connection action.

No deployment or hosting is configured. `npm.cmd run build` bundles the React source locally and does not deploy the app.

## Using CreditLens

1. **Load example** fills the draft with the documented training applicant (CSV index 647). **Analyse application** submits it.
2. Inspect the model decision, probability bar and threshold marker. Contributions are exact single-reference Shapley values in probability percentage points, not causal effects.
3. In **What-if studio**, select **Annual income**, enter **30000**, and compare. Income starts at **23150** annual USD. Actual backend probabilities are `0.18450547250047958` and `0.2068678571633133`, a `2.2362384662833716` percentage-point increase. The UI rounds to **18.45% to 20.69%**, **+2.24 percentage points**. Both labels remain Rejected.
4. Form edits do not overwrite submitted results. A draft notice and expandable submitted baseline show which applicant the results describe. Scenarios preserve that baseline; a successful new submission clears old scenarios. Reset clears the in-memory workspace. Late responses cannot restore a reset or superseded result.
5. Open **Model details & limitations** for saved evaluation metrics, dataset context and limitations.

Unknown numerical fields may be blank and use the model's saved training medians. Ages below 1 become missing. Select the recorded yes/no categories for ownership and self-employment. Dependents keeps its recorded encoding: sources disagree about an offset of one. Major cards keeps its 0/1 code: the meaning of 1 as an exact count or presence indicator remains unresolved. Tooltips retain these caveats.

## API contract and units

- `GET /api/health`: readiness after the saved model module has loaded.
- `GET /api/model`: saved threshold, verified project evaluation/context, documented example in API units and limitations.
- `POST /api/analyse`: `{ "applicant": { ...nine feature fields... } }`; returns `{ "prediction": ..., "explanation": ... }` using the existing functions.
- `POST /api/what-if`: `{ "applicant": { ...baseline... }, "changes": { ...supplied fields... } }`; returns the existing what-if dictionary.

**API income values default to annual USD; explicit `income_mode="inr_lakh"` uses annual INR lakh.** `income_conversion.py` converts each submitted income to model units exactly once at the Python boundary; see the INR section above. React previews PPP equivalents and converts display modes, without dividing income by 10,000. Direct functions in `predict.py`, `explanation.raw_input`, contribution raw/processed input data and `what-if.changes` retain backend model units. The frontend converts those returned income values only for display. All other input units/codes are preserved. Numerical values stay numbers/null without Pydantic coercing strings or booleans into valid inputs. Existing backend validation remains authoritative.

Validation errors return HTTP 422 with a readable `message`; unexpected model-operation failures return a generic HTTP 500 message. Malformed envelopes do not echo request bodies. API responses have `Cache-Control: no-store`. Browser origins are limited to `http://127.0.0.1:5173` and `http://localhost:5173`; other explicit origins are rejected. This is a local development app, not a public authenticated service.

## Privacy and interpretation

Applicant information stays in React memory and transient local HTTP requests. There is no local/session storage, database, applicant file write, request-body logging or external API call. The API is stateless between requests. No external fonts, analytics or third-party assets are loaded. Refreshing the frontend clears its workspace.

Educational model | Not a bank decision. The model describes recorded historical outcomes, not fairness, causality or guaranteed future approvals. The interface does not recommend changing personal attributes or opening accounts.

## Checks

Historical verification below: **2026-11-14 (Asia/Calcutta)**. Current training/runtime verification is at the top of this document.

```powershell
Set-Location "C:\ML Project"
& "C:\ML Project\.venv\Scripts\python.exe" -B -m unittest discover -v
& "C:\ML Project\.venv\Scripts\python.exe" -B -m pip check
Set-Location "C:\ML Project\frontend"
npm.cmd test
npm.cmd run build
```

Verified: **22 Python tests** (15 existing + 7 HTTP integration checks), **6 frontend state tests**, frontend build, dependency compatibility, and live Vite-to-FastAPI requests using the actual saved model. The live example reproduces 18.4505% to 20.6868%, +2.2362 percentage points. API tests cover validation, imputation, exact backend agreement, privacy headers, restricted origins and generic internal-error responses. State tests cover draft/baseline separation, scenarios, reset, stale responses and income handling.

Shutdown debugging on **2026-11-14** reproduced the earlier manual failure. The old `-Stop` only signalled an event and returned success immediately; cleanup skipped exited root processes, discarded termination output and never verified descendants or ports. Console reads also preceded the stop-event check. A separate synthetic check reproduced Q failing when standard input was redirected. The exact blocking state of the old manual console was not captured, so its particular terminal-host cause remains uncertain.

The corrected launcher's **six automated shutdown integration checks passed**: real external shutdown, unexpected wrapper exit with orphaned descendants, synthetic Q, synthetic Ctrl+C, missing completion acknowledgement, and inactive `-Stop`. Checks assert captured descendant exit, launcher exit where applicable, closed HTTP endpoints and ports, and survival of unrelated Python and Node sentinel processes. A real readiness/auto-shutdown smoke test also passed. Repeat from any folder while ports 8000/5173 are free:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\ML Project\launcher\Test-Shutdown.ps1"
```

The test starts/stops real local services and short-lived Python/Node sentinels; it does not open a browser or change the model. Logs are saved in a printed temporary test directory. Q is injected into an isolated Windows console input buffer; Ctrl+C is generated as a console control event. These are **automated console checks**, not hands-on verification in Windows Terminal, VS Code, or this IDE terminal. Manual Q/Ctrl+C checks in your terminal and automatic browser opening remain pending. Use `-Stop` and require the verified-success message when checking shutdown manually.

Responsive CSS now keeps tablet form fields readable, bounds mobile tooltips to the form, permits narrow probability/summary rows to wrap, expands the submitted baseline in normal mobile flow, and gives very narrow screens stacked explanation labels and summary cards. The What-if studio remains full width, with a single column of mobile inputs and a keyboard-focusable comparison scroll region. Desktop styling and all validation/calculations are preserved.

No browser-control tools were available: desktop/mobile appearance, browser rendering, keyboard interaction and assistive-technology behavior still need visual/manual verification. CSS includes responsive stacking, labelled controls, focus states, a skip link, accessible status/error messages, keyboard-focusable tooltip buttons and reduced-motion support; these are implemented features, not a claim of browser QA.

The installed Starlette TestClient emits a deprecation notice for its existing `httpx` integration; tests pass. Existing Streamlit AppTest also emits its usual simulated-context warning. Neither is a model failure.

## Streamlit alternative

```powershell
Set-Location "C:\ML Project"
& "C:\ML Project\.venv\Scripts\python.exe" -B -m streamlit run "C:\ML Project\app.py" --server.address=127.0.0.1 --server.headless=true --browser.gatherUsageStats=false
```

Open http://127.0.0.1:8501. The Streamlit app uses the current saved artifact and generic explanations; historical implementation details below predate the latest training run. See `PROJECT_STATUS.md` for full project history, verified units and saved evaluation records.
