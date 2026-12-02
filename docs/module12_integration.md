# Modules 1 and 2 integration — 2026-11-30

Integrated PR #1 (`9809d8151f6ce75c9c8558409d308f325bf26b32`, Sampreeth) and PR #2 (`8e35aca376760d766c8337eb331c3ae767433cd2`, Archana) on the user's explicit instruction to review and merge them. Both PRs had no configured CI check runs at review time. Teammate prompts, detector algorithms, notebooks, calibrated configs, datasets, and evaluation outputs were preserved.

## Runtime wiring

- Module 1 uses `assess_package(package_name, version, config)`. Scan Latest first to populate the version selector from `metadata.available_versions` (up to 50 versions). Subsequent scans pass the selected version. Module errors are surfaced without a fictitious score. Results show the actual resolved version, source, simulated flag, missing features, threshold, and disclaimer. Metadata is fetched by the teammate module; no npm package is installed or executed.
- Module 2 uses `assess_endpoint(endpoint_id, events, config)`. The input is a DataFrame with `timestamp`, `endpoint_id`, `event_type`, `path`, and `process`; timestamps are normalized to UTC. Only those columns reach inference, excluding ground truth and scenario labels. Supported events follow `docs/module2_schema.md`.
- Built-in endpoint calibration and evaluation files are selected separately (evaluation by default). Uploads accept CSV/JSON, require a synthetic-data confirmation, and remain in Streamlit server memory. Dashboard guardrails limit uploads to 1 MB, datasets to 100,000 rows, and each host's time span to 31 days to bound the detector's minute-resolution expansion. These UI limits do not alter the teammate detector.
- Endpoint threshold classification is presentation logic using the supplied `module2_config.json` threshold. Scores and thresholds must be finite numbers in [0, 100]. The UI labels them above/below threshold, not a ransomware verdict.
- Completed package and endpoint results are session-only. Overview counts unique package versions and endpoint/source assessments, not live device monitoring. Results persist across ordinary reruns; endpoint results are shown only for the same selected data fingerprint and host. A new session clears history. Uploaded files must be reselected if the uploader is removed by navigation; history remains available on Overview/Incident Investigation.
- Incident Investigation shows the latest independent module scores and their sources. It does not infer a relationship, bind them to a chosen scenario, or compute a correlation score. Module 3 and synthetic installation records remain pending.
- Research and Performance reads the original `results/module1_evaluation.json` and `results/module2_evaluation_summary.json` separately. No new research measurements were generated, and unlike datasets are not pooled or ranked. Combined-framework results remain unavailable until Module 3 supplies them.

## Known discrepancies and limitations

1. Module 2 returns `status="uncalibrated_prototype"`, while its config declares `status="evaluated_synthetic_prototype"`. Preserve and display the returned status; Archana should reconcile these labels in her module. The UI uses the supplied threshold without silently rewriting module output.
2. Module 2's evaluation artifact explicitly states that grouped cross-validation was not performed. The six held-out endpoints are synthetic, weights were manually selected, and real-world detection is not validated. Chaithra must address the evaluation design before claiming the planned combined-framework evaluation is complete.
3. Module 1's positive releases are simulated; its figures do not establish real-world malware detection rates. Cached/snapshot public metadata is distinguished from simulated local fixtures. Missing features contribute zero and are not evidence of safety.
4. Module 1 provides package/version/publish time and assessment time; Module 2 provides endpoint/time-series/event evidence. There are still no reviewed installation joins or combined inference contract. Publication time must not be silently treated as installation time.
5. Owner notebooks were inspected as PR deliverables: Module 1 has execution counts on all 19 code cells and no saved errors; Module 2 has no saved execution counts on its 25 code cells, so the committed notebook alone does not substantiate its PR's execution claim. The full training/calibration notebooks were not rerun during application integration. No model was recalibrated and no dataset was regenerated.

## Validation

- 36 tests passed on Python 3.11, including both teammates' tests and six dashboard integration tests.
- Package fixture tests cover version discovery/selection, module-reported errors, and result persistence without network access.
- Endpoint tests cover real supplied synthetic data, split separation, result persistence and invalidation, unknown event rejection, and removal of ground truth before inference.
- All six committed held-out endpoint scores were reproduced from the supplied config and event data within 0.01 of the saved outputs. This verifies runtime reproducibility, not the validity of the study design.
- Streamlit launched successfully and its HTTP health endpoint returned `ok`; Python compilation and dependency checks passed.
- Both offline evaluation views and all navigation pages render through Streamlit AppTest; missing-module/config behavior remains covered.

Deployment continues to use `main`, `app.py`, Python 3.11, and the existing requirements. No new runtime dependency is needed. Automatic redeployment depends on the existing Streamlit app tracking `main`; deployment settings were not modified here.
