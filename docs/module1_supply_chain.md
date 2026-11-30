# Module 1 — npm Supply-Chain Detector

Owner: Sampreeth · Branch: `feature/module1-supply-chain`

Scores one npm package version for update anomalies typical of supply-chain
compromises. The output is a **risk signal, not proof of malware**. The module
never installs, downloads tarballs of, or executes npm packages; it reads public
registry metadata only.

## Files

| Path | Purpose |
|---|---|
| `modules/supply_chain_detector.py` | Runtime detector + dashboard entrypoint `assess_package` (stdlib + `requests`) |
| `modules/supply_chain_training.py` | Offline only: snapshot collection, simulated suspicious releases, calibration, metrics |
| `notebooks/module1.ipynb` | End-to-end calibration and evaluation (executed, outputs saved) |
| `artifacts/module1_config.json` | Calibrated weights, normalization caps, thresholds, held-out metrics |
| `data/npm_metadata/real/` | Trimmed snapshot of real public npm metadata (119 packages) |
| `data/npm_metadata/test_packages/` | Harmless, never-published test package versions + packument fixtures |
| `results/module1_*` | Evaluation JSON/CSVs and figures 1–6 |
| `tests/test_supply_chain_detector.py` | Offline unit/contract tests |

## Input / output contract

```python
assess_package(package_name: str, version: str | None, config: dict, *, allow_network: bool = True) -> dict
```

* `package_name` — npm name (scoped names such as `@scope/name` are supported).
* `version` — version to assess; `None` assesses the registry's `latest` tag.
* `config` — contents of `artifacts/module1_config.json`.

Metadata lookup order: local harmless fixture (names starting `ransomchain-test-`)
→ in-memory cache (10 min) → live `https://registry.npmjs.org/<name>` →
local snapshot in `data/npm_metadata/real/`.

Returned dictionary (never raises; failures set `risk_score: None` and `error`):

| Field | Type | Meaning |
|---|---|---|
| `package`, `version` | str | assessed package and resolved version |
| `risk_score` | float 0–100 \| None | Σ weightᵢ · normalized featureᵢ × 100 |
| `risk_level` | `low` / `elevated` / `high` | `elevated` ≥ `threshold`, `high` ≥ `high_threshold` |
| `flagged`, `threshold` | bool, float | alert decision and threshold used |
| `indicators` | list of `{name, severity, evidence, contribution, normalized_value}` | sorted by contribution |
| `metadata` | dict | `source`, `simulated` (true only for fixtures), publisher, maintainers, dependencies, install hooks, repository, previous/latest version, `available_versions`, `missing_features`, `feature_coverage`, `assessment_ms` |
| `recommended_actions` | list[str] | review steps; never an automatic verdict |
| `disclaimer` | str | "risk signal, not definitive proof of malware" |
| `error` | str (only on failure) | invalid name, unknown package/version, registry unreachable without snapshot |

Missing metadata contributes 0 and is listed in `metadata.missing_features`.

### Fields Module 3 can join on

`package`, `version`, `metadata.published` (ISO-8601 UTC publish time of the
assessed version), `metadata.assessed_at` (UTC), `risk_score`, `flagged`.

## Features

`install_script_added`, `install_script_present`, `new_publisher`,
`maintainer_change`, `dormancy`, `size_change`, `file_count_change`,
`new_dependencies`, `repository_changed`, `version_jump`, `typosquat` —
definitions in notebook §3 and `FEATURE_DESCRIPTIONS` in the module.

## Data provenance

* **Real** (`data/npm_metadata/real/`): trimmed public registry metadata,
  retrieval date stored in each file as `_retrieved_at`. Currently published
  versions are labelled benign.
* **Simulated** (generated in memory by the notebook, saved in
  `results/module1_dataset_features.csv` with `provenance=simulated`):
  metadata-only suspicious releases following five documented incident patterns.
  No package is created on npm and no code runs.
* **Harmless fixtures** (`data/npm_metadata/test_packages/`): three tiny
  packages whose only behaviour is `console.log`. Not published to npm.

## Reproduce

Tested with Python 3.13 (app runtime is 3.11; both supported) on Linux x86-64.

```bash
pip install -r requirements.txt -r notebooks/requirements-module1.txt
jupyter nbconvert --to notebook --execute --inplace notebooks/module1.ipynb   # ~1–2 min on 4 CPUs
python -m pytest -q
streamlit run app.py      # Package Scanner → try ransomchain-test-hijacked-utils
```

All randomness is seeded (`SEED = 562`). The notebook uses the committed
snapshot; set `REFRESH_SNAPSHOT = True` to re-download (numbers will drift as
the registry changes).

## Calibration and evaluation summary

* Split: `GroupShuffleSplit` by package group (70/30); no package in both splits.
* Caps: 95th percentile of benign training values. Weights: class-balanced
  logistic regression, clipped ≥ 0, normalized to sum 1. Threshold: best F1 on
  5-fold GroupKFold out-of-fold scores inside training.
* Held-out results, baselines, 10-trial statistics, learning curve,
  missing-metadata robustness, runtime/memory and the real-incident case study
  are in `results/module1_evaluation.json` and the notebook.

## Limitations

Positives are simulated, so held-out metrics measure separation of
incident-like metadata from real releases, not field detection rates. Metadata
cannot see payloads hidden inside unchanged manifests. Real malicious manifests
are unpublished after takedown, so the detector has to run at publish or install
time.
