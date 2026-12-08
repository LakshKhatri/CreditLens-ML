# Final verification — 8 December 2026

- Public repository: https://github.com/LakshKhatri/CreditLens-ML
- Live application: https://creditlens-ml-q08s.onrender.com
- Hosting: Render Docker web service, Singapore, Free ($0/month), one worker. No paid resources were provisioned.
- Python: 41 tests passed (39 existing tests plus two production-origin regression tests).
- Frontend: all 16 Node tests passed; Vite production build passed.
- Dependency consistency: `pip check` passed in the original pinned environment.
- Hosted API: 13 checks passed, covering the website, health, model metadata, prediction, explanation additivity, manual what-if, income search, all six comparison models, INR PPP conversion, missing inputs, validation errors and rejection of unrelated browser origins.
- Actual browser checks: USD prediction, manual what-if, grid search, nearest-point selection, original and scenario model comparisons, INR conversion, and 375-pixel mobile layout without page-level horizontal overflow. The browser reported no console errors or warnings during verification.
- Primary example: reports=0, age=30.75, annual USD income=23,150, dependents=1, months=17, majorcards=1, active=8, owner=no, selfemp=no. CatBoost score 0.9318384078292717, Approved.
- Search example: USD 2,100–135,000, step 1,000, either direction; 134 points, nearest tested rejection at USD 14,100. CatBoost score 0.7687653092066488; four of six models predict Approved for that selected scenario.
- INR example: same applicant with annual income 15 lakh gives 0.9179335685524285, Approved. The pinned conversion is purchasing-power parity, not market foreign exchange.
- Model preservation: all six joblib files and the primary metadata match the original project SHA-256 values. No training or comparison rebuild was run for deployment or documentation.
- Report: 30 pages, 16 figures, six numbered tables, native updated Word table of contents, Times New Roman, 12-point body, 16-point main headings, 14-point subheadings, 1.5 body spacing, justified paragraphs and page numbering. Every final rendered page was visually reviewed. Both DOCX and PDF were reopened programmatically; the DOCX was opened and exported by Microsoft Word.
- Dataset and numerical audit: the selected OOF metrics and saved CatBoost test metrics reproduce the preserved records. Train/test sizes are 1,055/264 original applications. Public data is the attributed original-only extract; unverified synthetic additions remain outside publication.

Evidence: `python-tests.txt`, `frontend-tests.txt`, `frontend-build.txt`, `live-verification.json`, `report-evidence.json`, `validation-metrics.csv`, and actual screenshots in `screenshots/`.

Free hosting may sleep after inactivity and delay the first request. Availability and performance were verified at submission time, not guaranteed indefinitely. The certificate and student declaration require real signatures before institutional submission.
