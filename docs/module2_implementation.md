# Module 2 - Ransomware Behavior Detector

## Project
RansomChain

## Developer
Archana Haridas

## Overview
Module 2 analyzes harmless synthetic endpoint telemetry
to identify deviations from benign file activity.

## Dataset
- Total synthetic events: 10,000
- Total endpoints: 20
- Calibration endpoints: 14
- Evaluation endpoints: 6
- Calibration records: 7,000
- Evaluation records: 3,000
- Random seed: 42

## Behavioral Features
- File read
- File write
- File create
- File rename

## Methodology
1. Validate endpoint telemetry.
2. Isolate the selected endpoint.
3. Normalize timestamps.
4. Calculate three-minute rolling-window features.
5. Normalize features against the benign baseline.
6. Calculate weighted absolute deviations.
7. Transform anomaly scores to a bounded 0-100 scale.
8. Compare the endpoint score with the selected threshold.

## Prototype Configuration

| Feature | Weight |
|---|---:|
| File read | 0.10 |
| File write | 0.35 |
| File create | 0.15 |
| File rename | 0.40 |

Detection threshold: 50.08

The weights were manually selected.
The threshold was selected using calibration data.

## Experimental Results

### Calibration
- Correct classifications: 14/14
- Accuracy: 100%

### Held-out Evaluation

| Metric | Result |
|---|---:|
| Accuracy | 83.33% |
| Precision | 66.67% |
| Recall | 100% |
| F1 score | 80% |
| False-positive rate | 25% |

### Confusion Matrix
- True positives: 2
- True negatives: 3
- False positives: 1
- False negatives: 0

HOST-016 was a legitimate bulk file operation
incorrectly classified as suspicious.

## Dashboard Integration
The Streamlit Endpoint Analysis page supports:
- Built-in synthetic datasets
- Synthetic CSV and JSON uploads
- Endpoint selection
- Behavioral anomaly scoring
- Risk classification
- File activity visualization
- Indicator breakdown
- Supporting event records
- JSON results download

## Runtime Interface

Module: modules/behavior_detector.py

Entrypoint:
assess_endpoint(endpoint_id, events, config)

Primary output fields:
- risk_score
- indicators
- timeseries
- events

Configuration:
artifacts/module2_config.json

## Automated Testing
- Total project tests passed: 21
- Failed tests: 0
- Module 2 regression tests: 3

## Running the Application

Activate the project virtual environment:

    source .venv/bin/activate

Launch Streamlit:

    python -m streamlit run app.py

Run automated tests:

    python -m pytest -v

## Limitations
- Synthetic telemetry only.
- Small held-out evaluation dataset.
- Manually selected feature weights.
- Potential false-positive alerts.
- Grouped cross-validation not performed.
- Real-world ransomware detection has not been validated.
- Anomaly scores are not ransomware probabilities.
- Positive automated dashboard UI testing remains pending.

## Development Disclosure
The prototype was developed with AI-assisted coding
and debugging support.
