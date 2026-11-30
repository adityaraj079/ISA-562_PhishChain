"""Offline data preparation, calibration and evaluation for Module 1.

Used only by ``notebooks/module1.ipynb``; the Streamlit app never imports it.

Data provenance is kept explicit on every observation:

* ``real``      - a version that is (still) published on the public npm
                  registry. Labelled benign (0). Real malicious versions are
                  unpublished by npm, so their manifests no longer exist.
* ``simulated`` - a harmless *metadata-only* version injected into a copy of a
                  real package history, following the trait patterns of
                  documented incidents. Labelled suspicious (1). No code is
                  written, published, installed or executed.

Dependencies: numpy, pandas, scikit-learn, requests (offline only).
"""

from __future__ import annotations

import copy
import json
import math
import random
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd

from modules import supply_chain_detector as det

INCIDENT_TEMPLATES: dict[str, dict[str, Any]] = {
    # Probabilities of each trait, loosely modelled on public incident reports.
    "install_hook_account_takeover": {  # ua-parser-js 0.7.29 (2021), coa/rc (2021)
        "install_hook": 0.95, "new_publisher": 0.3, "new_dependency": 0.15,
        "dormancy_days": (0, 60), "size_factor": (0.9, 1.6), "major_jump": 0.0, "repo_removed": 0.1,
    },
    "maintainer_handover_dependency": {  # event-stream 3.3.6 (2018)
        "install_hook": 0.2, "new_publisher": 0.95, "new_dependency": 0.95,
        "dormancy_days": (90, 900), "size_factor": (0.9, 1.3), "major_jump": 0.0, "repo_removed": 0.2,
    },
    "dormant_package_hijack": {  # coa 2.0.3 / rc 1.2.9 (2021)
        "install_hook": 0.85, "new_publisher": 0.5, "new_dependency": 0.3,
        "dormancy_days": (365, 1500), "size_factor": (0.95, 2.5), "major_jump": 0.0, "repo_removed": 0.2,
    },
    "protestware_sabotage": {  # node-ipc 10.1.1 / colors 1.4.44 (2022)
        "install_hook": 0.15, "new_publisher": 0.05, "new_dependency": 0.5,
        "dormancy_days": (0, 400), "size_factor": (1.8, 12.0), "major_jump": 0.4, "repo_removed": 0.05,
    },
}

KNOWN_INCIDENTS: list[dict[str, str]] = [
    {"package": "event-stream", "version": "3.3.6", "year": "2018", "pattern": "maintainer handover + malicious dependency (flatmap-stream)"},
    {"package": "ua-parser-js", "version": "0.7.29", "year": "2021", "pattern": "account takeover + preinstall miner/stealer"},
    {"package": "ua-parser-js", "version": "0.8.0", "year": "2021", "pattern": "account takeover + preinstall miner/stealer"},
    {"package": "ua-parser-js", "version": "1.0.0", "year": "2021", "pattern": "account takeover + preinstall miner/stealer"},
    {"package": "coa", "version": "2.0.3", "year": "2021", "pattern": "dormant package hijack + preinstall"},
    {"package": "rc", "version": "1.2.9", "year": "2021", "pattern": "dormant package hijack + preinstall"},
    {"package": "node-ipc", "version": "10.1.1", "year": "2022", "pattern": "protestware (destructive payload by maintainer)"},
    {"package": "node-ipc", "version": "10.1.2", "year": "2022", "pattern": "protestware (destructive payload by maintainer)"},
    {"package": "colors", "version": "1.4.44-liberty-2", "year": "2022", "pattern": "protestware (infinite loop by maintainer)"},
]


# --------------------------------------------------------------------------- #
# Collection of real public metadata
# --------------------------------------------------------------------------- #
def trim_packument(packument: dict, keep_last: int = 40) -> dict:
    """Keep only the fields the detector uses, for the last ``keep_last`` versions."""
    order = det.ordered_versions(packument)[-keep_last:]
    versions = {}
    for v in order:
        m = packument["versions"][v] or {}
        scripts = {k: m["scripts"][k] for k in det.INSTALL_HOOKS if isinstance(m.get("scripts"), dict) and k in m["scripts"]}
        dist = m.get("dist") if isinstance(m.get("dist"), dict) else {}
        versions[v] = {
            "name": m.get("name"),
            "version": v,
            "scripts": scripts,
            "dependencies": m.get("dependencies") if isinstance(m.get("dependencies"), dict) else {},
            # names only - e-mail addresses are dropped for privacy
            "maintainers": [{"name": n} for n in sorted(det._maintainers(m) or [])] or None,
            "_npmUser": {"name": det._publisher(m)} if det._publisher(m) else None,
            "repository": m.get("repository"),
            "dist": {k: dist[k] for k in ("unpackedSize", "fileCount") if k in dist},
        }
    times = packument.get("time") or {}
    published = set(packument.get("versions") or {})
    kept_times = {v: times[v] for v in order if v in times}
    # Keep timestamps of unpublished versions (used for the incident case study).
    kept_times.update({v: t for v, t in times.items() if v not in published and v not in ("created", "modified")})
    for k in ("created", "modified"):
        if k in times:
            kept_times[k] = times[k]
    return {
        "name": packument.get("name"),
        "dist-tags": packument.get("dist-tags", {}),
        "time": kept_times,
        "versions": versions,
        "_provenance": "real public npm registry metadata (trimmed)",
        "_total_versions": len(packument.get("versions") or {}),
    }


def collect_snapshot(names: Iterable[str], out_dir: Path, keep_last: int = 40, workers: int = 8) -> pd.DataFrame:
    """Download and trim registry metadata. Returns a per-package status table."""
    out_dir.mkdir(parents=True, exist_ok=True)

    def one(name: str) -> dict:
        try:
            pk, src = det.fetch_packument(name, fixture_prefix="", allow_network=True, timeout=60)
            trimmed = trim_packument(pk, keep_last)
            trimmed["_retrieved_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            path = out_dir / f"{det._safe_filename(name)}.json"
            path.write_text(json.dumps(trimmed, indent=1, sort_keys=True), encoding="utf-8")
            return {"package": name, "ok": True, "versions_kept": len(trimmed["versions"]), "source": src}
        except Exception as exc:  # noqa: BLE001
            return {"package": name, "ok": False, "versions_kept": 0, "source": type(exc).__name__}

    with ThreadPoolExecutor(workers) as pool:
        return pd.DataFrame(list(pool.map(one, names)))


def load_snapshot(snapshot_dir: Path) -> dict[str, dict]:
    out = {}
    for path in sorted(snapshot_dir.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        out[data["name"]] = data
    return out


# --------------------------------------------------------------------------- #
# Simulation of harmless suspicious versions (metadata only)
# --------------------------------------------------------------------------- #
def _bump(version: str, major: bool) -> str:
    sv = det.parse_semver(version) or (0, 0, 0, "")
    if major:
        return f"{sv[0] + 2}.0.0"
    return f"{sv[0]}.{sv[1]}.{sv[2] + 1}"


def simulate_compromise(packument: dict, template_name: str, rng: random.Random, sim_id: int) -> tuple[dict, str]:
    """Return ``(packument_copy, injected_version)`` with one simulated suspicious release."""
    t = INCIDENT_TEMPLATES[template_name]
    pk = copy.deepcopy(packument)
    order = det.ordered_versions(pk)
    # Attack a random point in history (not always the newest release).
    base_v = order[rng.randrange(max(1, len(order) // 2), len(order))]
    base = pk["versions"][base_v]
    new_v = _bump(base_v, major=rng.random() < t["major_jump"])
    while new_v in pk["versions"]:
        new_v = new_v + "-sim"
    m = copy.deepcopy(base)
    m["version"] = new_v
    m["_simulated"] = template_name
    if rng.random() < t["install_hook"] and not m.get("scripts"):
        m["scripts"] = {rng.choice(["preinstall", "postinstall", "install"]): "node setup.js"}
    if rng.random() < t["new_publisher"]:
        newcomer = f"sim-user-{sim_id}"
        m["_npmUser"] = {"name": newcomer}
        maint = list(m.get("maintainers") or [])
        if rng.random() < 0.7:
            maint = maint + [{"name": newcomer}]
        m["maintainers"] = maint or [{"name": newcomer}]
    if rng.random() < t["new_dependency"]:
        deps = dict(m.get("dependencies") or {})
        for i in range(rng.choice([1, 1, 1, 2])):
            deps[f"sim-dep-{sim_id}-{i}"] = "^1.0.0"
        m["dependencies"] = deps
    lo, hi = t["size_factor"]
    factor = math.exp(rng.uniform(math.log(lo), math.log(hi)))
    dist = dict(m.get("dist") or {})
    if "unpackedSize" in dist:
        dist["unpackedSize"] = max(1, int(dist["unpackedSize"] * factor))
    if "fileCount" in dist:
        dist["fileCount"] = max(1, int(round(dist["fileCount"] * (1 + (factor - 1) * rng.uniform(0, 0.6)))))
    m["dist"] = dist
    if rng.random() < t["repo_removed"]:
        m["repository"] = None

    times = pk["time"]
    last_t = max(det._parse_time(times[v]) for v in order if det._parse_time(times.get(v)))
    gap = rng.uniform(*t["dormancy_days"])
    times[new_v] = (last_t + timedelta(days=gap, hours=rng.uniform(1, 23))).isoformat().replace("+00:00", "Z")
    # The injected release becomes the newest one; remove releases after base so
    # "previous version" is the attacked base (mirrors a hijack at that point).
    for v in order[order.index(base_v) + 1:]:
        pk["versions"].pop(v, None)
        times.pop(v, None)
    pk["versions"][new_v] = m
    return pk, new_v


def _typo(name: str, rng: random.Random) -> str:
    ops = ["swap", "drop", "double", "replace"]
    s = list(name)
    if len(s) < 4:
        return name + rng.choice("sxz")
    for _ in range(10):
        op, i = rng.choice(ops), rng.randrange(1, len(s) - 1)
        cand = s.copy()
        if op == "swap" and i < len(cand) - 1:
            cand[i], cand[i + 1] = cand[i + 1], cand[i]
        elif op == "drop":
            del cand[i]
        elif op == "double":
            cand.insert(i, cand[i])
        else:
            cand[i] = rng.choice("abcdefghijklmnopqrstuvwxyz")
        out = "".join(cand)
        if out != name:
            return out
    return name + "s"


def simulate_typosquat(target: str, rng: random.Random, sim_id: int, now: datetime) -> tuple[dict, str]:
    """A brand-new, metadata-only package whose name imitates ``target``."""
    name = _typo(target, rng)
    v = "1.0.0"
    created = now - timedelta(days=rng.uniform(1, 30))
    manifest = {
        "name": name, "version": v,
        "scripts": {"postinstall": "node index.js"} if rng.random() < 0.8 else {},
        "dependencies": {}, "maintainers": [{"name": f"sim-typo-{sim_id}"}],
        "_npmUser": {"name": f"sim-typo-{sim_id}"},
        "repository": None if rng.random() < 0.7 else {"url": f"git+https://github.com/sim-typo-{sim_id}/{name}.git"},
        "dist": {"unpackedSize": rng.randint(800, 9000), "fileCount": rng.randint(2, 6)},
        "_simulated": "typosquat_new_package",
    }
    pk = {"name": name, "dist-tags": {"latest": v}, "time": {v: created.isoformat().replace("+00:00", "Z")},
          "versions": {v: manifest}, "_provenance": "simulated"}
    return pk, v


# --------------------------------------------------------------------------- #
# Dataset construction
# --------------------------------------------------------------------------- #
def observations_for(pk: dict, versions: Iterable[str], popular: list[str], label: int,
                     provenance: str, group: str, scenario: str) -> list[dict]:
    rows = []
    for v in versions:
        raw, _ = det.extract_features(pk, v, popular)
        rows.append({"package": pk["name"], "version": v, "group": group, "label": label,
                     "provenance": provenance, "scenario": scenario, **{f"raw_{k}": raw[k] for k in det.FEATURE_NAMES}})
    return rows


def build_dataset(real: dict[str, dict], popular: list[str], seed: int = 562,
                  sims_per_package: int = 3, typosquats: int = 60) -> pd.DataFrame:
    rng = random.Random(seed)
    rows: list[dict] = []
    for name, pk in real.items():
        order = det.ordered_versions(pk)
        if pk.get("_total_versions", len(order)) > len(order):
            order = order[1:]  # oldest kept version has an unknown predecessor (trimmed)
        rows += observations_for(pk, order, popular, 0, "real", name, "benign_release")
    sim_id = 0
    names = sorted(real)
    templates = sorted(INCIDENT_TEMPLATES)
    for name in names:
        if len(real[name]["versions"]) < 3:
            continue
        for _ in range(sims_per_package):
            sim_id += 1
            tpl = rng.choice(templates)
            pk, v = simulate_compromise(real[name], tpl, rng, sim_id)
            rows += observations_for(pk, [v], popular, 1, "simulated", name, tpl)
    now = datetime(2026, 11, 1, tzinfo=timezone.utc)
    for _ in range(typosquats):
        sim_id += 1
        target = rng.choice([p for p in popular if len(p) >= 4])
        pk, v = simulate_typosquat(target, rng, sim_id, now)
        group = target if target in real else f"typo:{target}"
        rows += observations_for(pk, [v], popular, 1, "simulated", group, "typosquat_new_package")
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Calibration (training data only)
# --------------------------------------------------------------------------- #
CONTINUOUS = ("dormancy", "size_change", "file_count_change", "new_dependencies", "version_jump")


def learn_caps(train: pd.DataFrame, quantile: float = 0.95) -> dict[str, float]:
    """Normalization caps = high quantile of *benign training* values."""
    benign = train[train.label == 0]
    caps = {}
    for f in CONTINUOUS:
        col = benign[f"raw_{f}"].dropna()
        q = float(col.quantile(quantile)) if len(col) else 1.0
        caps[f] = max(q, {"dormancy": 30.0, "new_dependencies": 1.0, "version_jump": 1.0}.get(f, 0.25))
    return caps


def normalized_matrix(df: pd.DataFrame, caps: dict[str, float], drop_mask: np.ndarray | None = None) -> np.ndarray:
    X = np.zeros((len(df), len(det.FEATURE_NAMES)))
    raws = df[[f"raw_{f}" for f in det.FEATURE_NAMES]].to_numpy(dtype=object)
    for i, row in enumerate(raws):
        raw = {f: (None if (v is None or (isinstance(v, float) and math.isnan(v))) else float(v))
               for f, v in zip(det.FEATURE_NAMES, row)}
        norm = det.normalize_features(raw, caps)
        X[i] = [norm[f] or 0.0 for f in det.FEATURE_NAMES]
    if drop_mask is not None:
        X = np.where(drop_mask, 0.0, X)
    return X


def fit_weights(X: np.ndarray, y: np.ndarray, C: float = 1.0) -> np.ndarray:
    """Non-negative, sum-to-one weights from a class-balanced logistic regression."""
    from sklearn.linear_model import LogisticRegression

    lr = LogisticRegression(C=C, class_weight="balanced", max_iter=2000)
    lr.fit(X, y)
    w = np.clip(lr.coef_[0], 0, None)
    return w / w.sum() if w.sum() > 0 else np.full(X.shape[1], 1 / X.shape[1])


def scores_from(X: np.ndarray, w: np.ndarray) -> np.ndarray:
    return 100.0 * X @ (w / w.sum())


def best_f1_threshold(scores: np.ndarray, y: np.ndarray) -> float:
    cands = np.unique(np.round(scores, 3))
    best_t, best_f = 50.0, -1.0
    for t in cands:
        pred = scores >= t
        tp = np.sum(pred & (y == 1)); fp = np.sum(pred & (y == 0)); fn = np.sum(~pred & (y == 1))
        f1 = 2 * tp / (2 * tp + fp + fn) if tp else 0.0
        if f1 > best_f:
            best_f, best_t = f1, float(t)
    return best_t


def precision_threshold(scores: np.ndarray, y: np.ndarray, target: float = 0.95) -> float:
    for t in np.unique(np.round(scores, 3)):
        pred = scores >= t
        if pred.sum() and np.mean(y[pred] == 1) >= target and np.sum(pred & (y == 1)) >= 3:
            return float(t)
    return float(np.max(scores))


def calibrate(train: pd.DataFrame, n_folds: int = 5, seed: int = 0, C: float = 1.0) -> dict[str, Any]:
    """Caps, weights and thresholds learned from ``train`` only.

    Thresholds use out-of-fold scores from GroupKFold over package groups, so
    the threshold is never tuned on scores the weights were fitted on.
    """
    from sklearn.model_selection import GroupKFold

    caps = learn_caps(train)
    X = normalized_matrix(train, caps)
    y = train.label.to_numpy()
    groups = train.group.to_numpy()
    oof = np.zeros(len(train))
    gkf = GroupKFold(n_splits=n_folds)
    for tr, va in gkf.split(X, y, groups):
        w_fold = fit_weights(X[tr], y[tr], C)
        oof[va] = scores_from(X[va], w_fold)
    w = fit_weights(X, y, C)
    thr = best_f1_threshold(oof, y)
    high = max(thr, precision_threshold(oof, y, 0.95))
    return {"caps": caps, "weights": w, "threshold": thr, "high_threshold": high, "oof_scores": oof}


def metrics(y: np.ndarray, pred: np.ndarray, scores: np.ndarray | None = None) -> dict[str, float]:
    from sklearn.metrics import average_precision_score, roc_auc_score

    tp = int(np.sum(pred & (y == 1))); fp = int(np.sum(pred & (y == 0)))
    fn = int(np.sum(~pred & (y == 1))); tn = int(np.sum(~pred & (y == 0)))
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    out = {"precision": prec, "recall": rec, "f1": 2 * prec * rec / (prec + rec) if prec + rec else 0.0,
           "false_positive_rate": fp / (fp + tn) if fp + tn else 0.0,
           "accuracy": (tp + tn) / len(y), "tp": tp, "fp": fp, "fn": fn, "tn": tn}
    if scores is not None and len(np.unique(y)) == 2:
        out["roc_auc"] = float(roc_auc_score(y, scores))
        out["pr_auc"] = float(average_precision_score(y, scores))
    return out


def grouped_split(df: pd.DataFrame, test_size: float, seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    from sklearn.model_selection import GroupShuffleSplit

    gss = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
    tr, te = next(gss.split(df, df.label, df.group))
    return df.iloc[tr].reset_index(drop=True), df.iloc[te].reset_index(drop=True)


def to_config(cal: dict[str, Any], popular: list[str], extra: dict[str, Any]) -> dict[str, Any]:
    return {
        "config_version": "module1-v1",
        "module": "npm Supply-Chain Detector",
        "owner": "Sampreeth",
        "feature_names": list(det.FEATURE_NAMES),
        "feature_descriptions": det.FEATURE_DESCRIPTIONS,
        "weights": {f: round(float(w), 6) for f, w in zip(det.FEATURE_NAMES, cal["weights"])},
        "normalization_caps": {k: round(float(v), 6) for k, v in cal["caps"].items()},
        "threshold": round(float(cal["threshold"]), 3),
        "high_threshold": round(float(cal["high_threshold"]), 3),
        "score_range": [0, 100],
        "popular_packages": popular,
        "local_fixture_prefix": "ransomchain-test-",
        "request_timeout_seconds": 15,
        "missing_feature_policy": "missing metadata contributes 0 and is listed in metadata.missing_features",
        "disclaimer": det.DISCLAIMER,
        **extra,
    }


# --------------------------------------------------------------------------- #
# Harmless test npm package versions (never published, never installed)
# --------------------------------------------------------------------------- #
_HARMLESS_HOOK = "node -e \"console.log('RansomChain harmless test hook - no action taken')\""

TEST_PACKAGES: dict[str, list[dict[str, Any]]] = {
    # Ordinary release history - expected low risk.
    "ransomchain-test-benign-utils": [
        {"version": "1.0.0", "date": "2024-01-10", "publisher": "rc-test-maintainer", "size": 4200, "files": 4, "deps": {}},
        {"version": "1.0.1", "date": "2024-02-02", "publisher": "rc-test-maintainer", "size": 4310, "files": 4, "deps": {}},
        {"version": "1.1.0", "date": "2024-04-15", "publisher": "rc-test-maintainer", "size": 4900, "files": 5, "deps": {"ms": "^2.1.3"}},
        {"version": "1.2.0", "date": "2024-07-01", "publisher": "rc-test-maintainer", "size": 5100, "files": 5, "deps": {"ms": "^2.1.3"}},
    ],
    # Legitimate package that has always had an install step - hard negative.
    "ransomchain-test-buildtool": [
        {"version": "2.0.0", "date": "2023-05-01", "publisher": "rc-test-builder", "size": 20500, "files": 9, "deps": {}, "hook": "install"},
        {"version": "2.0.1", "date": "2023-06-11", "publisher": "rc-test-builder", "size": 20900, "files": 9, "deps": {}, "hook": "install"},
        {"version": "2.1.0", "date": "2023-09-20", "publisher": "rc-test-builder", "size": 22100, "files": 10, "deps": {}, "hook": "install"},
    ],
    # Simulated hijack: dormant, new publisher, new install hook, new dep, repo removed.
    "ransomchain-test-hijacked-utils": [
        {"version": "1.0.0", "date": "2022-03-01", "publisher": "rc-test-original", "size": 3000, "files": 3, "deps": {}},
        {"version": "1.0.1", "date": "2022-03-20", "publisher": "rc-test-original", "size": 3050, "files": 3, "deps": {}},
        {"version": "1.0.2", "date": "2022-05-04", "publisher": "rc-test-original", "size": 3100, "files": 3, "deps": {}},
        {"version": "1.0.3", "date": "2024-01-15", "publisher": "rc-test-newcomer", "size": 9800, "files": 5,
         "deps": {"ransomchain-test-helper": "^1.0.0"}, "hook": "postinstall", "repo_removed": True},
    ],
}


def build_test_fixtures(out_dir: Path) -> list[Path]:
    """Write harmless package directories and matching packument fixtures."""
    written = []
    for name, releases in TEST_PACKAGES.items():
        repo = {"type": "git", "url": f"git+https://github.com/example/{name}.git"}
        versions, times, publishers = {}, {}, []
        for r in releases:
            pub = r["publisher"]
            if pub not in publishers:
                publishers.append(pub)
            scripts = {"test": "node index.js"}
            if r.get("hook"):
                scripts[r["hook"]] = _HARMLESS_HOOK
            manifest = {
                "name": name, "version": r["version"],
                "description": "Harmless RansomChain test fixture. Not published to npm.",
                "main": "index.js", "license": "MIT", "scripts": scripts, "dependencies": r["deps"],
            }
            if not r.get("repo_removed"):
                manifest["repository"] = repo
            pkg_dir = out_dir / name / r["version"]
            pkg_dir.mkdir(parents=True, exist_ok=True)
            (pkg_dir / "package.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            (pkg_dir / "index.js").write_text(
                "// Harmless RansomChain fixture: prints a message and does nothing else.\n"
                f"console.log('{name}@{r['version']} harmless test fixture');\n", encoding="utf-8")
            written.append(pkg_dir / "package.json")
            versions[r["version"]] = {
                **manifest,
                "maintainers": [{"name": p} for p in ([pub] if r.get("hook") == "postinstall" else publishers[:1])],
                "_npmUser": {"name": pub},
                "dist": {"unpackedSize": r["size"], "fileCount": r["files"]},
            }
            times[r["version"]] = f"{r['date']}T12:00:00.000Z"
        packument = {"name": name, "dist-tags": {"latest": releases[-1]["version"]}, "time": times,
                     "versions": versions, "_provenance": "simulated harmless test fixture"}
        path = out_dir / f"{det._safe_filename(name)}.packument.json"
        path.write_text(json.dumps(packument, indent=1) + "\n", encoding="utf-8")
        written.append(path)
    return written
