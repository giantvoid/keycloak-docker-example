"""Deep-merge helpers for the optional raw Keycloak escape hatch."""

from __future__ import annotations

from typing import Any


def deep_merge(base: Any, overlay: Any) -> Any:
    """Merge overlay into base.

    Dictionaries are merged recursively. Lists and scalars from the overlay
    replace the corresponding value in base.
    """
    if isinstance(base, dict) and isinstance(overlay, dict):
        merged = dict(base)
        for key, value in overlay.items():
            if key in merged:
                merged[key] = deep_merge(merged[key], value)
            else:
                merged[key] = value
        return merged
    return overlay
