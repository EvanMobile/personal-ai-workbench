#!/usr/bin/env python3
"""Send one non-sensitive trace to Langfuse for Phase 1 verification.

This is a standalone smoke test, not a product API and not a fake M05 run.
Run from services/api with the Langfuse environment variables exported.
"""

from __future__ import annotations

import argparse
import json
import sys
import time

from app.core.observability import (
    APPLICATION_NAME,
    get_observability,
    utc_now,
    workbench_metadata,
)

TRACE_NAME = "workbench.observability.smoke_test"
CHILD_SPAN_NAME = "workbench.observability.smoke_test.custom_span"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--require",
        action="store_true",
        help="Fail if Langfuse is unconfigured or the trace cannot be sent.",
    )
    args = parser.parse_args()

    obs = get_observability()
    if not obs.configured:
        message = (
            "Langfuse is not configured; set LANGFUSE_PUBLIC_KEY, "
            "LANGFUSE_SECRET_KEY and LANGFUSE_BASE_URL."
        )
        print(message)
        return 2 if args.require else 0

    if not obs.auth_check():
        print("Langfuse authentication check failed.")
        return 1

    started_at = utc_now()
    started = time.perf_counter()
    trace_id: str | None = None
    try:
        metadata = workbench_metadata(
            component="observability.smoke_test",
            extra={
                "workbench.smoke_test": True,
                "workbench.smoke_test.scenario": "phase_1_trace",
                "workbench.smoke_test.non_sensitive": True,
                "workbench.started_at": started_at,
            },
        )
        with obs.trace_span(
            TRACE_NAME,
            trace_name=TRACE_NAME,
            metadata=metadata,
        ) as root_span:
            if root_span is None:
                print("Langfuse trace setup returned no span.")
                return 1
            trace_id = obs.current_trace_id()

            with obs.trace_span(
                CHILD_SPAN_NAME,
                metadata=workbench_metadata(
                    component="observability.smoke_test.custom_span",
                    extra={"workbench.smoke_test": True},
                ),
            ) as child_span:
                if child_span is not None:
                    child_span.update(
                        input="non-sensitive smoke test",
                        output="custom span completed",
                        metadata={"workbench.smoke_test": True},
                    )

            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            root_span.update(
                output="success",
                metadata={
                    "workbench.finished_at": utc_now(),
                    "workbench.duration_ms": duration_ms,
                    "workbench.status": "success",
                },
            )
    except Exception as exc:  # Keep the failure visible in the smoke runner.
        print(f"Langfuse smoke test failed: {type(exc).__name__}: {exc}")
        return 1
    finally:
        obs.flush()

    duration_ms = round((time.perf_counter() - started) * 1000, 2)
    result = {
        "trace_name": TRACE_NAME,
        "child_span_name": CHILD_SPAN_NAME,
        "application": APPLICATION_NAME,
        "environment": obs.config.environment,
        "trace_id": trace_id,
        "trace_url": obs.trace_url(trace_id),
        "duration_ms": duration_ms,
        "status": "success",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    obs.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
