"""Optional Langfuse observability boundary.

Langfuse is an observability sidecar, never a Workbench execution runtime. This
module is deliberately fail-open: missing configuration or a Langfuse outage
must never change the outcome of a business request or Worker job.
"""

from __future__ import annotations

import logging
import os
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Iterator, Mapping

try:  # Keep Workbench importable if the optional SDK is unavailable.
    from langfuse import Langfuse, propagate_attributes
except ImportError:  # pragma: no cover - exercised only in a broken install
    Langfuse = None  # type: ignore[assignment]
    propagate_attributes = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)

APPLICATION_NAME = "personal-ai-workbench"
DEFAULT_ENVIRONMENT = "local"
DEFAULT_BASE_URL = "http://localhost:3000"


@dataclass(frozen=True)
class ObservabilityConfig:
    public_key: str | None
    secret_key: str | None
    base_url: str
    environment: str
    release: str | None

    @classmethod
    def from_env(cls) -> "ObservabilityConfig":
        return cls(
            public_key=(os.getenv("LANGFUSE_PUBLIC_KEY") or "").strip() or None,
            secret_key=(os.getenv("LANGFUSE_SECRET_KEY") or "").strip() or None,
            base_url=(os.getenv("LANGFUSE_BASE_URL") or DEFAULT_BASE_URL).strip(),
            environment=(os.getenv("WORKBENCH_ENV") or DEFAULT_ENVIRONMENT).strip(),
            release=(os.getenv("WORKBENCH_RELEASE") or "").strip() or None,
        )

    @property
    def configured(self) -> bool:
        return bool(self.public_key and self.secret_key)


def workbench_metadata(
    *,
    component: str,
    run_id: str | None = None,
    step_id: str | None = None,
    job_id: str | None = None,
    extra: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build non-sensitive correlation metadata for a Workbench trace.

    Do not pass document text, prompts, user content or full chunks through this
    helper. Langfuse IDs and M05 IDs are correlation fields only; they never
    replace each other.
    """

    metadata: dict[str, Any] = {
        "workbench.application": APPLICATION_NAME,
        "workbench.component": component,
    }
    if run_id:
        metadata["workbench_run_id"] = str(run_id)
    if step_id:
        metadata["workbench_step_id"] = str(step_id)
    if job_id:
        metadata["workbench_job_id"] = str(job_id)
    if extra:
        metadata.update(dict(extra))
    return metadata


class Observability:
    """Small, fail-open facade over the current Langfuse Python SDK."""

    def __init__(self, config: ObservabilityConfig | None = None) -> None:
        self.config = config or ObservabilityConfig.from_env()
        self._client: Any | None = None
        self._init_attempted = False
        self._disabled_logged = False

    @property
    def configured(self) -> bool:
        return self.config.configured and Langfuse is not None

    def _ensure_client(self) -> Any | None:
        if not self.configured:
            if not self._disabled_logged:
                logger.info(
                    "Langfuse observability disabled; set LANGFUSE_PUBLIC_KEY and "
                    "LANGFUSE_SECRET_KEY to enable it"
                )
                self._disabled_logged = True
            return None
        if self._init_attempted:
            return self._client
        self._init_attempted = True
        try:
            self._client = Langfuse(
                public_key=self.config.public_key,
                secret_key=self.config.secret_key,
                base_url=self.config.base_url,
                environment=self.config.environment,
                release=self.config.release,
                tracing_enabled=True,
                timeout=5,
            )
            logger.info(
                "Langfuse observability enabled application=%s environment=%s base_url=%s",
                APPLICATION_NAME,
                self.config.environment,
                self.config.base_url,
            )
        except Exception:  # pragma: no cover - SDK/runtime failure is fail-open
            logger.exception("Langfuse client initialization failed; continuing without it")
            self._client = None
        return self._client

    def auth_check(self) -> bool:
        client = self._ensure_client()
        if client is None:
            return False
        try:
            return bool(client.auth_check())
        except Exception:
            logger.exception("Langfuse authentication check failed")
            return False

    @contextmanager
    def trace_span(
        self,
        name: str,
        *,
        trace_name: str | None = None,
        metadata: Mapping[str, Any] | None = None,
        environment: str | None = None,
    ) -> Iterator[Any | None]:
        """Yield a Langfuse span, or ``None`` when observability is unavailable.

        Business exceptions always propagate. Only observability setup/cleanup
        failures are swallowed and logged.
        """

        client = self._ensure_client()
        if client is None:
            yield None
            return

        trace_metadata = dict(metadata or {})
        stack = ExitStack()
        try:
            if propagate_attributes is not None:
                stack.enter_context(
                    propagate_attributes(
                        trace_name=trace_name,
                        environment=environment or self.config.environment,
                        metadata=trace_metadata,
                        version=self.config.release,
                    )
                )
            span = stack.enter_context(
                client.start_as_current_observation(
                    as_type="span",
                    name=name,
                    metadata=trace_metadata,
                )
            )
        except BaseException as exc:
            # ExitStack only contains Context Managers whose __enter__ completed.
            # Cleanup errors must not replace the original initialization error.
            try:
                stack.__exit__(None, None, None)
            except Exception:
                logger.exception("Langfuse setup cleanup failed")

            if isinstance(exc, Exception):
                logger.exception("Langfuse span setup failed; continuing without it")
                yield None
                return

            logger.exception("Langfuse span setup interrupted; propagating")
            raise

        try:
            yield span
        except BaseException as exc:
            try:
                span.update(
                    level="ERROR",
                    status_message=f"{type(exc).__name__}: {exc}"[:500],
                )
            except Exception:
                logger.exception("Could not mark Langfuse span as failed")

            # Pass the real business exception to both context managers. An
            # observability cleanup failure must never replace it.
            try:
                stack.__exit__(type(exc), exc, exc.__traceback__)
            except Exception:
                logger.exception("Langfuse span cleanup failed")
            raise
        else:
            try:
                stack.__exit__(None, None, None)
            except Exception:
                logger.exception("Langfuse span cleanup failed")

    def current_trace_id(self) -> str | None:
        client = self._client
        if client is None:
            return None
        try:
            return client.get_current_trace_id()
        except Exception:
            logger.exception("Could not read current Langfuse trace id")
            return None

    def trace_url(self, trace_id: str | None) -> str | None:
        client = self._client
        if client is None or not trace_id:
            return None
        try:
            return client.get_trace_url(trace_id=trace_id)
        except Exception:
            logger.exception("Could not build Langfuse trace URL")
            return None

    def flush(self) -> None:
        client = self._client
        if client is None:
            return
        try:
            client.flush()
        except Exception:
            logger.exception("Langfuse flush failed; business execution continues")

    def shutdown(self) -> None:
        client = self._client
        if client is None:
            return
        try:
            client.shutdown()
        except Exception:
            logger.exception("Langfuse shutdown failed; business execution continues")
        finally:
            self._client = None
            self._init_attempted = False


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@lru_cache(maxsize=1)
def get_observability() -> Observability:
    return Observability()


__all__ = [
    "APPLICATION_NAME",
    "Observability",
    "ObservabilityConfig",
    "get_observability",
    "utc_now",
    "workbench_metadata",
]
