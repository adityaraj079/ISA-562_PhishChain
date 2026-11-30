# Module 2 - Endpoint Telemetry Schema

## Input Data

Module 2 accepts synthetic endpoint telemetry
in CSV or JSON format.

### Required Fields

| Field | Type | Description |
|---|---|---|
| timestamp | Datetime | UTC event timestamp |
| endpoint_id | String | Unique endpoint identifier |
| event_type | String | File activity category |
| path | String | Synthetic file path |
| process | String | Process associated with the event |

### Supported Event Types

- file_read
- file_write
- file_create
- file_rename

### Example Record

{
    "timestamp": "2026-01-01T10:00:05Z",
    "endpoint_id": "HOST-001",
    "event_type": "file_write",
    "path": "documents/file_10.txt",
    "process": "editor"
}

## Detector Interface

Module: modules.behavior_detector

Entrypoint:
assess_endpoint(endpoint_id, events, config)

### Input Parameters

- endpoint_id: Selected endpoint identifier.
- events: Pandas DataFrame containing telemetry.
- config: Dictionary containing detector configuration.

### Output Fields

| Field | Type |
|---|---|
| endpoint_id | String |
| risk_score | Float, 0-100 |
| indicators | List of dictionaries |
| timeseries | List of dictionaries |
| events | List of dictionaries |
| total_events | Integer |
| windows_analyzed | Integer |
| status | String |
| data_source | String |

## Configuration

Configuration file: artifacts/module2_config.json

- window_minutes
- features
- baseline
- weights
- threshold
- random_seed
- data_source
- status
- calibration_endpoints
- evaluation_endpoints

## Classification

- Score below 50.08: Benign
- Score at or above 50.08: Suspicious

Classification is applied using the configured threshold.

## Limitations

This is a synthetic research prototype.
Risk scores represent behavioral anomalies,
not ransomware probabilities.

Real-world detection performance has not been validated.

## Development Disclosure

AI-assisted coding and debugging were used
during prototype development.
