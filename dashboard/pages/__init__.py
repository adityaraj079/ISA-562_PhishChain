"""Page registry for the RansomChain navigation."""

from dashboard.pages import (
    endpoint_analysis,
    incident_investigation,
    overview,
    package_scanner,
    research,
)

PAGES: list[tuple[str, object]] = [
    ("Overview", overview.render),
    ("Package Scanner", package_scanner.render),
    ("Endpoint Analysis", endpoint_analysis.render),
    ("Incident Investigation", incident_investigation.render),
    ("Research and Performance", research.render),
]
