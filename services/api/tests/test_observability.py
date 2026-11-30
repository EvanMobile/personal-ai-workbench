"""Unit tests for the fail-open Langfuse observability boundary."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

import app.core.observability as observability_module
from app.core.observability import (
    Observability,
    ObservabilityConfig,
    workbench_metadata,
)


@pytest.fixture
def configured(monkeypatch):
    attr_cm = MagicMock(name="propagate_attributes")
    span_cm = MagicMock(name="span_context")
    span = MagicMock(name="span")
    client = MagicMock(name="langfuse_client")

    span_cm.__enter__.return_value = span
    client.start_as_current_observation.return_value = span_cm
    monkeypatch.setattr(
        observability_module,
        "propagate_attributes",
        MagicMock(return_value=attr_cm),
    )

    obs = Observability(
        ObservabilityConfig(
            public_key="pk-test",
            secret_key="sk-test",
            base_url="http://langfuse.test",
            environment="test",
            release=None,
        )
    )
    monkeypatch.setattr(obs, "_ensure_client", MagicMock(return_value=client))
    return obs, client, attr_cm, span_cm, span


def test_span_closes_normally(configured):
    obs, client, attr_cm, span_cm, span = configured

    with obs.trace_span("test.span", trace_name="test.trace", metadata={"key": "value"}) as current:
        assert current is span

    client.start_as_current_observation.assert_called_once_with(
        as_type="span", name="test.span", metadata={"key": "value"}
    )
    observability_module.propagate_attributes.assert_called_once_with(
        trace_name="test.trace",
        environment="test",
        metadata={"key": "value"},
        version=None,
    )
    span.update.assert_not_called()
    span_cm.__exit__.assert_called_once_with(None, None, None)
    attr_cm.__exit__.assert_called_once_with(None, None, None)


def test_business_exception_propagates_and_reaches_both_context_managers(configured):
    obs, _, attr_cm, span_cm, span = configured
    error = ValueError("business failure")

    with pytest.raises(ValueError) as raised:
        with obs.trace_span("test.span", trace_name="test.trace") as current:
            assert current is span
            raise error

    assert raised.value is error
    span.update.assert_called_once()
    kwargs = span.update.call_args.kwargs
    assert kwargs["level"] == "ERROR"
    assert "ValueError: business failure" in kwargs["status_message"]

    span_exit = span_cm.__exit__.call_args.args
    assert span_exit[0] is ValueError
    assert span_exit[1] is error
    assert span_exit[2] is not None
    attr_exit = attr_cm.__exit__.call_args.args
    assert attr_exit[0] is ValueError
    assert attr_exit[1] is error
    assert attr_exit[2] is not None
    assert span_cm.__exit__.call_count == 1
    assert attr_cm.__exit__.call_count == 1


def test_span_initialization_keyboard_interrupt_propagates(configured):
    obs, _, attr_cm, span_cm, _ = configured
    span_cm.__enter__.side_effect = KeyboardInterrupt()
    body_ran = False

    with pytest.raises(KeyboardInterrupt):
        with obs.trace_span("test.span", trace_name="test.trace"):
            body_ran = True

    assert not body_ran
    attr_cm.__exit__.assert_called_once_with(None, None, None)
    span_cm.__exit__.assert_not_called()


def test_initialization_cleanup_keyboard_interrupt_propagates(configured):
    obs, _, attr_cm, span_cm, _ = configured
    span_cm.__enter__.side_effect = RuntimeError("span setup failed")
    attr_cm.__exit__.side_effect = KeyboardInterrupt()
    body_ran = False

    with pytest.raises(KeyboardInterrupt):
        with obs.trace_span("test.span", trace_name="test.trace"):
            body_ran = True

    assert not body_ran
    attr_cm.__exit__.assert_called_once_with(None, None, None)
    span_cm.__exit__.assert_not_called()


def test_initialization_cleanup_failure_does_not_replace_keyboard_interrupt(configured):
    obs, _, attr_cm, span_cm, _ = configured
    span_cm.__enter__.side_effect = KeyboardInterrupt()
    attr_cm.__exit__.side_effect = RuntimeError("attribute cleanup failed")
    body_ran = False

    with pytest.raises(KeyboardInterrupt):
        with obs.trace_span("test.span", trace_name="test.trace"):
            body_ran = True

    assert not body_ran
    attr_cm.__exit__.assert_called_once_with(None, None, None)
    span_cm.__exit__.assert_not_called()


def test_span_creation_failure_is_fail_open(configured):
    obs, _, attr_cm, span_cm, _ = configured
    span_cm.__enter__.side_effect = RuntimeError("span setup failed")
    body_ran = False

    with obs.trace_span("test.span", trace_name="test.trace") as current:
        body_ran = True
        assert current is None

    assert body_ran
    span_cm.__exit__.assert_not_called()
    attr_cm.__exit__.assert_called_once_with(None, None, None)


def test_span_update_failure_does_not_replace_business_exception(configured):
    obs, _, attr_cm, span_cm, span = configured
    span.update.side_effect = RuntimeError("span update failed")
    error = LookupError("business failure")

    with pytest.raises(LookupError) as raised:
        with obs.trace_span("test.span", trace_name="test.trace"):
            raise error

    assert raised.value is error
    assert span_cm.__exit__.call_args.args[0] is LookupError
    assert span_cm.__exit__.call_args.args[1] is error
    assert attr_cm.__exit__.call_args.args[0] is LookupError
    assert attr_cm.__exit__.call_args.args[1] is error


def test_span_cleanup_failure_does_not_change_business_result(configured):
    obs, _, attr_cm, span_cm, _ = configured
    span_cm.__exit__.side_effect = RuntimeError("span cleanup failed")
    body_result = None

    with obs.trace_span("test.span", trace_name="test.trace"):
        body_result = "business value"

    assert body_result == "business value"
    span_cm.__exit__.assert_called_once()
    attr_cm.__exit__.assert_called_once()
    # ExitStack forwards the span cleanup error to the outer attribute context;
    # the error must still be swallowed at the observability boundary.
    assert attr_cm.__exit__.call_args.args[0] is RuntimeError


def test_attribute_cleanup_failure_does_not_change_business_result(configured):
    obs, _, attr_cm, span_cm, _ = configured
    attr_cm.__exit__.side_effect = RuntimeError("attribute cleanup failed")
    body_ran = False

    with obs.trace_span("test.span", trace_name="test.trace"):
        body_ran = True

    assert body_ran
    span_cm.__exit__.assert_called_once_with(None, None, None)
    attr_cm.__exit__.assert_called_once_with(None, None, None)


def test_attribute_setup_failure_is_fail_open(configured):
    obs, client, attr_cm, span_cm, _ = configured
    attr_cm.__enter__.side_effect = RuntimeError("attribute setup failed")
    body_ran = False

    with obs.trace_span("test.span", trace_name="test.trace") as current:
        body_ran = True
        assert current is None

    assert body_ran
    client.start_as_current_observation.assert_not_called()
    span_cm.__exit__.assert_not_called()


def test_cleanup_failure_does_not_replace_business_exception(configured):
    obs, _, attr_cm, span_cm, _ = configured
    span_cm.__exit__.side_effect = RuntimeError("span cleanup failed")
    error = ValueError("business failure")

    with pytest.raises(ValueError) as raised:
        with obs.trace_span("test.span", trace_name="test.trace"):
            raise error

    assert raised.value is error
    span_cm.__exit__.assert_called_once()
    attr_cm.__exit__.assert_called_once()


def test_unconfigured_observability_is_noop():
    obs = Observability(
        ObservabilityConfig(
            public_key=None,
            secret_key=None,
            base_url="http://langfuse.test",
            environment="test",
            release=None,
        )
    )
    body_ran = False

    with obs.trace_span("test.span", trace_name="test.trace") as current:
        body_ran = True
        assert current is None

    assert body_ran


def test_workbench_metadata_keeps_correlation_ids_separate():
    metadata = workbench_metadata(
        component="test",
        run_id="run-1",
        step_id="step-1",
        job_id="job-1",
        extra={"fixture": True},
    )

    assert metadata["workbench.application"] == "personal-ai-workbench"
    assert metadata["workbench.component"] == "test"
    assert metadata["workbench_run_id"] == "run-1"
    assert metadata["workbench_step_id"] == "step-1"
    assert metadata["workbench_job_id"] == "job-1"
    assert metadata["fixture"] is True
