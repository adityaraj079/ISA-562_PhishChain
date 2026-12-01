
"""Module 3 - Risk Correlation Engine
Project: RansomChain
"""

import math
import json
from pathlib import Path

import pandas as pd


def _score(result):
    """Extract a valid detector risk score."""
    if not result or result.get("error"):
        return None

    try:
        value = float(result["risk_score"])

        if math.isfinite(value) and 0 <= value <= 100:
            return value

    except (KeyError, TypeError, ValueError):
        pass

    return None


def _time(value):
    """Convert timestamps to UTC."""
    return pd.to_datetime(value, utc=True, errors="coerce")


def suspicious_onsets(endpoint_result, behavior_config, threshold):
    """Reconstruct qualifying behavior windows from Module 2 events."""

    events = pd.DataFrame(endpoint_result.get("events", []))

    required = {"timestamp", "endpoint_id", "event_type"}

    if events.empty or not required.issubset(events.columns):
        return []

    events = events.loc[
        events["endpoint_id"] == endpoint_result.get("endpoint_id")
    ].copy()

    events["timestamp"] = _time(events["timestamp"])

    if events.empty or events["timestamp"].isna().any():
        return []

    features = behavior_config["features"]
    window = behavior_config["window_minutes"]

    counts = (
        events.groupby([
            pd.Grouper(key="timestamp", freq="1min"),
            "event_type"
        ])
        .size()
        .unstack(fill_value=0)
        .asfreq("1min", fill_value=0)
        .reindex(columns=features, fill_value=0)
    )

    rolling = counts.rolling(
        window,
        min_periods=window
    ).sum().dropna()

    weighted = pd.Series(0.0, index=rolling.index)

    for feature in features:
        baseline = behavior_config["baseline"][feature]

        deviation = (
            (rolling[feature] - baseline["mean"])
            / baseline["std"]
        ).abs()

        weighted += (
            deviation * behavior_config["weights"][feature]
        )

    scores = 100 * weighted / (1 + weighted)

    above_threshold = scores >= threshold

    starts = (
        above_threshold
        & ~above_threshold.shift(1, fill_value=False)
    )

    return [
        end - pd.Timedelta(minutes=window - 1)
        for end in scores.index[starts]
    ]


def correlate(
    scenario: str,
    package_result: dict | None,
    endpoint_result: dict | None,
    installation_records: object | None,
    config: dict,
) -> dict:
    """
    Correlate independent package and endpoint assessments.

    Scenario labels are retained for interface compatibility
    but are not used to determine detection results.
    """

    package_result = package_result or {}
    endpoint_result = endpoint_result or {}

    package_score = _score(package_result)
    endpoint_score = _score(endpoint_result)

    package_threshold = float(config["package_threshold"])
    endpoint_threshold = float(config["endpoint_threshold"])
    alpha = float(config["alpha"])
    hours = float(config["observation_window_hours"])

    window_threshold = float(
        config.get("window_threshold", endpoint_threshold)
    )

    parameters = [
        package_threshold,
        endpoint_threshold,
        alpha,
        hours,
        window_threshold
    ]

    if not all(math.isfinite(x) for x in parameters):
        raise ValueError("Invalid correlation configuration")

    if not (
        0 <= package_threshold <= 100
        and 0 <= endpoint_threshold <= 100
        and 0 <= window_threshold <= 100
        and 0 <= alpha <= 1
        and 0 < hours <= 168
    ):
        raise ValueError("Invalid correlation configuration")

    package_flagged = (
        package_score is not None
        and package_score >= package_threshold
    )

    endpoint_flagged = (
        endpoint_score is not None
        and endpoint_score >= endpoint_threshold
    )

    evidence = []
    timeline = []
    records = []
    matches = []
    linked = False

    # Validate synthetic installation records.
    if installation_records is not None:

        if isinstance(installation_records, dict):
            installation_records = [installation_records]

        df = pd.DataFrame(installation_records)

        required = {
            "timestamp",
            "package",
            "version",
            "endpoint",
            "source"
        }

        if not df.empty and required.issubset(df.columns):

            for row in df.to_dict("records"):

                timestamp = _time(row["timestamp"])

                if pd.isna(timestamp):
                    continue

                if str(row["source"]).lower() != "synthetic":
                    continue

                clean_record = {
                    key: str(row[key])
                    for key in [
                        "package",
                        "version",
                        "endpoint",
                        "source"
                    ]
                }

                clean_record["timestamp"] = timestamp.isoformat()
                records.append(clean_record)

                # Match package, version and endpoint.
                if (
                    package_result.get("package")
                    and package_result.get("version")
                    and endpoint_result.get("endpoint_id")
                    and row["package"] == package_result["package"]
                    and row["version"] == package_result["version"]
                    and row["endpoint"] == endpoint_result["endpoint_id"]
                ):
                    matches.append(timestamp)

        elif not df.empty:
            evidence.append(
                "Installation records lack required fields."
            )

    # Temporal correlation requires both independent signals.
    if package_flagged and endpoint_flagged and matches:

        behavior_config = config.get("behavior_config")

        if behavior_config is None:

            config_path = (
                Path(__file__).resolve().parents[1]
                / "artifacts"
                / "module2_config.json"
            )

            with config_path.open("r", encoding="utf-8") as file:
                behavior_config = json.load(file)

        onsets = suspicious_onsets(
            endpoint_result,
            behavior_config,
            window_threshold
        )

        if not onsets:
            evidence.append(
                "No qualifying behavior window available."
            )

        valid_pairs = []

        for install_time in matches:
            for behavior_time in onsets:

                elapsed = behavior_time - install_time

                if (
                    pd.Timedelta(0) < elapsed
                    <= pd.Timedelta(hours=hours)
                ):
                    valid_pairs.append(
                        (install_time, behavior_time)
                    )

        if valid_pairs:

            install_time, behavior_time = min(
                valid_pairs,
                key=lambda pair: (pair[1], -pair[0].value)
            )

            linked = True

            elapsed_minutes = (
                behavior_time - install_time
            ).total_seconds() / 60

            evidence.append(
                "Exact package, version and endpoint match."
            )

            evidence.append(
                f"Qualifying behavior window starts "
                f"{elapsed_minutes:.1f} minutes after installation."
            )

            timeline = [
                {
                    "timestamp": install_time.isoformat(),
                    "event": "Synthetic installation",
                    "source": "synthetic"
                },
                {
                    "timestamp": behavior_time.isoformat(),
                    "event": "Qualifying window onset",
                    "source": "synthetic"
                }
            ]

        else:
            evidence.append(
                "No qualifying behavior onset after installation "
                "within the observation window."
            )

    elif package_flagged and endpoint_flagged:

        evidence.append(
            "No matching synthetic installation record."
        )

    # Determine the final assessment.
    combined_score = None

    if linked:

        combined_score = round(
            alpha * package_score
            + (1 - alpha) * endpoint_score,
            4
        )

        assessment = (
            "Correlated threat signal (not proof of causation)"
        )

    elif package_score is None or endpoint_score is None:

        assessment = "Insufficient assessment evidence"

    elif package_flagged and endpoint_flagged:

        assessment = (
            "Both signals present; correlation not established"
        )

    elif package_flagged:

        assessment = "Package-only alert"

    elif endpoint_flagged:

        assessment = "Behavior-only alert"

    else:

        assessment = "No alert at configured thresholds"

    return {
        "package_risk_score": package_score,
        "endpoint_risk_score": endpoint_score,
        "correlated_risk_score": combined_score,
        "installation_records": records,
        "timeline": timeline,
        "evidence": evidence,
        "assessment": assessment,
        "correlated": linked,
        "package_flagged": package_flagged,
        "endpoint_flagged": endpoint_flagged
    }
