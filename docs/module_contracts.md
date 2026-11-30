# Dashboard integration assumptions and module contracts

**Current status (2026-11-30):** Modules 1 and 2 are implemented and integrated from teammate PRs. Their authoritative actual interfaces are [Module 1's contract](module1_supply_chain.md) and [Module 2's schema](module2_schema.md); see [runtime integration and known discrepancies](module12_integration.md). Module 3 remains absent. Historical provisional notes below are retained for comparison and do not override these delivered contracts.

Module 1 uses `assess_package(package_name, version, config)` and returns its documented error/source/version fields. Module 2 uses `assess_endpoint(endpoint_id, events, config)` with the five-column synthetic-event DataFrame, and the dashboard applies its configured threshold. Neither module is trained by Streamlit.

The Markdown files in `prompts/` are the authoritative development specifications. They fix ownership, module/config filenames, notebooks, and responsibilities, but do not define callable signatures or serialized dataset schemas. The signatures and field names below describe the existing dashboard adapter assumptions, pending teammate agreement; they are not new requirements imposed on teammate implementations. See [integration_review.md](integration_review.md) for discrepancies and the manual integration checklist.

The following original assumptions predate the delivered Modules 1 and 2; only Module 3 still awaits implementation. Module 3 remains unimplemented; Modules 1 and 2 now follow their delivered contracts linked above. The dashboard loads a module only when the file, the callable, and a calibrated JSON config are all present. Until then every page reports **Module not integrated** and continues to run.

Training and parameter calibration stay offline. The Streamlit process only reads the finished config and calls the function.

| Module | File | Owner | Config artifact | Callable |
| --- | --- | --- | --- | --- |
| npm Supply-Chain Detector | `modules/supply_chain_detector.py` | Sampreeth | `artifacts/module1_config.json` | `assess_package` |
| Ransomware Behavior Detector | `modules/behavior_detector.py` | Archana | `artifacts/module2_config.json` | `assess_endpoint` |
| Risk Correlation Engine | `modules/correlation_engine.py` | Chaitra | `artifacts/module3_config.json` | `correlate` |

Streamlit, integration, and deployment remain with Aditya (`app.py` and `dashboard/`).

## Current adapter assumptions (pending review)

- Each config artifact is a JSON object produced offline. The dashboard does not tune it.
- Callables accept `config` as a keyword argument containing that object.
- Return values are dictionaries. The dashboard displays returned fields and does not replace missing fields with sample scores.
- Package metadata may be real public metadata. Module 2 endpoint activity must be harmless synthetic telemetry; Module 3 installation records must be synthetic. Keep their provenance distinct from real public npm metadata. The scaffold does not collect either from the operator's machine.
- A module must not install npm packages, scan a private host, or execute ransomware.

## Module 1 — `assess_package`

Owner: Sampreeth.

```python
def assess_package(package_name: str, version: str | None, config: dict) -> dict:
    ...
```

Conceptual input:

- `package_name`: npm package name supplied in the scanner.
- `version`: selected version, or `None` when the operator has not chosen one.
- `config`: contents of `artifacts/module1_config.json`.

Conceptual output:

- `risk_score`: number from 0 to 100.
- `indicators`: list of objects with a name, severity, and short evidence statement.
- `metadata`: object describing the package. Real registry metadata stays distinct from any simulated fields.
- `recommended_actions`: list of strings.

## Module 2 — `assess_endpoint`

Owner: Archana.

```python
def assess_endpoint(endpoint_id: str | None, events: object | None, config: dict) -> dict:
    ...
```

Conceptual input:

- `endpoint_id`: host label from a synthetic endpoint dataset; agree with Chaitra on the shared identifier.
- `events`: synthetic tabular log. Current display columns (timestamp, event type, path, process) are illustrative, not a validated input schema. Host identity, timestamp format/timezone, event vocabulary, and serialization remain to be agreed by Archana and Chaitra.
- `config`: contents of `artifacts/module2_config.json`.

Conceptual output:

- `risk_score`: number from 0 to 100.
- `indicators`: list of behavioral indicators.
- `timeseries`: timestamps paired with an activity count for the file-activity chart.
- `events`: rows that support the score.

Module 2 now receives validated synthetic events and a selected endpoint from `dashboard/pages/endpoint_analysis.py`. The page renders its scores, indicators, timeline, and supporting events. Uploads are held in Streamlit server memory, not saved to disk.

## Module 3 — `correlate`

Owner: Chaitra.

```python
def correlate(
    scenario: str,
    package_result: dict | None,
    endpoint_result: dict | None,
    installation_records: object | None,
    config: dict,
) -> dict:
    ...
```

Conceptual input:

- `scenario`: proposed UI fixture-selection context (`G1` through `G5`), not an input from which the detector may infer a result. Review whether it belongs in the runtime callable at all; ground truth must remain separate from inference evidence.
- `package_result`: the dictionary returned by Module 1, when available.
- `endpoint_result`: the dictionary returned by Module 2, when available.
- `installation_records`: rows with timestamp, package, version, endpoint, and source.
- `config`: contents of `artifacts/module3_config.json`.

Conceptual output:

- `package_risk_score`
- `endpoint_risk_score`
- `correlated_risk_score`
- `installation_records`
- `timeline`: ordered events
- `evidence`: statements that justify the correlation
- `assessment`: final security assessment for the selected scenario

Planned scenario groups, used as labels rather than as findings:

The incident action remains pending even when Module 3 is present until package and endpoint results and installation records are connected. Do not wire scenario labels or ground truth as a shortcut to an assessment. If the owners agree to retain fixture-selection context, use the group identifier (`G1`–`G5`) rather than the complete display label. Correlation must use actual package/version/host/timestamp evidence.

- G1: Linked supply-chain threat
- G2: Suspicious package only
- G3: Suspicious endpoint behavior only
- G4: Benign activity
- G5: Suspicious but unrelated events

## Offline evaluation artifact

`results/evaluation_summary.json` is the existing dashboard's optional export convention, not a filename required by Chaitra's prompt. Its schema needs manual agreement or an adapter to the independently produced evaluation outputs. When it is absent, the Research and Performance page shows **Not measured**. When a teammate exports it, the page can display these fields if they exist:

- `precision`, `recall`, `f1`, `false_positive_rate`
- `confusion_matrices`
- `scenarios`
- `execution_time_seconds`
- `memory_mb`

The dashboard does not calculate those fields.

Module 3 owns comparative evaluation and performance visualization outputs, including standalone-versus-combined results. Grouped cross-validation, training-only parameter selection, and held-out scenario separation are reviewed offline; the dashboard must not infer that these requirements were met merely because an artifact loads.
