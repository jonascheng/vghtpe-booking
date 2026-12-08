import io
import logging

import pytest

from vghtpe_booking.security import (
    ClearedSecretError,
    SecretRegistry,
    SecretValue,
    SensitiveDataFilter,
    mask_sensitive_text,
)


def test_secret_value_masks_repr_and_str_and_clears_memory() -> None:
    raw = "A123456789"
    secret = SecretValue(raw)

    assert repr(secret) == "SecretValue('***')"
    assert str(secret) == "***"
    assert raw not in repr(secret)
    assert raw not in str(secret)
    assert secret.reveal() == raw
    assert not secret.is_cleared

    secret.clear()

    assert secret.is_cleared
    with pytest.raises(ClearedSecretError):
        secret.reveal()


def test_secret_value_context_manager_clears_on_exception() -> None:
    secret = SecretValue("myPass99")
    with pytest.raises(KeyboardInterrupt), secret:
        assert secret.reveal() == "myPass99"
        raise KeyboardInterrupt()

    assert secret.is_cleared


def test_mask_sensitive_text_redacts_registered_secrets_and_taiwan_ids() -> None:
    text = "Patient A123456789 born 1990-05-20 pwd=secret99 other=B234567890"
    masked = mask_sensitive_text(text, secrets=["1990-05-20", "secret99"])

    assert "A123456789" not in masked
    assert "B234567890" not in masked
    assert "1990-05-20" not in masked
    assert "secret99" not in masked
    assert "[REDACTED]" in masked


def test_sensitive_data_filter_redacts_log_messages_args_and_exceptions() -> None:
    registry = SecretRegistry()
    registry.register("1985-11-03")
    registry.register("pass1234")

    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    handler.addFilter(SensitiveDataFilter(registry))

    logger = logging.getLogger("test.vghtpe.redaction")
    logger.handlers.clear()
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    logger.info("Booking for id=%s birth=%s pwd=%s", "A123456789", "1985-11-03", "pass1234")
    try:
        raise ValueError("Failed with A123456789 and pass1234")
    except ValueError:
        logger.exception("Crash during request")

    output = stream.getvalue()
    assert "A123456789" not in output
    assert "1985-11-03" not in output
    assert "pass1234" not in output
    assert "[REDACTED]" in output

    registry.clear()
    assert list(registry.secrets()) == []


def test_child_logger_redacted_when_safe_logging_configured() -> None:
    from vghtpe_booking.security import safe_logging_scope

    registry = SecretRegistry()
    registry.register("pass9999")
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(name)s %(levelname)s %(message)s"))

    with safe_logging_scope(registry, handler=handler):
        child_logger = logging.getLogger("vghtpe_booking.browser")
        child_logger.setLevel(logging.DEBUG)
        child_logger.info("Child log id=%s pwd=%s", "A123456789", "pass9999", stack_info=True)

    output = stream.getvalue()
    assert "A123456789" not in output
    assert "pass9999" not in output
    assert "[REDACTED]" in output


def test_mask_sensitive_text_does_not_truncate_longer_alphanumeric_tokens() -> None:
    text = "token=A123456789XYZ id=A123456789"
    masked = mask_sensitive_text(text)
    assert "A123456789XYZ" in masked
    assert masked.endswith("id=[REDACTED]")


def test_sensitive_data_filter_redacts_stack_info() -> None:
    registry = SecretRegistry()
    registry.register("secret_in_stack")
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.addFilter(SensitiveDataFilter(registry))

    record = logging.LogRecord(
        name="vghtpe_booking.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="ok",
        args=(),
        exc_info=None,
        sinfo="Stack frame with secret_in_stack and A123456789",
    )
    handler.handle(record)

    output = stream.getvalue()
    assert "secret_in_stack" not in output
    assert "A123456789" not in output
    assert "[REDACTED]" in output


