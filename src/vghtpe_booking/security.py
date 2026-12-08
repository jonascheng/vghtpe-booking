"""Sensitive data protection, memory wiping, and log redaction utilities."""

from __future__ import annotations

import logging
import re
import traceback
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from types import TracebackType

REDACTED_TOKEN = "[REDACTED]"
_TAIWAN_ID_PATTERN = re.compile(r"(?<![A-Za-z0-9])[A-Za-z][1289]\d{8}(?![A-Za-z0-9])")


class ClearedSecretError(RuntimeError):
    """Raised when attempting to read a secret after it has been cleared."""


class SecretValue:
    """In-memory wrapper for sensitive strings with masking and explicit zeroing."""

    def __init__(self, value: str) -> None:
        self._buffer: bytearray | None = bytearray(value.encode("utf-8"))
        self._cleared = False

    @property
    def is_cleared(self) -> bool:
        return self._cleared

    def reveal(self) -> str:
        if self._cleared or self._buffer is None:
            raise ClearedSecretError("Secret value has already been cleared.")
        return bytes(self._buffer).decode("utf-8")

    def clear(self) -> None:
        if self._buffer is not None:
            for i in range(len(self._buffer)):
                self._buffer[i] = 0
            self._buffer = None
        self._cleared = True

    def __repr__(self) -> str:
        return "SecretValue('***')"

    def __str__(self) -> str:
        return "***"

    def __enter__(self) -> SecretValue:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.clear()


class SecretRegistry:
    """Registry of active sensitive strings to redact from logs."""

    def __init__(self) -> None:
        self._items: list[SecretValue] = []

    def register(self, value: str) -> None:
        if not value:
            return
        self._items.append(SecretValue(value))

    def secrets(self) -> list[str]:
        return [item.reveal() for item in self._items if not item.is_cleared]

    def clear(self) -> None:
        for item in self._items:
            item.clear()
        self._items.clear()


def mask_sensitive_text(text: str, secrets: Iterable[str] = ()) -> str:
    """Redact registered secret strings and Taiwan National ID / ARC patterns."""
    masked = _TAIWAN_ID_PATTERN.sub(REDACTED_TOKEN, text)
    # Sort longest-first so shorter substrings do not partially break longer secrets.
    ordered = sorted((s for s in secrets if s), key=len, reverse=True)
    for secret in ordered:
        if secret in masked:
            masked = masked.replace(secret, REDACTED_TOKEN)
    return masked


class SensitiveDataFilter(logging.Filter):
    """Logging filter that strips sensitive values from messages, tracebacks, and stacks."""

    def __init__(self, registry: SecretRegistry | None = None, name: str = "") -> None:
        super().__init__(name=name)
        self._registry = registry

    def filter(self, record: logging.LogRecord) -> bool:
        secrets = self._registry.secrets() if self._registry is not None else []
        try:
            rendered = record.getMessage()
        except Exception:
            rendered = str(record.msg)
        record.msg = mask_sensitive_text(rendered, secrets)
        record.args = None

        if record.exc_text:
            record.exc_text = mask_sensitive_text(record.exc_text, secrets)
        if record.exc_info is not None:
            exc_type, exc_val, exc_tb = record.exc_info
            formatted_exc = "".join(traceback.format_exception(exc_type, exc_val, exc_tb)).rstrip()
            record.exc_text = mask_sensitive_text(formatted_exc, secrets)
            record.exc_info = None
        if record.stack_info:
            record.stack_info = mask_sensitive_text(record.stack_info, secrets)

        return True


@contextmanager
def safe_logging_scope(
    registry: SecretRegistry,
    handler: logging.Handler | None = None,
    logger_name: str = "vghtpe_booking",
) -> Iterator[logging.Logger]:
    """Attach handler-level redaction so package and child loggers never emit raw secrets."""
    logger = logging.getLogger(logger_name)
    redaction_filter = SensitiveDataFilter(registry)
    managed_handler = handler if handler is not None else logging.StreamHandler()

    # Attach to the handler (not only logger) so propagated child records are also filtered.
    target_handlers = [managed_handler, *logger.handlers, *logging.getLogger().handlers]
    filtered_handlers: list[logging.Handler] = []
    for h in target_handlers:
        if redaction_filter not in h.filters:
            h.addFilter(redaction_filter)
            filtered_handlers.append(h)

    prev_propagate = logger.propagate
    added_handler = False
    if managed_handler not in logger.handlers:
        logger.addHandler(managed_handler)
        added_handler = True
    logger.propagate = False

    try:
        yield logger
    finally:
        logger.propagate = prev_propagate
        if added_handler:
            logger.removeHandler(managed_handler)
        for h in filtered_handlers:
            h.removeFilter(redaction_filter)
