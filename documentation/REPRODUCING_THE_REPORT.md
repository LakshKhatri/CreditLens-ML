# Reproducing the report

The final Word and PDF report are already generated and verified. No model fitting is necessary to regenerate the evidence figures.

1. Install the original pinned environment from `requirements.txt`.
2. Run `python scripts/report_evidence.py` to regenerate numerical evidence and figures from the original-only extract, saved OOF predictions, saved final test predictions and saved CatBoost feature importance. This command never fits an estimator.
3. The screenshots in `documentation/screenshots/` are actual captures from the deployed application, not generated mockups.
4. Install the optional document tools in `scripts/requirements-report.txt` in a separate authoring environment and run `python scripts/build_report.py` from that environment.
5. On Windows with Microsoft Word installed, run `powershell -File scripts/export_report.ps1` to update the native table of contents and export the same document to PDF. The certificate and declaration intentionally require real signatures.
6. Run `python scripts/render_report.py` with the document tools to render every page and check for unexpectedly empty pages. Rendered pages are excluded from Git and the project archive.

The saved `report-evidence.json` and `validation-metrics.csv` show the exact metric sources. The active model threshold stays at full precision. Historical Extra Trees OOF metrics use its historical threshold; live comparison uses the artifact's slightly different rebuilt threshold. Tiny platform-dependent differences in parallel tree accumulation are tolerated only for numerical parity checks, not used to round or change decisions.

The original expanded file is preserved in the user's original project but excluded from publication because the synthetic additions have unverified provenance. The public original-only extract has a separate SHA-256 file. Historical model metadata retains the original expanded-file checksum without claiming it belongs to the public extract.
