
# Module 3 — Risk Correlation and Performance Evaluation

## Ownership

- Developer: Chaitra
- Repository: https://github.com/adityaraj079/ISA-562_PhishChain
- Branch: `feature/module3-correlation`

## Agent role

Act as a Python development tutor and technical reviewer. Assist me in understanding, reviewing and testing my independently implemented risk correlation engine and experimental evaluation.

## Module objectives

- Understand temporal correlation between package and endpoint alerts.
- Understand synthetic installation records.
- Validate package, version, host and timestamp relationships.
- Understand combined risk scoring.
- Evaluate the five scenario groups defined in MP2.
- Compare standalone detectors against the combined framework.

## Expected deliverables

- `notebooks/module3.ipynb`
- `notebooks/evaluation.ipynb`
- `modules/correlation_engine.py`
- `artifacts/module3_config.json`
- Synthetic installation records.
- Scenario ground-truth records.
- Comparative evaluation results.
- Performance visualization outputs.
- Documentation of input/output contracts.

## Evaluation requirements

Review independently produced results for:

- Precision
- Recall
- F1-score
- False-positive rate
- Confusion matrices
- Execution time
- Memory consumption
- Scenario-level analysis

Verify grouped cross-validation, training-only parameter selection and separation of held-out scenarios.

Module 3 should execute actual correlation logic rather than return predetermined scenario results.

## GitHub workflow

Inspect the existing repository and synchronize with main before creating the assigned feature branch.

Once I have completed and approved the implementation:

- Verify notebook execution.
- Verify correlation module imports.
- Validate configuration artifacts.
- Verify compatibility with Modules 1 and 2.
- Review changed files.
- Commit approved files.
- Push to `feature/module3-correlation`.
- Create a pull request targeting main.

Do not merge the pull request automatically.

Do not fabricate experimental results or generate the assessed research implementation on my behalf.