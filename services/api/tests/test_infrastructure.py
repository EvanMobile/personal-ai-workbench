"""Unit tests for Infrastructure Control state and stop safety gates."""

from __future__ import annotations

import asyncio
import json

import pytest

from app.modules.infrastructure.service import (
    CommandError,
    CommandResult,
    InfrastructureController,
    InfrastructureService,
    Operation,
    StopBlocked,
)


def runtime(
    *,
    colima_available: bool = True,
    colima_running: bool = True,
    docker_available: bool = True,
    expected_running: bool = True,
    expected_healthy: bool = True,
    langfuse_healthy: bool = True,
    stop_blocked: bool = False,
) -> dict:
    return {
        "colima": {"available": colima_available, "running": colima_running},
        "docker": {"available": docker_available},
        "compose": {
            "all_expected_running": expected_running,
            "all_expected_healthy": expected_healthy,
        },
        "langfuse": {"status": "healthy" if langfuse_healthy else "unhealthy"},
        "stop_blocked": stop_blocked,
        "stop_block_reason": "other workload" if stop_blocked else None,
    }


def test_overall_running():
    assert InfrastructureController._overall(runtime(), None) == "running"


def test_overall_stopped_when_colima_is_down():
    assert (
        InfrastructureController._overall(
            runtime(colima_running=False, docker_available=False),
            None,
        )
        == "stopped"
    )


def test_overall_unknown_when_colima_is_unavailable():
    assert (
        InfrastructureController._overall(
            runtime(colima_available=False, colima_running=False),
            None,
        )
        == "unknown"
    )


def test_overall_degraded_when_containers_are_missing():
    assert (
        InfrastructureController._overall(
            runtime(expected_running=False),
            None,
        )
        == "degraded"
    )


def test_overall_prefers_active_operation_state():
    operation = Operation(action="stop", state="stopping", stage="STOPPING_LANGFUSE").snapshot()
    assert InfrastructureController._overall(runtime(), operation) == "stopping"


class FakeExecutor:
    def __init__(
        self,
        *,
        colima_payload: list[dict] | None = None,
        ps_failure: bool = False,
        inspect_failure: bool = False,
        docker_info_failure: bool = False,
    ) -> None:
        self.colima_payload = colima_payload or [
            {
                "name": "default",
                "status": "Running",
                "cpus": 4,
                "memory": 8 * 1024**3,
                "disk": 60 * 1024**3,
            }
        ]
        self.ps_failure = ps_failure
        self.inspect_failure = inspect_failure
        self.docker_info_failure = docker_info_failure
        self.docker_socket = "/tmp/fake-docker.sock"
        self.calls: list[list[str]] = []

    async def run(self, args, *, timeout=30.0, use_docker_host=True):
        self.calls.append(list(args))
        if args[:2] == ["colima", "list"]:
            return CommandResult(tuple(args), 0, json.dumps(self.colima_payload), "")
        if args[:2] == ["docker", "context"]:
            return CommandResult(tuple(args), 0, "colima", "")
        if args[:2] == ["docker", "info"]:
            if self.docker_info_failure:
                raise CommandError("docker engine unavailable")
            return CommandResult(tuple(args), 0, "29.5.2", "")
        if args[:2] == ["docker", "ps"]:
            if self.ps_failure:
                raise CommandError("docker ps failed")
            return CommandResult(
                tuple(args),
                0,
                "paw-langfuse-web\tpaw-langfuse\tlangfuse-web",
                "",
            )
        if args[:2] == ["docker", "inspect"]:
            if self.inspect_failure:
                raise CommandError("docker inspect failed")
            return CommandResult(tuple(args), 0, "/paw-langfuse-web\trunning\thealthy", "")
        raise AssertionError(f"unexpected command: {args}")

    async def checked(self, args, *, timeout=30.0):
        result = await self.run(args, timeout=timeout)
        if result.returncode != 0:
            raise CommandError(result.stderr or "command failed")
        return result


def make_service(executor: FakeExecutor) -> InfrastructureService:
    service = InfrastructureService(executor=executor)  # type: ignore[arg-type]
    async def healthy():
        return {"status": "healthy", "error": None}
    service.langfuse_health = healthy  # type: ignore[method-assign]
    return service


def run_stop(service: InfrastructureService) -> None:
    controller = InfrastructureController(service=service)
    operation = Operation(action="stop", state="stopping", stage="STOPPING_LANGFUSE")
    asyncio.run(controller._stop(operation))


def test_docker_ps_failure_blocks_stop_before_colima():
    executor = FakeExecutor(ps_failure=True)
    service = make_service(executor)

    with pytest.raises(StopBlocked):
        run_stop(service)

    assert not any(args[:3] == ["colima", "stop", "default"] for args in executor.calls)
    assert not any(args[:2] == ["bash", str(service_module_script())] for args in executor.calls)


def test_docker_inspect_failure_blocks_stop_before_colima():
    executor = FakeExecutor(inspect_failure=True)
    service = make_service(executor)

    with pytest.raises(StopBlocked):
        run_stop(service)

    assert not any(args[:3] == ["colima", "stop", "default"] for args in executor.calls)


def test_docker_unavailable_blocks_stop_before_colima():
    executor = FakeExecutor(docker_info_failure=True)
    service = make_service(executor)

    with pytest.raises(StopBlocked):
        run_stop(service)

    assert not any(args[:3] == ["colima", "stop", "default"] for args in executor.calls)


def test_colima_query_failure_is_not_treated_as_stopped(monkeypatch):
    class QueryFailureService:
        async def colima_status(self):
            return {
                "available": False,
                "running": False,
                "state": "unknown",
                "error": "colima list failed",
            }

    async def no_sleep(_):
        return None

    monkeypatch.setattr(asyncio, "sleep", no_sleep)
    controller = InfrastructureController(service=QueryFailureService())  # type: ignore[arg-type]
    with pytest.raises(CommandError):
        asyncio.run(controller._wait_for_stopped())


def test_missing_colima_profile_is_not_treated_as_stopped(monkeypatch):
    class MissingProfileService:
        async def colima_status(self):
            return {
                "available": True,
                "running": False,
                "state": "unknown",
                "error": "Colima profile not found: default",
            }

    async def no_sleep(_):
        return None

    monkeypatch.setattr(asyncio, "sleep", no_sleep)
    controller = InfrastructureController(service=MissingProfileService())  # type: ignore[arg-type]
    with pytest.raises(CommandError):
        asyncio.run(controller._wait_for_stopped())


def test_explicit_stopped_confirms_stop():
    class StoppedService:
        async def colima_status(self):
            return {"available": True, "running": False, "state": "Stopped", "error": None}

    controller = InfrastructureController(service=StoppedService())  # type: ignore[arg-type]
    asyncio.run(controller._wait_for_stopped())


def test_blocked_operation_state_is_visible():
    class BlockedService:
        async def runtime_status(self):
            return runtime(stop_blocked=True)

    controller = InfrastructureController(service=BlockedService())  # type: ignore[arg-type]
    operation = Operation(action="stop", state="stopping", stage="STOPPING_LANGFUSE")
    asyncio.run(controller._run(operation))
    assert operation.state == "blocked"
    assert operation.error


def test_restart_blocked_by_workloads_sets_blocked_state():
    class BlockedService:
        async def runtime_status(self):
            return runtime(stop_blocked=True)

    controller = InfrastructureController(service=BlockedService())  # type: ignore[arg-type]
    operation = Operation(
        action="restart",
        state="stopping",
        stage="STOPPING_LANGFUSE",
    )
    asyncio.run(controller._run(operation))
    assert operation.state == "blocked"
    assert operation.error


def test_start_failure_sets_failed_operation_state():
    class FailingStartService:
        async def colima_status(self):
            return {"available": False, "running": False, "state": "unknown", "error": "boom"}

    controller = InfrastructureController(service=FailingStartService())  # type: ignore[arg-type]
    operation = Operation(action="start", state="starting", stage="STARTING_COLIMA")
    asyncio.run(controller._run(operation))
    assert operation.state == "failed"
    assert "boom" in (operation.error or "")


def service_module_script():
    from app.modules.infrastructure import service as service_module
    return service_module.LANGFUSE_SCRIPT
