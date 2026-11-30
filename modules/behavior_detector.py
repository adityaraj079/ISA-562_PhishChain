"""
Module 2 - Ransomware Behavior Detector
Project: RansomChain

AI-assisted prototype for analyzing harmless
synthetic endpoint telemetry.
"""

import pandas as pd
import numpy as np


def assess_endpoint(
    endpoint_id: str | None,
    events: object | None,
    config: dict
) -> dict:

    # 1. Input validation
    if events is None:
        raise ValueError("No endpoint events provided")

    if not isinstance(events, pd.DataFrame):
        raise ValueError("Endpoint events must be a DataFrame")

    if events.empty:
        raise ValueError("Endpoint dataset is empty")

    required_columns = {
        "timestamp",
        "endpoint_id",
        "event_type",
        "path",
        "process"
    }

    missing_columns = required_columns - set(events.columns)

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {sorted(missing_columns)}"
        )

    timestamps = pd.to_datetime(
        events["timestamp"],
        errors="coerce",
        utc=True
    )

    if timestamps.isna().any():
        raise ValueError("Invalid timestamps in endpoint dataset")

    if endpoint_id is None:
        raise ValueError("Endpoint ID is required")

    if endpoint_id not in events["endpoint_id"].values:
        raise ValueError(
            f"Endpoint {endpoint_id} not found in dataset"
        )

    if not isinstance(config, dict):
        raise ValueError("Configuration must be a dictionary")

    if not config:
        raise ValueError("Configuration is empty")

    required_config = {
        "window_minutes",
        "features",
        "baseline",
        "weights"
    }

    missing_config = required_config - set(config)

    if missing_config:
        raise ValueError(
            f"Missing configuration fields: {sorted(missing_config)}"
        )

    # 2. Select endpoint
    df = events.copy()
    df["timestamp"] = timestamps

    df = df.loc[
        df["endpoint_id"] == endpoint_id
    ].sort_values("timestamp").copy()

    # 3. Read configuration
    window = config["window_minutes"]
    features = config["features"]
    baseline = config["baseline"]
    weights = config["weights"]

    if not isinstance(window, int) or window < 1:
        raise ValueError("Invalid rolling window size")

    if not features or len(set(features)) != len(features):
        raise ValueError("Invalid feature list")

    if any(f not in baseline or f not in weights for f in features):
        raise ValueError("Missing feature configuration")

    weight_values = np.array(
        [weights[f] for f in features],
        dtype=float
    )

    if (
        not np.isfinite(weight_values).all()
        or (weight_values < 0).any()
        or not np.isclose(weight_values.sum(), 1.0)
    ):
        raise ValueError("Invalid feature weights")

    # 4. Extract rolling-window features
    minute_features = (
        df.groupby([
            pd.Grouper(key="timestamp", freq="1min"),
            "event_type"
        ])
        .size()
        .unstack(fill_value=0)
        .asfreq("1min", fill_value=0)
        .reindex(columns=features, fill_value=0)
    )

    rolling_features = minute_features.rolling(
        window=window,
        min_periods=window
    ).sum().dropna()

    if rolling_features.empty:
        raise ValueError(
            "Insufficient events for rolling-window analysis"
        )

    # 5. Normalize against benign baseline
    normalized = pd.DataFrame(
        index=rolling_features.index
    )

    for feature in features:
        mean = float(baseline[feature]["mean"])
        std = float(baseline[feature]["std"])

        if not np.isfinite([mean, std]).all() or std <= 0:
            raise ValueError(
                f"Invalid baseline for {feature}"
            )

        normalized[feature] = (
            rolling_features[feature] - mean
        ) / std

    # 6. Calculate prototype weighted anomaly score
    deviations = normalized.abs()

    weighted = deviations.mul(
        pd.Series(weights).reindex(features),
        axis=1
    ).sum(axis=1)

    window_scores = (
        weighted / (1.0 + weighted) * 100
    )

    risk_score = float(window_scores.mean())

    # 7. Summarize feature deviations
    indicators = []

    for feature in features:
        indicators.append({
            "name": feature,
            "mean_absolute_deviation": round(
                float(deviations[feature].mean()), 4
            ),
            "weight": float(weights[feature]),
            "description": (
                "Deviation from synthetic benign baseline"
            )
        })

    # 8. Create activity timeline
    activity = minute_features.sum(axis=1)

    timeseries = [
        {
            "timestamp": timestamp.isoformat(),
            "count": int(count)
        }
        for timestamp, count in activity.items()
    ]

    # 9. Prepare supporting synthetic event records
    evidence = df.copy()

    evidence["timestamp"] = evidence[
        "timestamp"
    ].map(lambda value: value.isoformat())

    evidence_events = evidence[
        [
            "timestamp",
            "endpoint_id",
            "event_type",
            "path",
            "process"
        ]
    ].to_dict(orient="records")

    # 10. Return results
    return {
        "endpoint_id": endpoint_id,
        "risk_score": round(risk_score, 2),
        "indicators": indicators,
        "timeseries": timeseries,
        "events": evidence_events,
        "total_events": int(len(df)),
        "windows_analyzed": int(len(rolling_features)),
        "status": "uncalibrated_prototype",
        "data_source": "synthetic"
    }