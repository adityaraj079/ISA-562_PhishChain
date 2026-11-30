"""Module 1 - npm Supply-Chain Detector (owner: Sampreeth).

Scores a single npm package version for *update anomalies* that are commonly
seen in supply-chain compromises (event-stream 2018, ua-parser-js 2021,
coa/rc 2021, node-ipc 2022): a new install-time script, a new publishing
account, a release after a long dormant period, an unexpected jump in
package size, new dependencies, a removed/changed repository link, unusual
version jumps, and typosquat-like names.

Pipeline
--------
1. ``fetch_packument``   - read public registry metadata (or a local fixture /
                           snapshot). Nothing is installed or executed.
2. ``extract_features``  - compare the selected version with the version that
                           was published immediately before it.
3. ``normalize_features``- map every raw feature to [0, 1] using caps that were
                           learned offline from *benign training* versions.
4. ``weighted_score``    - risk = 100 * sum(w_i * x_i), with sum(w_i) = 1. The
                           weights and the alert threshold are calibrated
                           offline in ``notebooks/module1.ipynb`` and stored in
                           ``artifacts/module1_config.json``.
5. ``assess_package``    - dashboard entrypoint returning score, indicators,
                           metadata and recommended actions.

The score is a *risk signal*, never proof of malware. Missing metadata is
reported explicitly and contributes 0 to the score (it is never imputed as
suspicious or benign evidence).

Runtime dependencies: Python >= 3.10 standard library + ``requests``.
"""

from __future__ import annotations

import json
import math
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

PROJECT_ROOT = Path(__file__).resolve().parents[1]
METADATA_DIR = PROJECT_ROOT / "data" / "npm_metadata"
SNAPSHOT_DIR = METADATA_DIR / "real"
FIXTURE_DIR = METADATA_DIR / "test_packages"

REGISTRY_URL = "https://registry.npmjs.org/"
INSTALL_HOOKS = ("preinstall", "install", "postinstall")
DISCLAIMER = (
    "Suspicious metadata is a risk signal, not definitive proof of malware. "
    "Review the package source before drawing conclusions."
)

# Order matters: it is the column order used for calibration and in the config.
FEATURE_NAMES: tuple[str, ...] = (
    "install_script_added",
    "install_script_present",
    "new_publisher",
    "maintainer_change",
    "dormancy",
    "size_change",
    "file_count_change",
    "new_dependencies",
    "repository_changed",
    "version_jump",
    "typosquat",
)

FEATURE_DESCRIPTIONS: dict[str, str] = {
    "install_script_added": "A preinstall/install/postinstall hook appears that the previous version did not have.",
    "install_script_present": "The version runs a script automatically at install time.",
    "new_publisher": "The publishing account has never published an earlier version of this package.",
    "maintainer_change": "The maintainer list differs from the previous version (Jaccard distance).",
    "dormancy": "Long gap between this release and the previous one.",
    "size_change": "Unpacked size changed sharply relative to the previous version.",
    "file_count_change": "Number of files changed sharply relative to the previous version.",
    "new_dependencies": "Runtime dependencies were added compared with the previous version.",
    "repository_changed": "The source repository link was removed or points somewhere new.",
    "version_jump": "Version number jumps more than one major release or is not valid semver.",
    "typosquat": "Package name is one or two edits away from a popular package name.",
}

_SEMVER = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$")
_PACKAGE_NAME = re.compile(r"^(?:@[a-z0-9][a-z0-9._~-]*/)?[a-z0-9][a-z0-9._~-]*$")
_CACHE: dict[str, tuple[float, dict]] = {}
_CACHE_TTL_SECONDS = 600


# --------------------------------------------------------------------------- #
# 1. Metadata access
# --------------------------------------------------------------------------- #
class MetadataUnavailable(RuntimeError):
    """Raised when no registry, snapshot or fixture metadata can be found."""


def _safe_filename(package_name: str) -> str:
    return package_name.replace("@", "").replace("/", "__")


def _read_json(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def fetch_packument(
    package_name: str,
    *,
    fixture_prefix: str = "ransomchain-test-",
    allow_network: bool = True,
    timeout: float = 15.0,
) -> tuple[dict, str]:
    """Return ``(packument, source)``.

    Lookup order: harmless local test fixture (simulated, only for names with
    ``fixture_prefix``) -> in-memory cache -> live public registry -> local
    snapshot of real registry metadata.
    """
    if fixture_prefix and package_name.startswith(fixture_prefix):
        data = _read_json(FIXTURE_DIR / f"{_safe_filename(package_name)}.packument.json")
        if data is None:
            raise MetadataUnavailable(f"No local test fixture for {package_name}.")
        return data, "local harmless test fixture (simulated metadata)"

    cached = _CACHE.get(package_name)
    if cached and time.time() - cached[0] < _CACHE_TTL_SECONDS:
        return cached[1], "npm public registry (real metadata, cached)"

    network_error: str | None = None
    if allow_network:
        try:
            import requests  # local import keeps the module importable without it

            url = REGISTRY_URL + quote(package_name, safe="@")
            response = requests.get(url, timeout=timeout, headers={"Accept": "application/json"})
            if response.status_code == 404:
                raise MetadataUnavailable(f"Package {package_name!r} was not found on the npm registry.")
            response.raise_for_status()
            data = response.json()
            if isinstance(data, dict) and isinstance(data.get("versions"), dict):
                _CACHE[package_name] = (time.time(), data)
                return data, "npm public registry (real metadata)"
            network_error = "unexpected registry response"
        except MetadataUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001 - fall back to the local snapshot
            network_error = type(exc).__name__

    data = _read_json(SNAPSHOT_DIR / f"{_safe_filename(package_name)}.json")
    if data is not None:
        return data, "local snapshot of npm public registry (real metadata)"
    raise MetadataUnavailable(
        f"Registry metadata for {package_name!r} is unavailable"
        + (f" ({network_error})." if network_error else ".")
    )


# --------------------------------------------------------------------------- #
# 2. Feature extraction
# --------------------------------------------------------------------------- #
def parse_semver(version: str) -> tuple[int, int, int, str] | None:
    match = _SEMVER.match(version or "")
    if not match:
        return None
    major, minor, patch, pre = match.groups()
    return int(major), int(minor), int(patch), pre or ""


def _parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def ordered_versions(packument: dict) -> list[str]:
    """Versions sorted by publish time (falls back to semver order)."""
    versions = packument.get("versions") or {}
    times = packument.get("time") or {}

    def key(v: str) -> tuple:
        ts = _parse_time(times.get(v))
        sv = parse_semver(v) or (0, 0, 0, "")
        return (ts.timestamp() if ts else float("inf"), sv[:3])

    return sorted(versions, key=key)


def previous_version(packument: dict, version: str) -> str | None:
    order = ordered_versions(packument)
    if version not in order:
        return None
    idx = order.index(version)
    return order[idx - 1] if idx > 0 else None


def _install_hooks(manifest: dict) -> list[str]:
    scripts = manifest.get("scripts")
    if not isinstance(scripts, dict):
        return []
    return [hook for hook in INSTALL_HOOKS if isinstance(scripts.get(hook), str) and scripts[hook].strip()]


def _publisher(manifest: dict) -> str | None:
    user = manifest.get("_npmUser")
    if isinstance(user, dict) and user.get("name"):
        return str(user["name"]).lower()
    if isinstance(user, str) and user:
        return user.split("<")[0].strip().lower()
    return None


def _maintainers(manifest: dict) -> set[str] | None:
    raw = manifest.get("maintainers")
    if not isinstance(raw, list) or not raw:
        return None
    names = set()
    for item in raw:
        if isinstance(item, dict) and item.get("name"):
            names.add(str(item["name"]).lower())
        elif isinstance(item, str):
            names.add(item.split("<")[0].strip().lower())
    return names or None


def _repository(manifest: dict) -> str | None:
    repo = manifest.get("repository")
    if isinstance(repo, dict):
        repo = repo.get("url")
    if not isinstance(repo, str) or not repo.strip():
        return None
    repo = repo.strip().lower()
    repo = re.sub(r"^(git\+|git://|ssh://git@|https?://|git@)", "", repo)
    repo = repo.replace("github.com:", "github.com/")
    return re.sub(r"(\.git)?/?$", "", repo)


def _dist_number(manifest: dict, field: str) -> float | None:
    dist = manifest.get("dist")
    value = dist.get(field) if isinstance(dist, dict) else None
    return float(value) if isinstance(value, (int, float)) and value > 0 else None


def levenshtein(a: str, b: str, limit: int = 3) -> int:
    """Edit distance with early exit once it exceeds ``limit``."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        if min(cur) > limit:
            return limit + 1
        prev = cur
    return prev[-1]


def typosquat_target(package_name: str, popular_names: list[str]) -> tuple[str | None, int | None]:
    bare = package_name.split("/")[-1].lower()
    best: tuple[str | None, int | None] = (None, None)
    for target in popular_names:
        if bare == target or package_name.lower() == target:
            return None, None  # it *is* the popular package
        dist = levenshtein(bare, target, limit=2)
        if dist <= 2 and len(target) >= 4 and (best[1] is None or dist < best[1]):
            best = (target, dist)
    return best


def extract_features(
    packument: dict,
    version: str,
    popular_names: list[str] | None = None,
) -> tuple[dict[str, float | None], dict[str, Any]]:
    """Return ``(raw_features, evidence)`` for ``version``.

    A raw value of ``None`` means the metadata needed for that feature is
    missing. Raw values are *not* yet normalized.
    """
    versions = packument.get("versions") or {}
    if version not in versions:
        raise KeyError(f"Version {version!r} not present in metadata.")
    cur = versions[version] or {}
    prev_v = previous_version(packument, version)
    prev = (versions.get(prev_v) or {}) if prev_v else None
    times = packument.get("time") or {}
    name = str(packument.get("name") or cur.get("name") or "")

    raw: dict[str, float | None] = {}
    ev: dict[str, Any] = {"version": version, "previous_version": prev_v}

    hooks = _install_hooks(cur)
    ev["install_hooks"] = hooks
    raw["install_script_present"] = 1.0 if hooks else 0.0
    if prev is None:
        # First release: a brand-new package that already runs code at install
        # time is treated the same as "added".
        raw["install_script_added"] = 1.0 if hooks else 0.0
    else:
        prev_hooks = set(_install_hooks(prev))
        added = [h for h in hooks if h not in prev_hooks]
        changed = [
            h for h in hooks
            if h in prev_hooks and (cur.get("scripts") or {}).get(h) != (prev.get("scripts") or {}).get(h)
        ]
        ev["install_hooks_added"] = added
        ev["install_hooks_changed"] = changed
        raw["install_script_added"] = 1.0 if added else (0.5 if changed else 0.0)

    # Publisher: compare with *all* accounts that published earlier versions.
    publisher = _publisher(cur)
    ev["publisher"] = publisher
    if prev is None or publisher is None:
        raw["new_publisher"] = None
    else:
        order = ordered_versions(packument)
        earlier = order[: order.index(version)]
        seen = {p for p in (_publisher(versions.get(v) or {}) for v in earlier) if p}
        raw["new_publisher"] = None if not seen else (0.0 if publisher in seen else 1.0)

    cur_m, prev_m = _maintainers(cur), _maintainers(prev) if prev is not None else None
    if cur_m is None or prev_m is None:
        raw["maintainer_change"] = None
    else:
        union = cur_m | prev_m
        raw["maintainer_change"] = 1.0 - len(cur_m & prev_m) / len(union)
        ev["maintainers_added"] = sorted(cur_m - prev_m)
        ev["maintainers_removed"] = sorted(prev_m - cur_m)

    t_cur, t_prev = _parse_time(times.get(version)), _parse_time(times.get(prev_v)) if prev_v else None
    ev["published"] = times.get(version)
    if t_cur and t_prev:
        gap = max(0.0, (t_cur - t_prev).total_seconds() / 86400.0)
        raw["dormancy"] = gap
        ev["days_since_previous_release"] = round(gap, 1)
    else:
        raw["dormancy"] = None

    for field, feat in (("unpackedSize", "size_change"), ("fileCount", "file_count_change")):
        a, b = _dist_number(cur, field), _dist_number(prev, field) if prev is not None else None
        if a is None or b is None:
            raw[feat] = None
        else:
            raw[feat] = abs(math.log(a / b))
            ev[f"{field}_ratio"] = round(a / b, 3)

    if prev is None:
        raw["new_dependencies"] = None
    else:
        deps_now = set((cur.get("dependencies") or {}).keys())
        deps_before = set((prev.get("dependencies") or {}).keys())
        added_deps = sorted(deps_now - deps_before)
        raw["new_dependencies"] = float(len(added_deps))
        ev["dependencies_added"] = added_deps

    repo_now = _repository(cur)
    if prev is None:
        raw["repository_changed"] = None
    else:
        repo_before = _repository(prev)
        if repo_before is None and repo_now is None:
            raw["repository_changed"] = None
        else:
            raw["repository_changed"] = 0.0 if repo_now == repo_before else 1.0
        ev["repository"] = repo_now
        ev["previous_repository"] = repo_before

    sv_cur = parse_semver(version)
    sv_prev = parse_semver(prev_v) if prev_v else None
    if sv_cur is None:
        raw["version_jump"] = 1.0
    elif sv_prev is None:
        raw["version_jump"] = None
    else:
        major_gap = sv_cur[0] - sv_prev[0]
        raw["version_jump"] = float(max(0, major_gap - 1)) if major_gap >= 0 else 0.0

    if popular_names:
        target, dist = typosquat_target(name, popular_names)
        raw["typosquat"] = 0.0 if target is None else (1.0 if dist == 1 else 0.6)
        if target:
            ev["typosquat_of"] = target
            ev["edit_distance"] = dist
    else:
        raw["typosquat"] = None

    return {f: raw.get(f) for f in FEATURE_NAMES}, ev


# --------------------------------------------------------------------------- #
# 3-4. Normalization and weighted scoring
# --------------------------------------------------------------------------- #
def normalize_features(raw: dict[str, float | None], caps: dict[str, float]) -> dict[str, float | None]:
    """Clip each raw value into [0, 1].

    Continuous features (dormancy, size changes, dependency counts, version
    jump) are divided by a cap learned from benign training data; dormancy is
    log-scaled first because release gaps are heavy-tailed.
    """
    out: dict[str, float | None] = {}
    for name in FEATURE_NAMES:
        value = raw.get(name)
        if value is None or (isinstance(value, float) and math.isnan(value)):
            out[name] = None
            continue
        if name == "dormancy":
            value = math.log1p(value) / math.log1p(max(caps.get(name, 365.0), 1.0))
        elif name in caps:
            value = value / max(caps[name], 1e-9)
        out[name] = float(min(1.0, max(0.0, value)))
    return out


def weighted_score(normalized: dict[str, float | None], weights: dict[str, float]) -> tuple[float, dict[str, float]]:
    """Return ``(score_0_100, per_feature_contribution)``. Missing -> 0."""
    total = sum(max(0.0, w) for w in weights.values()) or 1.0
    contrib = {
        name: 100.0 * max(0.0, weights.get(name, 0.0)) / total * (normalized.get(name) or 0.0)
        for name in FEATURE_NAMES
    }
    return float(min(100.0, sum(contrib.values()))), contrib


def score_version(packument: dict, version: str, config: dict) -> dict[str, Any]:
    """Pure (offline) scoring of one version - used by both notebook and dashboard."""
    raw, evidence = extract_features(packument, version, config.get("popular_packages"))
    norm = normalize_features(raw, config.get("normalization_caps", {}))
    score, contrib = weighted_score(norm, config.get("weights", {}))
    return {"raw": raw, "normalized": norm, "evidence": evidence, "score": score, "contributions": contrib}


# --------------------------------------------------------------------------- #
# 5. Dashboard entrypoint
# --------------------------------------------------------------------------- #
def _severity(contribution: float, threshold: float) -> str:
    if contribution >= 0.5 * threshold:
        return "high"
    if contribution >= 0.2 * threshold:
        return "medium"
    return "low"


def _evidence_text(name: str, ev: dict[str, Any], raw: float | None) -> str:
    if name in ("install_script_added", "install_script_present"):
        added = ev.get("install_hooks_added") or ev.get("install_hooks") or []
        changed = ev.get("install_hooks_changed") or []
        parts = []
        if added:
            parts.append("hooks added: " + ", ".join(added))
        if changed:
            parts.append("hooks changed: " + ", ".join(changed))
        return "Install-time scripts (" + ("; ".join(parts) or ", ".join(ev.get("install_hooks", []))) + ")."
    if name == "new_publisher":
        return f"Published by '{ev.get('publisher')}', an account with no earlier releases of this package."
    if name == "maintainer_change":
        return (f"Maintainers added: {ev.get('maintainers_added') or []}; "
                f"removed: {ev.get('maintainers_removed') or []}.")
    if name == "dormancy":
        return f"{ev.get('days_since_previous_release')} days since previous release {ev.get('previous_version')}."
    if name == "size_change":
        return f"Unpacked size is {ev.get('unpackedSize_ratio')}x the previous version."
    if name == "file_count_change":
        return f"File count is {ev.get('fileCount_ratio')}x the previous version."
    if name == "new_dependencies":
        return "New dependencies: " + ", ".join(ev.get("dependencies_added") or []) + "."
    if name == "repository_changed":
        return f"Repository changed from {ev.get('previous_repository')!r} to {ev.get('repository')!r}."
    if name == "version_jump":
        return f"Version {ev.get('version')} follows {ev.get('previous_version')}."
    if name == "typosquat":
        return f"Name is {ev.get('edit_distance')} edit(s) from popular package '{ev.get('typosquat_of')}'."
    return f"Raw value {raw}."


def _recommended_actions(level: str, indicator_names: set[str]) -> list[str]:
    actions: list[str] = []
    if level == "high":
        actions.append("Do not install or upgrade to this version until its source has been reviewed.")
    elif level == "elevated":
        actions.append("Hold the upgrade and review the diff against the previous version before installing.")
    else:
        actions.append("No strong anomaly signal; continue normal dependency review.")
    if indicator_names & {"install_script_added", "install_script_present"}:
        actions.append("Inspect the install hooks; consider installing with `npm install --ignore-scripts`.")
    if indicator_names & {"new_publisher", "maintainer_change"}:
        actions.append("Confirm the ownership change with the project's official channels.")
    if "new_dependencies" in indicator_names:
        actions.append("Audit the newly added dependencies (age, maintainers, install scripts).")
    if "typosquat" in indicator_names:
        actions.append("Verify the package name is not a misspelling of the intended package.")
    if indicator_names & {"dormancy", "size_change", "file_count_change", "repository_changed"}:
        actions.append("Compare the published tarball with the tagged source in the repository.")
    if level != "low":
        actions.append("Pin the last known-good version in package-lock.json and monitor endpoint activity (Module 2).")
    return actions


def assess_package(package_name: str, version: str | None, config: dict, *, allow_network: bool = True) -> dict:
    """Assess one npm package version. Signature matches ``docs/module_contracts.md``.

    ``version=None`` assesses the version tagged ``latest`` on the registry.
    Errors are returned as a dict with ``risk_score=None`` and an ``error``
    field instead of being raised, so the dashboard never crashes.
    """
    name = (package_name or "").strip()
    started = time.perf_counter()
    base: dict[str, Any] = {
        "package": name,
        "version": version,
        "risk_score": None,
        "risk_level": None,
        "indicators": [],
        "metadata": {},
        "recommended_actions": [],
        "disclaimer": DISCLAIMER,
    }
    if not _PACKAGE_NAME.fullmatch(name.lower()) or len(name) > 214:
        base["error"] = "Invalid npm package name."
        return base

    try:
        packument, source = fetch_packument(
            name,
            fixture_prefix=config.get("local_fixture_prefix", "ransomchain-test-"),
            allow_network=allow_network,
            timeout=float(config.get("request_timeout_seconds", 15)),
        )
    except MetadataUnavailable as exc:
        base["error"] = str(exc)
        base["recommended_actions"] = ["Verify the package name; unknown packages may be typosquats."]
        return base

    versions = packument.get("versions") or {}
    if not versions:
        base["error"] = "The registry lists no published versions (the package may have been unpublished)."
        return base
    dist_tags = packument.get("dist-tags") or {}
    selected = version or dist_tags.get("latest") or ordered_versions(packument)[-1]
    if selected not in versions:
        base["error"] = f"Version {selected!r} is not published for {name}."
        base["metadata"] = {"available_versions": ordered_versions(packument)[-50:]}
        return base

    result = score_version(packument, selected, config)
    threshold = float(config.get("threshold", 50.0))
    high = float(config.get("high_threshold", max(threshold * 1.5, threshold)))
    score = round(result["score"], 2)
    level = "high" if score >= high else ("elevated" if score >= threshold else "low")

    indicators = []
    for feat in FEATURE_NAMES:
        c = result["contributions"][feat]
        if c <= 0.0:
            continue
        indicators.append({
            "name": feat,
            "severity": _severity(c, threshold),
            "evidence": _evidence_text(feat, result["evidence"], result["raw"][feat]),
            "contribution": round(c, 2),
            "normalized_value": round(result["normalized"][feat] or 0.0, 3),
        })
    indicators.sort(key=lambda item: item["contribution"], reverse=True)

    missing = [f for f in FEATURE_NAMES if result["normalized"][f] is None]
    cur = versions[selected] or {}
    base.update({
        "version": selected,
        "risk_score": score,
        "risk_level": level,
        "threshold": threshold,
        "flagged": score >= threshold,
        "indicators": indicators,
        "metadata": {
            "source": source,
            "simulated": source.startswith("local harmless test fixture"),
            "name": name,
            "selected_version": selected,
            "previous_version": result["evidence"].get("previous_version"),
            "latest_version": dist_tags.get("latest"),
            "published": result["evidence"].get("published"),
            "publisher": result["evidence"].get("publisher"),
            "maintainers": sorted(_maintainers(cur) or []),
            "dependencies": sorted((cur.get("dependencies") or {}).keys()),
            "install_hooks": result["evidence"].get("install_hooks", []),
            "repository": _repository(cur),
            "version_count": len(versions),
            "available_versions": ordered_versions(packument)[-50:],
            "missing_features": missing,
            "feature_coverage": round(1 - len(missing) / len(FEATURE_NAMES), 3),
            "config_version": config.get("config_version"),
            "assessed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "assessment_ms": round((time.perf_counter() - started) * 1000, 1),
        },
        "recommended_actions": _recommended_actions(level, {i["name"] for i in indicators}),
    })
    return base


__all__ = [
    "FEATURE_NAMES",
    "MetadataUnavailable",
    "assess_package",
    "extract_features",
    "fetch_packument",
    "normalize_features",
    "score_version",
    "weighted_score",
]
