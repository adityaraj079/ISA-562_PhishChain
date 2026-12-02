# Module 3 dashboard integration — 2026-11-30

Reviewed PR #3 at `a523a0e8a7a8b0865228032c06cb26b0b768813f` and integrated it on the user's explicit merge request. The PR was mergeable and had no configured CI runs. Chaithra's correlation algorithm, config, notebooks, datasets, evaluation outputs, and all teammate prompts are unchanged.

## Incident Investigation

**Provided scenarios:** select G1–G5 and a scenario instance, then Run correlation. The manifest supplies package/version and metadata provenance. The adapter reads its compressed metadata, matching endpoint events, and installation records. It uses Module 1's existing `score_version` function, exactly as the evaluation notebook does, calls Module 2 through the registry, then calls Module 3's `correlate`. No network fetch, dataset generation, training, calibration, or saved prediction lookup occurs in this workflow.

The dashboard does not read `module3_ground_truth.csv` during inference. Scenario identifiers select files/rows only; `correlate` receives constant interface context `dashboard`, not a G1–G5 label. Extra endpoint and installation columns are removed before inference. Real metadata and simulated metadata are labeled according to the owner's manifest; endpoint telemetry, installation relationships, and experiment dates are synthetic.

**Session assessments:** complete a package scan and endpoint analysis, select their saved assessments, and upload synthetic installation records as CSV or JSON. Required fields: `timestamp`, `package`, `version`, `endpoint`, `source`. `source` must be `synthetic`; timestamps are normalized to UTC. The upload is limited to 1 MB/10,000 records and held in server memory. A provenance confirmation is required; it is an assertion by the user, not automatic verification. No matching relationship or timestamp is invented by the dashboard.

Results show all three scores, the engine's exact assessment, installation records, evidence, timeline, and a downloadable investigation JSON. If correlation is not established, the combined score stays unavailable rather than becoming zero. Results are tied to the selected case or session input fingerprint. Session data and results are not written to disk. Uploaded files may need reselection after navigating away. Overview counts unique correlated input sets in the session as signals, not confirmed real incidents.

## Research and Performance

The existing `results/evaluation_summary.json` now supplies the combined view. The dashboard supports its per-model metric dictionaries and confusion matrices. The Approach selector displays Supply-chain only, Behavior only, and RansomChain metrics against the **same G1 linked-scenario target**. Matrix rows are actual and columns predicted, ordered not-linked then linked.

The page also renders the supplied scenario table and timing/memory comparisons. The benchmark is 100 scenarios over five trials, excludes network access, and reports peak Python-traced memory in MiB despite the artifact key being `memory_mb`. Different retained output structures affect memory comparisons; this is not total process RAM. Module 1 and Module 2's separate evaluation pages retain their distinct datasets and caveats.

Grouped cross-validation metrics are not the same as interactive deployment-config results. Component detector configs were fixed across folds; the deployment correlation parameters were fitted on the full development dataset. Simulation mechanisms are shared across folds, and results do not establish production detection rates or causation. These limitations remain visible.

## Verification

- 62 tests passed on Python 3.11, including 17 owner-supplied correlation tests and nine new integration checks.
- All 100 supplied scenarios reproduced the committed standalone detector scores.
- Replaying correlation with each saved fold's threshold reproduced all 100 saved cross-validation correlation predictions, without fitting new parameters.
- Saved predictions reproduce all three approaches' confusion matrices, precision, recall, F1, and false-positive rates; each package family belongs to only one test fold. This checks artifact consistency, not independent validation of the study design.
- UI tests verify a linked G1 case, an unrelated G5 case with both signals flagged, result persistence, changed-input invalidation, combined metrics and charts, missing scenario data, upload validation, and removal of label fields.
- Saved notebooks contain no recorded error outputs: Module 3 has 14 executed cells out of 15, evaluation 44 out of 45. Full notebook regeneration was not run during application integration.
- Streamlit startup and its HTTP health endpoint passed; Python compilation and dependency checks passed.
- Missing-module/config paths and standalone Module 1/2 pages remain covered by the full test suite.

No new runtime dependencies are required. Deployment uses `main`, `app.py`, and Python 3.11. If Streamlit shows an old placeholder after the push, reboot the existing app to reload Python modules; do not recreate data or publish an npm package to resolve a stale UI.
