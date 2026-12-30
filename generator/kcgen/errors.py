"""Validation errors with file, line, and field context."""

from __future__ import annotations


class ConfigError(Exception):
    """Raised when init.yaml is missing, unreadable, or invalid."""

    def __init__(self, message: str, *, path: str = "init.yaml", line: int | None = None, field: str | None = None):
        self.path = path
        self.line = line
        self.field = field
        self.message = message
        super().__init__(self.format())

    def format(self) -> str:
        location = self.path
        if self.line is not None:
            location = f"{location}:{self.line}"
        if self.field:
            return f"{location}: {self.field}: {self.message}"
        return f"{location}: {self.message}"
