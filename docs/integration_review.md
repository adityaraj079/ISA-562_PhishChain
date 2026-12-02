# Teammate integration review

Historical pre-integration review. All three modules are now integrated; [the Module 3 integration record](module3_dashboard_integration.md) describes the current behavior and unresolved research limitations. Modules 1 and 2 were subsequently delivered and integrated on 2026-11-30; see [the current integration record](module12_integration.md) for resolved interfaces, data formats, tests, and remaining issues. The table below records the original review gaps, not the current implementation status. All three Markdown files in `prompts/` were read before this alignment. They remain unchanged and are the development specification for teammate-owned work. No detector, dataset, calibration, or evaluation implementation has been supplied by this alignment. Local absence of a module does not establish the status of a teammate's branch.

## Confirmed deliverables and ownership

| Owner and specification | Assigned branch | Exact notebook/module/config paths | Other teammate deliverables |
| --- | --- | --- | --- |
| Sampreeth — [Module 1](../prompts/MODULE1_PROMPT.md) | `feature/module1-supply-chain` | `notebooks/module1.ipynb`; `modules/supply_chain_detector.py`; `artifacts/module1_config.json` | npm metadata samples; harmless test npm package versions; Module 1 evaluation results; dependencies and I/O documentation |
| Archana — [Module 2](../prompts/MODULE2_PROMPT.md) | `feature/module2-behavior` | `notebooks/module2.ipynb`; `modules/behavior_detector.py`; `artifacts/module2_config.json` | Harmless synthetic endpoint logs; Module 2 evaluation results; log schema and I/O documentation |
| Chaithra — [Module 3](../prompts/MODULE3_PROMPT.md) | `feature/module3-correlation` | `notebooks/module3.ipynb`; `notebooks/evaluation.ipynb`; `modules/correlation_engine.py`; `artifacts/module3_config.json` | Synthetic installation records; scenario ground truth; comparative evaluation; performance visualizations; I/O documentation |

Aditya owns Streamlit, adapters, integration, and deployment. Notebook execution, training, calibration, data preparation, and research evaluation stay with the named owners and run offline. The dashboard neither generates these deliverables nor installs or executes npm packages. Suspicious metadata must not be presented as definitive proof of malware.

## Existing paths and formats

The module and configuration paths already agree exactly with the prompts. No path was renamed. `modules/registry.py` centralizes module names, entrypoints, and configuration filenames; `PROJECT_ROOT` anchors artifact lookup without absolute paths.

| Existing scaffold location | Intended content | What remains unspecified in prompts |
| --- | --- | --- |
| `data/npm_metadata/` | Sampreeth's metadata samples, with real public metadata distinguished from harmless test fixtures | Filenames, serialization, version history schema, missing-field behavior, provenance |
| `data/endpoint_logs/` | Archana's harmless synthetic telemetry only | Filenames, CSV/JSON layout, host keys, event vocabulary, timestamp encoding/timezone, split/seed metadata |
| `data/installation_logs/` | Chaithra's synthetic installation context | Filenames, schema, package/version/host join keys, timestamps |
| `results/` | Independently produced evaluation and performance outputs | Exact filenames, standalone/combined layout, units, folds, provenance, and ground-truth location |
| `artifacts/module1_config.json` through `module3_config.json` | Offline calibrated configs | Per-module JSON schema, schema version, required fields and semantic validators |

The data directories are reservations from the setup request, not additional teammate filename contracts. Do not invent or rename dataset files to fill these gaps. CSV/JSON/log/text upload support currently previews content only and does not establish a supported detector input format. A valid JSON object is only a basic loader check, not proof that a configuration is calibrated or semantically valid.

## Discrepancies requiring manual review

| ID | Existing assumption or gap | Action and reviewer |
| --- | --- | --- |
| I1 | `assess_package`, `assess_endpoint`, and `correlate`, their keyword arguments, and dictionary outputs were introduced by the scaffold; prompts require owners to document I/O but do not name these functions. | Marked provisional in `module_contracts.md`. Aditya and each owner agree on their actual interface; adjust the existing registry/call sites or a thin dashboard adapter during PR integration. Do not require a second detector implementation. |
| I2 | Earlier documentation/UI allowed authorized real endpoint logs; Module 2 explicitly requires all endpoint activity to be synthetic. | UI and active contract notes now request harmless synthetic telemetry only. No real logs were collected or converted. Previewing a file does not verify its provenance. Archana provides provenance/schema details. |
| I3 | Endpoint display columns omitted host identity; timestamp units/timezone and join semantics are unspecified. | Added a Host display placeholder only. Archana and Chaithra must agree on actual serialized fields, stable host identity, missing values, duplicates, and timestamp normalization before parsing or correlation is wired. |
| I4 | The proposed `scenario` argument could expose expected outcomes to correlation. The prompts demand actual temporal correlation, not predetermined group results. | Keep correlation unconnected. Chaithra and Aditya decide whether to remove this argument or retain only fixture-selection context. Ground-truth labels stay outside inference evidence. |
| I5 | Package/endpoint output proposals focus on risk scores and do not establish the complete package/version/host/timestamp alert linkage needed by Module 3. | All owners agree on alert evidence records, identifiers, score semantics, observation times/windows, and missing-signal handling. Never synthesize join keys or timestamps in the UI. |
| I6 | `results/evaluation_summary.json` and its field names are dashboard conventions, not specified teammate deliverables. Current rendering does not establish standalone/combined comparability or evaluation validity. | Chaithra and Aditya agree on an export schema or adapter for actual outputs. Cover precision, recall, F1, false-positive rate, confusion matrices and class order, time units, memory units, model labels, and scenario-level results. Keep absent results unmeasured. |
| I7 | Exact dataset formats, ground-truth location, split/group IDs, random seeds, and metric aggregation are unspecified. | Archana owns reproducible synthetic endpoint data; Chaithra owns evaluation design and installation/ground-truth records; Sampreeth documents metadata provenance. Review grouped cross-validation, training-only selection, and held-out separation offline. Do not generate data or prescribe experimental values here. |
| I8 | G1–G5 labels come from the setup request; Module 3 refers to MP2, whose contents were not supplied in this review. | Preserve existing labels as planned groups. Chaithra verifies them against MP2 before treating them as the study's finalized definitions. |
| I9 | Readiness means only importable callable plus readable JSON. Input plumbing, semantic validation, full endpoint/correlation rendering, and package-version discovery remain incomplete. | No claim of completed integration. Aditya connects these only after documented interfaces and independent implementations are reviewed. Runtime stays usable without modules/artifacts. |
| I10 | Original setup names `feature/streamlit-dashboard`, which the user subsequently renamed to `main` and removed. | Preserve that completed branch decision. This alignment uses `feature/streamlit-contract-alignment` for review. Teammates keep their exact assigned branch names and PR target `main`. |

## Manual PR integration sequence

1. Each owner synchronizes with `main` before creating their assigned branch, independently completes and approves their work, and submits a PR targeting `main`. Do not infer implementation completion from these instructions.
2. Review the owner's notebook execution, reproducibility, Python imports, dependency declaration, artifacts, sample data/schema, and I/O documentation. Module 3 also verifies compatibility with Modules 1 and 2 and runs the independent evaluation notebook.
3. Resolve applicable I1–I9 items explicitly in the PR. Record agreed contracts here or in the module documentation without silently editing teammate prompts.
4. Aditya reconciles `modules/registry.py` entrypoints/config loading, `dashboard/pages/package_scanner.py`, `endpoint_analysis.py`, `incident_investigation.py`, and the `research.py` export reader as needed. Use thin translations at these existing boundaries; no new service, training pipeline, or competing architecture.
5. Validate package versions, synthetic endpoint schema, shared evidence/installation join keys, and returned outputs using the owner's approved fixtures. Keep labels and evaluation ground truth out of inference inputs. Test failure paths as well as successful calls.
6. Run `python -m pytest -q` and `streamlit run app.py`; verify all five sections and missing/invalid integration states. The page tests isolate module discovery, config paths, and evaluation paths; registry absence tests explicitly simulate missing modules, so future teammate files do not invalidate these scaffold checks. Add separate owner-fixture integration tests when real modules arrive. Fixture scores in unit tests are not evaluation results.
7. Manually review and merge approved PRs into `main`. Never automatically merge teammate branches. A merge triggers the existing Streamlit deployment only if it tracks `main` and automatic redeployment is configured. Deployment settings were not inspected or changed by this alignment.
8. Check the deployed app and module states after a merge. Only present actual owner-produced evaluation outputs; file presence alone does not validate their scientific provenance.
