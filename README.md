# RansomChain

Software Supply Chain Risk Assessment and Incident Investigation.

RansomChain is a course prototype for ISA 562 at George Mason University. This repository hosts the Streamlit workspace that will connect three independently developed detectors:

| Module | Responsibility | Owner | Future file |
| --- | --- | --- | --- |
| 1 | npm supply-chain detection | Sampreeth | `modules/supply_chain_detector.py` |
| 2 | Ransomware behavior detection | Archana | `modules/behavior_detector.py` |
| 3 | Risk correlation | Chaithra | `modules/correlation_engine.py` |

Streamlit integration and deployment: Aditya.

All three modules are integrated with their teammate-supplied configs, datasets, and offline evaluation artifacts. See [Module 3 dashboard integration](docs/module3_dashboard_integration.md) for scenario replay, session correlation, and combined evaluation. See [the integration record](docs/module12_integration.md) for runtime behavior, validation, and known limitations. The [teammate prompts](prompts/) are the development specifications. Module interfaces are documented in [docs/module_contracts.md](docs/module_contracts.md), with unresolved decisions in [docs/integration_review.md](docs/integration_review.md). The directory map is in [docs/repository_structure.md](docs/repository_structure.md).

The target runtime is Python 3.11. No FastAPI service, frontend framework, container platform, or external database is required.

## Local setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`.

The app uses paths relative to the repository root. Start it from that root so Streamlit can find `app.py`.

## Streamlit Community Cloud

1. Open [Streamlit Community Cloud](https://share.streamlit.io/) and choose **Create app**. Select the `main` branch for deployment.
2. In [Streamlit Community Cloud](https://share.streamlit.io/), create an app from `https://github.com/adityaraj079/ISA-562_PhishChain`.
3. Set the main file path to `app.py`.
4. Dependencies are read from `requirements.txt`. Under **Advanced settings → Python version**, select **3.11**. `runtime.txt` is only a project runtime note; it does not select Cloud's interpreter. See the [official deployment instructions](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy).
5. Deploy. The scaffold has no required secrets, so the Cloud secrets dialog can stay empty.

Cloud reads the light theme from `.streamlit/config.toml`. The workspace opens with task shortcuts and shows assessment results only after a user runs an analysis. Technical details are available in expandable sections rather than the primary workflow.

## Environment variables

The scaffold starts with no environment variables and no `.streamlit/secrets.toml`.

Keep future credentials out of Git:

- Put Cloud secrets in the Community Cloud secrets manager. Locally, use `.streamlit/secrets.toml`, which is gitignored.
- Shell variables such as a future registry token can be exported before `streamlit run`. Read them with `os.environ` inside the module that needs them.
- Do not commit `.env` files, tokens, private logs, or calibrated configs if those configs contain secrets.

`browser.gatherUsageStats` is disabled in the Streamlit config. The app does not read files from the operator's machine unless a log is uploaded. Uploaded files are sent to the Streamlit server and held in session memory; this scaffold does not save them to disk. On Community Cloud, that server is remote. Upload only harmless synthetic endpoint telemetry, as required by Module 2's prompt.

## Integrating a module

1. Read the owner's existing prompt in `prompts/`. The owner independently implements the module on their assigned branch. During manual PR review, compare their documented interface with the provisional adapter assumptions in `docs/module_contracts.md`; adapt the dashboard to the agreed interface rather than requiring a competing implementation.
2. Add the matching JSON object under `artifacts/`:
   - `artifacts/module1_config.json`
   - `artifacts/module2_config.json`
   - `artifacts/module3_config.json`
3. Produce that JSON with the offline training or calibration workflow. Do not train inside the Streamlit process.
4. Restart the app after adding or editing Python modules. `modules/registry.py` imports the callable and reads the config. If either is missing or invalid, the page shows **Module not integrated** instead of raising an exception. Package scanning and endpoint analysis are connected. Incident Investigation can replay provided scenarios or correlate session assessments with uploaded synthetic installation records.
5. Modules 1 and 2 retain their original evaluation artifacts and have separate Research and Performance views. The combined view reads Chaithra's `results/evaluation_summary.json`. Its per-model metrics, confusion matrices, scenario results, and benchmarks come from the independently supplied offline evaluation. Missing artifacts remain **Not measured**.

Illustrative interface text is not a research result. Simulated logs, if added later, need an explicit simulated-data label and must stay separate from real package metadata.

## Tests

```bash
pytest
```

The tests cover missing integrations, all navigation sections, both teammate detectors, package version selection, endpoint dataset validation and persistence, evaluation views, and reproduction of all six saved endpoint evaluation scores.

## Remaining integration work

- All three delivered modules are wired to their documented contracts. Review further changes through teammate PRs; preserve provenance and separation of inference evidence from ground truth.
- Resolve Module 2's returned status/config mismatch and grouped cross-validation limitation with its owner before making broader research claims.
- Correlation uses exact package/version/host matches and temporal evidence. A detected association does not establish causation; no live endpoint collection is performed.
- Keep combined evaluation limitations visible: synthetic telemetry and installations, fixed component configs, shared simulation mechanisms, and development-fitted deployment parameters.
- The scaffold is maintained on `main`. Review subsequent changes with `git status --short` and `git diff` before committing. Deployment can track this branch directly.

## Course constraints

This prototype must not install npm packages, collect private device data, or create or run ransomware. It also must not present placeholder values as measured precision, recall, F1, false-positive rate, timing, or memory.

## Teammate PR integration

| Owner | Assigned branch | PR target |
| --- | --- | --- |
| Sampreeth | `feature/module1-supply-chain` | `main` |
| Archana | `feature/module2-behavior` | `main` |
| Chaithra | `feature/module3-correlation` | `main` |

Each owner synchronizes with `main`, completes and approves their independent work, verifies their notebook/module/artifacts, and submits a PR. Review the [integration checklist](docs/integration_review.md) before manually merging. Do not merge teammate PRs automatically. A merge into `main` triggers the existing Streamlit deployment only if it tracks `main` and automatic redeployment is configured; this task has not inspected or changed those settings.

## Using the integrated pages

- **Package Scanner:** enter `ransomchain-test-hijacked-utils` for an offline simulated example, scan Latest, then choose a returned version and scan again. Other package names use public npm metadata, with local snapshot fallback.
- **Endpoint Analysis:** upload a synthetic CSV/JSON matching [the Module 2 schema](docs/module2_schema.md), then choose a host and analyze. For a demonstration, explicitly select Built-in synthetic dataset and choose the evaluation or calibration split.
- **Overview:** session assessment counts and independent flagged results; no automatic host monitoring.
- **Incident Investigation:** select your session assessments and upload synthetic installation records. Provided scenarios is an opt-in demonstration mode for the supplied G1–G5 cases. No unrelated scores or empty result tables are shown before an investigation.
- **Research and Performance:** choose Combined framework, Module 1, or Module 2. The combined view compares three approaches on the same controlled dataset and displays the owner's offline metrics and limitations.
