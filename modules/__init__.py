"""Integration points for the independently developed detection modules.

The detector implementations are intentionally absent. Importing this package
must succeed before those modules exist.
"""

from modules.registry import MODULE_SPECS, call_module, inspect_module, integration_snapshot

__all__ = [
    "MODULE_SPECS",
    "call_module",
    "inspect_module",
    "integration_snapshot",
]
