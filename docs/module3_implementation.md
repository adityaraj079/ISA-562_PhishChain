
# Module 3 - Risk Correlation and Performance Evaluation

## Overview

Module 3 integrates the supply-chain detector and ransomware
behavior detector to identify potentially related security
signals using synthetic package installation records.

## Implementation

The correlation engine is implemented in Python in
modules/correlation_engine.py.

The engine performs:

- Independent detector score validation
- Package name and version matching
- Endpoint identifier matching
- UTC timestamp normalization
- Rolling-window behavior score reconstruction
- Temporal correlation within a 24-hour observation window
- Weighted combined risk scoring
- Evidence and timeline generation

Scenario labels are not used to determine correlation outcomes.

## Input Contract

The correlate() function accepts:

- scenario: Interface context, excluded from detection logic
- package_result: Module 1 assessment dictionary
- endpoint_result: Module 2 assessment dictionary
- installation_records: Synthetic installation records
- config: Module 3 configuration dictionary

Installation records contain timestamp, package, version,
endpoint and source fields.

## Output Contract

The engine returns individual detector scores, combined risk
score, installation records, timeline, supporting evidence,
assessment and Boolean detection flags.

A correlated alert indicates an association between suspicious
signals and does not establish causation.

## Experimental Dataset

The controlled experimental dataset consists of:

- 100 scenarios across five scenario groups
- 20 npm package families
- 40 ordinary package release observations
- 60 simulated suspicious package release observations
- 50,000 synthetic endpoint events
- 100 synthetic installation records

Ground-truth labels are assigned during scenario construction
before detector execution.

Real npm metadata is reused from Module 1. Endpoint telemetry
is generated using the simulation methodology of Module 2.

## Evaluation Methodology

Five-fold grouped cross-validation is performed using npm
package families as grouping identifiers.

Module 1 and Module 2 configurations remain fixed.
Module 3 window thresholds are selected using training
partitions only during cross-validation.

The final deployment configuration is calibrated separately
using the complete development dataset.

The evaluation compares three approaches against the same
target outcome: linked supply-chain-associated scenarios (G1).

## Performance Evaluation

The evaluation reports precision, recall, F1-score,
false-positive rate, accuracy and confusion matrices.

Runtime and peak Python-traced memory are measured using
five repeated benchmark trials at varying scenario counts.

Network retrieval is excluded from runtime measurements.
Different retained output structures affect memory comparisons.

Experimental results and six research figures are stored
in results/module3/.

## Reproducibility

Python version: 3.11
Random seed: 562

Install dependencies:

    python -m pip install -r requirements.txt
    python -m pip install ipykernel nbconvert matplotlib seaborn psutil

Execute notebooks in the following order:

1. notebooks/module3.ipynb
2. notebooks/evaluation.ipynb

Run automated tests:

    python -m pytest -q

Detailed software versions and hardware information are
recorded in results/module3/environment_details.json.

## Validation

Module 3 includes 17 automated unit tests covering exact
matching, temporal boundaries, missing evidence, independent
thresholds and scenario-label independence.

The complete repository test suite passed all 53 tests
during local validation.

## Limitations

- Endpoint telemetry and installation records are synthetic.
- Ordinary npm releases are treated as benign experimental
  observations rather than independently verified safe releases.
- Simulation mechanisms are shared across validation folds.
- Qualifying window timestamps approximate behavior onset.
- Temporal association does not demonstrate causation.
- The evaluation does not establish production detection rates.
- Component detectors are not retrained within each fold.
- Unrelated activity occurring on the same host within the
  observation window may produce misleading correlations.

## Future Work

- Evaluate using independently collected endpoint telemetry.
- Incorporate process-level installation provenance.
- Validate against unseen incident and behavior templates.
- Improve temporal attribution and behavioral feature coverage.
