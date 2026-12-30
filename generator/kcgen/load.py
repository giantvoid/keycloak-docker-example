"""Load init.yaml and remember source line numbers for error messages."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .errors import ConfigError


def load_init(path: str | Path) -> tuple[Any, dict[str, int], str]:
    file_path = Path(path)
    display = str(file_path)
    if not file_path.is_file():
        raise ConfigError(f"file not found: {file_path}", path=display)

    try:
        text = file_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"cannot read file: {exc}", path=display) from exc

    try:
        root = yaml.compose(text)
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        line = None
        mark = getattr(exc, "problem_mark", None)
        if mark is not None:
            line = mark.line + 1
        problem = getattr(exc, "problem", None) or str(exc)
        raise ConfigError(f"YAML parse error: {problem}", path=display, line=line) from exc

    if data is None:
        raise ConfigError("file is empty", path=display, line=1)
    if not isinstance(data, dict):
        raise ConfigError("root must be a mapping", path=display, line=1)

    lines: dict[str, int] = {}
    if root is not None:
        _index_lines(root, "", lines)
    return data, lines, display


def line_of(lines: dict[str, int], field: str, default: int | None = 1) -> int | None:
    if field in lines:
        return lines[field]
    # Fall back to the nearest parent path, then the file start.
    current = field
    while current:
        if current in lines:
            return lines[current]
        if current.endswith("]"):
            current = current[: current.rfind("[")]
            continue
        if "." in current:
            current = current.rsplit(".", 1)[0]
            continue
        break
    return default


def _index_lines(node: yaml.Node, prefix: str, lines: dict[str, int]) -> None:
    lines[prefix or "$"] = node.start_mark.line + 1
    if isinstance(node, yaml.MappingNode):
        for key_node, value_node in node.value:
            key = str(key_node.value)
            child = f"{prefix}.{key}" if prefix else key
            lines[child] = key_node.start_mark.line + 1
            _index_lines(value_node, child, lines)
    elif isinstance(node, yaml.SequenceNode):
        for index, item in enumerate(node.value):
            child = f"{prefix}[{index}]"
            lines[child] = item.start_mark.line + 1
            _index_lines(item, child, lines)
