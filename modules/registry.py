"""Runtime discovery for future detection modules and their config artifacts.

This module does not implement detection. It only reports whether a teammate's
module can be imported and whether its calibrated JSON config is present.
"""

from __future__ import annotations

import importlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"

NOT_INTEGRATED = "Module not integrated"


@dataclass(frozen=True)
class ModuleSpec:
    key: str
    title: str
    owner: str
    import_name: str
    entrypoint: str
    config_filename: str
    responsibility: str


@dataclass(frozen=True)
class ModuleStatus:
    spec: ModuleSpec
    state: str
    user_message: str
    config_present: bool
    config_readable: bool

    @property
    def ready(self) -> bool:
        return self.state == "ready"


@dataclass(frozen=True)
class ModuleResult:
    ok: bool
    message: str
    payload: dict[str, Any] | None = None


# Paths and owners follow prompts/. Entrypoints are provisional dashboard
# assumptions: reconcile here during manual PR review (docs/integration_review.md).
MODULE_SPECS: tuple[ModuleSpec, ...] = (
    ModuleSpec(
        key="module1",
        title="npm Supply-Chain Detector",
        owner="Sampreeth",
        import_name="modules.supply_chain_detector",
        entrypoint="assess_package",
        config_filename="module1_config.json",
        responsibility="Score an npm package name and version.",
    ),
    ModuleSpec(
        key="module2",
        title="Ransomware Behavior Detector",
        owner="Archana",
        import_name="modules.behavior_detector",
        entrypoint="assess_endpoint",
        config_filename="module2_config.json",
        responsibility="Score endpoint behavior from harmless synthetic telemetry.",
    ),
    ModuleSpec(
        key="module3",
        title="Risk Correlation Engine",
        owner="Chaitra",
        import_name="modules.correlation_engine",
        entrypoint="correlate",
        config_filename="module3_config.json",
        responsibility="Relate package risk, endpoint risk, and installation context.",
    ),
)


def inspect_module(spec: ModuleSpec) -> ModuleStatus:
    """Return a non-raising status. Missing files stay in the not-integrated state."""
    config_path = ARTIFACTS_DIR / spec.config_filename
    config_present = config_path.is_file()
    config_readable = False
    if config_present:
        config_readable = _config_is_object(config_path)

    module, load_error = _import_module(spec.import_name)
    if module is None:
        detail = NOT_INTEGRATED
        if load_error:
            detail = f"{NOT_INTEGRATED}. The module could not be loaded ({load_error})."
        return ModuleStatus(
            spec=spec,
            state="not_integrated",
            user_message=detail,
            config_present=config_present,
            config_readable=config_readable,
        )

    entrypoint = getattr(module, spec.entrypoint, None)
    if not callable(entrypoint):
        return ModuleStatus(
            spec=spec,
            state="not_integrated",
            user_message=(
                f"{NOT_INTEGRATED}. `{spec.import_name}` is missing a callable "
                f"`{spec.entrypoint}`."
            ),
            config_present=config_present,
            config_readable=config_readable,
        )

    if not config_present:
        return ModuleStatus(
            spec=spec,
            state="not_integrated",
            user_message=(
                f"{NOT_INTEGRATED}. Add the calibrated artifact "
                f"`artifacts/{spec.config_filename}` before runtime detection."
            ),
            config_present=False,
            config_readable=False,
        )

    if not config_readable:
        return ModuleStatus(
            spec=spec,
            state="not_integrated",
            user_message=(
                f"{NOT_INTEGRATED}. `artifacts/{spec.config_filename}` "
                "must be a JSON object."
            ),
            config_present=True,
            config_readable=False,
        )

    return ModuleStatus(
        spec=spec,
        state="ready",
        user_message=f"{spec.title} is available for an on-demand call.",
        config_present=True,
        config_readable=True,
    )


def integration_snapshot() -> list[ModuleStatus]:
    return [inspect_module(spec) for spec in MODULE_SPECS]


def call_module(spec: ModuleSpec, **kwargs: Any) -> ModuleResult:
    """Call a ready module. Missing or invalid integration never raises."""
    status = inspect_module(spec)
    if not status.ready:
        return ModuleResult(ok=False, message=status.user_message, payload=None)

    try:
        module = importlib.import_module(spec.import_name)
        config = json.loads((ARTIFACTS_DIR / spec.config_filename).read_text(encoding="utf-8"))
        payload = getattr(module, spec.entrypoint)(config=config, **kwargs)
    except Exception as exc:  # noqa: BLE001 — integration boundary must not crash the UI
        return ModuleResult(
            ok=False,
            message=f"{NOT_INTEGRATED}. The call failed ({type(exc).__name__}).",
            payload=None,
        )

    if not isinstance(payload, dict):
        return ModuleResult(
            ok=False,
            message=f"{NOT_INTEGRATED}. `{spec.entrypoint}` did not return an object.",
            payload=None,
        )
    return ModuleResult(ok=True, message=status.user_message, payload=payload)


def _import_module(import_name: str) -> tuple[Any | None, str | None]:
    try:
        return importlib.import_module(import_name), None
    except ModuleNotFoundError:
        return None, None
    except Exception as exc:  # noqa: BLE001 — report the failure instead of crashing
        return None, type(exc).__name__


def _config_is_object(path: Path) -> bool:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return False
    return isinstance(data, dict)
