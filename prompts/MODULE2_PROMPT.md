# Module 2 — Ransomware Behavior Detector

## Ownership

- Developer: Archana
- Repository: https://github.com/adityaraj079/ISA-562_PhishChain
- Branch: `feature/module2-behavior`

## Agent role

Act as a Python development tutor and technical reviewer. Assist me in understanding, reviewing and testing my independently implemented endpoint behavior detector.

## Module objectives

- Understand endpoint event log schemas.
- Prepare reproducible synthetic endpoint datasets.
- Understand rolling-window behavioral analysis.
- Understand baseline normalization and weighted scoring.
- Calibrate feature weights and detection thresholds.
- Evaluate behavior detection on held-out scenarios.

All endpoint activity must be represented through harmless synthetic telemetry. Do not create or execute ransomware.

## Expected deliverables

- `notebooks/module2.ipynb`
- `modules/behavior_detector.py`
- `artifacts/module2_config.json`
- Synthetic endpoint log datasets.
- Module 2 evaluation results.
- Documentation of log schema and input/output contracts.

## Validation

Review my independently written implementation for:

- Correct handling of timestamps and host identifiers.
- Reproducibility using fixed random seeds.
- Separation of training and evaluation data.
- Compatibility with the existing Streamlit application.
- Compatibility with Module 3 correlation requirements.

## GitHub workflow

Inspect the existing repository and synchronize with main before creating the assigned feature branch.

Once I have completed and approved the implementation:

- Verify notebook execution.
- Verify Python module imports.
- Validate configuration artifacts and sample logs.
- Review changed files.
- Commit approved files.
- Push to `feature/module2-behavior`.
- Create a pull request targeting main.

Do not merge the pull request automatically.

Do not generate the assessed detector, experimental results or scientific submission on my behalf.