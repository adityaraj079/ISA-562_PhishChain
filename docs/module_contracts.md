# Module contracts

These contracts describe the future Python modules. The functions are not implemented in this repository. The dashboard loads a module only when the file, the callable, and a calibrated JSON config are all present. Until then every page reports **Module not integrated** and continues to run.

Training and parameter calibration stay offline. The Streamlit process only reads the finished config and calls the function.

| Module | File | Owner | Config artifact | Callable |
| --- | --- | --- | --- | --- |
| npm Supply-Chain Detector | `modules/supply_chain_detector.py` | Sampreeth | `artifacts/module1_config.json` | `assess_package` |
| Ransomware Behavior Detector | `modules/behavior_detector.py` | Archana | `artifacts/module2_config.json` | `assess_endpoint` |
| Risk Correlation Engine | `modules/correlation_engine.py` | Chaitra | `artifacts/module3_config.json` | `correlate` |

Streamlit, integration, and deployment remain with Aditya (`app.py` and `dashboard/`).

## Shared rules

- Each config artifact is a JSON object produced offline. The dashboard does not tune it.
- Callables accept `config` as a keyword argument containing that object.
- Return values are dictionaries. The dashboard displays returned fields and does not replace missing fields with sample scores.
- Package metadata may be real public metadata. Endpoint logs, installation records, and alerts used for experiments must be labeled simulated or authorized research data. The scaffold does not collect either from the operator's machine.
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

- `endpoint_id`: host label from an authorized dataset.
- `events`: tabular log supplied by the operator or by a research fixture. Expected columns are timestamp, event type, path, and process.
- `config`: contents of `artifacts/module2_config.json`.

Conceptual output:

- `risk_score`: number from 0 to 100.
- `indicators`: list of behavioral indicators.
- `timeseries`: timestamps paired with an activity count for the file-activity chart.
- `events`: rows that support the score.

The current scaffold previews uploads only. Even when the module is available, execution remains pending until endpoint inventory, validated event parsing, and full output rendering are connected in `dashboard/pages/endpoint_analysis.py`. Uploads are held in Streamlit server memory, not saved to disk.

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

- `scenario`: one of the planned groups `G1` through `G5`.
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

The incident action remains pending even when Module 3 is present until package and endpoint results and installation records are connected. Pass the group identifier (`G1`–`G5`), not the complete display label, when wiring this call.

- G1: Linked supply-chain threat
- G2: Suspicious package only
- G3: Suspicious endpoint behavior only
- G4: Benign activity
- G5: Suspicious but unrelated events

## Offline evaluation artifact

`results/evaluation_summary.json` is optional. When it is absent, the Research and Performance page shows **Not measured**. When a teammate exports it, the page can display these fields if they exist:

- `precision`, `recall`, `f1`, `false_positive_rate`
- `confusion_matrices`
- `scenarios`
- `execution_time_seconds`
- `memory_mb`

The dashboard does not calculate those fields.
