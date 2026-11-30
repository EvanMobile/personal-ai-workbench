"""Backend-owned Infrastructure Control for the on-demand Langfuse stack.

The Workbench API runs on the macOS host. Only fixed, whitelisted Colima/Docker
commands are executed here. The frontend never receives a shell or Docker
socket access.
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from urllib.error import URLError
from urllib.request import urlopen

REPO_ROOT = Path(__file__).resolve().parents[5]
COMPOSE_FILE = REPO_ROOT / "infra" / "langfuse" / "compose.yaml"
ENV_FILE = REPO_ROOT / "infra" / "langfuse" / ".env"
LANGFUSE_SCRIPT = REPO_ROOT / "infra" / "langfuse" / "langfuse.sh"
COLIMA_PROFILE = "default"
COMPOSE_PROJECT = "paw-langfuse"
LANGFUSE_HEALTH_URL = "http://127.0.0.1:3000/api/public/health"
DOCKER_SOCKET = Path.home() / ".colima" / "default" / "docker.sock"

EXPECTED_CONTAINERS = {
    "langfuse-web": "paw-langfuse-web",
    "langfuse-worker": "paw-langfuse-worker",
    "langfuse-ai-gateway": "paw-langfuse-ai-gateway",
    "clickhouse": "paw-langfuse-clickhouse",
    "minio": "paw-langfuse-minio",
    "redis": "paw-langfuse-redis",
    "postgres": "paw-langfuse-postgres",
}

START_STAGES = [
    "STARTING_COLIMA",
    "WAITING_DOCKER",
    "STARTING_LANGFUSE",
    "WAITING_HEALTH",
    "RUNNING",
]
STOP_STAGES = [
    "STOPPING_LANGFUSE",
    "STOPPING_COLIMA",
    "VERIFYING_STOPPED",
    "STOPPED",
]
RESTART_STAGES = STOP_STAGES[:-1] + START_STAGES


class CommandError(RuntimeError):
    """A fixed host command failed or timed out."""


class OperationConflict(RuntimeError):
    """Another infrastructure operation is already active."""


class StopBlocked(RuntimeError):
    """Stopping the shared Colima VM would affect another workload."""


@dataclass
class CommandResult:
    args: tuple[str, ...]
    returncode: int
    stdout: str
    stderr: str


class HostExecutor:
    """Execute only fixed argv commands; no shell and no caller-supplied commands."""

    def __init__(self, docker_socket: Path = DOCKER_SOCKET) -> None:
        self.docker_socket = docker_socket

    @staticmethod
    def _resolve(name: str) -> str:
        found = shutil.which(name)
        if found:
            return found
        for candidate in (Path("/opt/homebrew/bin") / name, Path("/usr/local/bin") / name):
            if candidate.is_file():
                return str(candidate)
        raise CommandError(f"command not found: {name}")

    async def run(
        self,
        args: list[str],
        *,
        timeout: float = 30.0,
        use_docker_host: bool = True,
    ) -> CommandResult:
        executable = self._resolve(args[0])
        env = os.environ.copy()
        if use_docker_host:
            env["DOCKER_HOST"] = f"unix://{self.docker_socket}"
            env.pop("DOCKER_CONTEXT", None)
        process = await asyncio.create_subprocess_exec(
            executable,
            *args[1:],
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
        )
        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
        except asyncio.TimeoutError as exc:
            process.kill()
            await process.wait()
            raise CommandError(f"command timed out after {timeout:g}s: {args[0]}") from exc
        return CommandResult(
            args=tuple(args),
            returncode=process.returncode or 0,
            stdout=stdout.decode("utf-8", "replace").strip(),
            stderr=stderr.decode("utf-8", "replace").strip(),
        )

    async def checked(self, args: list[str], *, timeout: float = 30.0) -> CommandResult:
        result = await self.run(args, timeout=timeout)
        if result.returncode != 0:
            detail = result.stderr or result.stdout or f"exit {result.returncode}"
            raise CommandError(f"{args[0]} failed: {detail[:800]}")
        return result


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _bytes_to_gib(value: Any) -> float | None:
    try:
        return round(float(value) / 1024 / 1024 / 1024, 2)
    except (TypeError, ValueError):
        return None


@dataclass
class Operation:
    action: Literal["start", "stop", "restart"]
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    state: str = "starting"
    stage: str = "STARTING_COLIMA"
    message: str = ""
    error: str | None = None
    started_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)
    completed_at: str | None = None
    stage_history: list[dict[str, str]] = field(default_factory=list)

    def snapshot(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "action": self.action,
            "state": self.state,
            "stage": self.stage,
            "message": self.message,
            "error": self.error,
            "started_at": self.started_at,
            "updated_at": self.updated_at,
            "completed_at": self.completed_at,
            "stage_history": list(self.stage_history),
        }


class InfrastructureService:
    def __init__(self, executor: HostExecutor | None = None) -> None:
        self.executor = executor or HostExecutor()

    async def colima_status(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "profile": COLIMA_PROFILE,
            "available": False,
            "running": False,
            "state": "unknown",
            "cpus": None,
            "memory_bytes": None,
            "memory_gib": None,
            "disk_bytes": None,
            "disk_gib": None,
            "error": None,
        }
        try:
            out = await self.executor.checked(["colima", "list", "--json"], timeout=15)
            payload = json.loads(out.stdout or "[]")
            profiles = payload if isinstance(payload, list) else [payload]
            profile = next(
                (item for item in profiles if item.get("name") == COLIMA_PROFILE),
                None,
            )
            if profile is None:
                result["error"] = f"Colima profile not found: {COLIMA_PROFILE}"
                return result
            result.update(
                available=True,
                running=profile.get("status") == "Running",
                state=str(profile.get("status", "unknown")),
                cpus=profile.get("cpus"),
                memory_bytes=profile.get("memory"),
                memory_gib=_bytes_to_gib(profile.get("memory")),
                disk_bytes=profile.get("disk"),
                disk_gib=_bytes_to_gib(profile.get("disk")),
            )
        except (CommandError, json.JSONDecodeError, AttributeError) as exc:
            result["error"] = str(exc)
        return result

    async def docker_status(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "available": False,
            "context": None,
            "socket": str(self.executor.docker_socket),
            "server_version": None,
            "error": None,
        }
        try:
            context = await self.executor.run(
                ["docker", "context", "show"],
                timeout=5,
                use_docker_host=False,
            )
            if context.returncode == 0:
                result["context"] = context.stdout or None
        except CommandError as exc:
            result["error"] = str(exc)
        try:
            version = await self.executor.checked(
                ["docker", "info", "--format", "{{.ServerVersion}}"],
                timeout=10,
            )
            result["available"] = True
            result["server_version"] = version.stdout or None
        except CommandError as exc:
            result["error"] = str(exc)
        return result

    async def workloads(self) -> list[dict[str, Any]]:
        out = await self.executor.checked(
            [
                "docker",
                "ps",
                "-a",
                "--format",
                '{{.Names}}\t{{.Label "com.docker.compose.project"}}\t{{.Label "com.docker.compose.service"}}',
            ],
            timeout=15,
        )

        containers: list[dict[str, Any]] = []
        for line in out.stdout.splitlines():
            if not line.strip():
                continue
            parts = line.split("\t")
            if len(parts) < 3:
                raise CommandError("docker ps returned an unparseable workload row")
            name, project, service = parts[0], parts[1], parts[2]
            containers.append(
                {
                    "name": name,
                    "project": project or None,
                    "service": service or None,
                    "running": False,
                    "status": "unknown",
                    "health": "unknown",
                    "expected": name in EXPECTED_CONTAINERS.values(),
                }
            )
        if not containers:
            return containers

        names = [item["name"] for item in containers]
        inspected = await self.executor.checked(
            [
                "docker",
                "inspect",
                "--format",
                '{{.Name}}\t{{.State.Status}}\t{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}',
                *names,
            ],
            timeout=15,
        )
        by_name: dict[str, tuple[str, str]] = {}
        for line in inspected.stdout.splitlines():
            if not line.strip():
                continue
            parts = line.split("\t")
            if len(parts) < 3:
                raise CommandError("docker inspect returned an unparseable workload row")
            by_name[parts[0].lstrip("/")] = (parts[1], parts[2])
        missing = [item["name"] for item in containers if item["name"] not in by_name]
        if missing:
            raise CommandError(f"docker inspect did not return: {', '.join(missing)}")
        for item in containers:
            status, health = by_name[item["name"]]
            item["status"] = status
            item["health"] = health
            item["running"] = status == "running"
        return containers

    async def langfuse_health(self) -> dict[str, Any]:
        def probe() -> dict[str, Any]:
            try:
                with urlopen(LANGFUSE_HEALTH_URL, timeout=2.5) as response:  # noqa: S310 - fixed localhost URL
                    body = response.read().decode("utf-8", "replace")
                    payload = json.loads(body) if body else {}
                    return {
                        "url": LANGFUSE_HEALTH_URL,
                        "status": "healthy"
                        if response.status == 200 and payload.get("status") == "OK"
                        else "unhealthy",
                        "http_status": response.status,
                        "version": payload.get("version"),
                        "error": None,
                    }
            except (URLError, OSError, ValueError) as exc:
                return {
                    "url": LANGFUSE_HEALTH_URL,
                    "status": "unreachable",
                    "http_status": None,
                    "version": None,
                    "error": str(exc)[:300],
                }

        return await asyncio.to_thread(probe)

    async def runtime_status(self) -> dict[str, Any]:
        colima = await self.colima_status()
        docker = await self.docker_status()
        workload_check: dict[str, Any] = {"ok": False, "error": None}
        containers: list[dict[str, Any]] = []
        if not docker["available"]:
            workload_check["error"] = "Docker Engine unavailable; workload check could not run"
        else:
            try:
                containers = await self.workloads()
                workload_check = {"ok": True, "error": None}
            except CommandError as exc:
                workload_check["error"] = str(exc)
        langfuse = await self.langfuse_health()
        expected = [item for item in containers if item["name"] in EXPECTED_CONTAINERS.values()]
        other_running = (
            [
                item
                for item in containers
                if item["running"] and item["project"] != COMPOSE_PROJECT
            ]
            if workload_check["ok"]
            else []
        )
        all_expected_running = len(expected) == len(EXPECTED_CONTAINERS) and all(
            item["running"] for item in expected
        )
        all_expected_healthy = all_expected_running and all(
            item["health"] == "healthy" for item in expected
        )
        workload_failure_blocks_colima = not workload_check["ok"] and bool(colima.get("running"))
        stop_blocked = workload_failure_blocks_colima or bool(other_running)
        reason = None
        if workload_failure_blocks_colima:
            reason = (
                "无法确认 Docker 工作负载安全，禁止关闭 Colima："
                f"{workload_check['error']}"
            )
        elif other_running:
            names = ", ".join(item["name"] for item in other_running)
            reason = f"检测到非 paw-langfuse 运行中工作负载：{names}"
        return {
            "checked_at": _now(),
            "colima": colima,
            "docker": docker,
            "workload_check": workload_check,
            "compose": {
                "project": COMPOSE_PROJECT,
                "running": any(item["running"] for item in expected),
                "container_count": len(expected),
                "all_expected_running": all_expected_running,
                "all_expected_healthy": all_expected_healthy,
                "containers": expected,
            },
            "langfuse": langfuse,
            "other_workloads": other_running,
            "stop_blocked": stop_blocked,
            "stop_block_reason": reason,
            "expected_containers": list(EXPECTED_CONTAINERS.values()),
        }


class InfrastructureController:
    def __init__(self, service: InfrastructureService | None = None) -> None:
        self.service = service or InfrastructureService()
        self._lock = asyncio.Lock()
        self._operation: Operation | None = None
        self._task: asyncio.Task[None] | None = None

    def current_operation(self) -> dict[str, Any] | None:
        return self._operation.snapshot() if self._operation else None

    def _set_stage(self, operation: Operation, stage: str, message: str) -> None:
        operation.stage = stage
        operation.message = message
        operation.updated_at = _now()
        operation.stage_history.append({"stage": stage, "at": operation.updated_at})

    def _finish(self, operation: Operation, state: str, stage: str, message: str) -> None:
        operation.state = state
        operation.stage = stage
        operation.message = message
        operation.completed_at = _now()
        operation.updated_at = operation.completed_at
        operation.stage_history.append({"stage": stage, "at": operation.updated_at})

    async def status(self) -> dict[str, Any]:
        runtime = await self.service.runtime_status()
        operation = self.current_operation()
        overall = self._overall(runtime, operation)
        return {**runtime, "overall": overall, "operation": operation}

    @staticmethod
    def _overall(runtime: dict[str, Any], operation: dict[str, Any] | None) -> str:
        if operation:
            state = operation["state"]
            if state in {"starting", "stopping", "failed", "blocked"}:
                return state
        colima = runtime["colima"]
        docker = runtime["docker"]
        if not colima.get("available"):
            return "unknown"
        if not colima.get("running"):
            return "stopped"
        if not docker.get("available"):
            return "degraded"
        compose = runtime["compose"]
        if not compose.get("all_expected_running"):
            return "degraded"
        if runtime["langfuse"].get("status") != "healthy":
            return "degraded"
        return "running"

    async def start_action(self, action: Literal["start", "stop", "restart"]) -> dict[str, Any]:
        async with self._lock:
            if self._task is not None and not self._task.done():
                raise OperationConflict("infrastructure operation already running")
            initial_stage = "STARTING_COLIMA" if action == "start" else "STOPPING_LANGFUSE"
            initial_state = "starting" if action == "start" else "stopping"
            operation = Operation(action=action, state=initial_state, stage=initial_stage)
            self._operation = operation
            self._task = asyncio.create_task(self._run(operation))
            return operation.snapshot()

    async def _run(self, operation: Operation) -> None:
        try:
            if operation.action == "start":
                await self._start(operation)
            elif operation.action == "stop":
                await self._stop(operation)
            else:
                await self._stop(operation)
                await self._start(operation)
        except (CommandError, StopBlocked, Exception) as exc:
            operation.state = "blocked" if isinstance(exc, StopBlocked) else "failed"
            operation.error = str(exc)[:1200]
            operation.message = operation.error
            operation.updated_at = _now()
            operation.completed_at = operation.updated_at

    async def _start(self, operation: Operation) -> None:
        operation.state = "starting"
        self._set_stage(operation, "STARTING_COLIMA", "检查并启动 Colima default Profile")
        colima = await self.service.colima_status()
        if colima.get("error"):
            raise CommandError(colima["error"])
        if not colima.get("running"):
            await self.service.executor.checked(
                ["colima", "start", COLIMA_PROFILE],
                timeout=240,
            )
            colima = await self.service.colima_status()
        if not colima.get("running"):
            raise CommandError("Colima did not reach Running state")

        self._set_stage(operation, "WAITING_DOCKER", "等待 Docker Engine Ready")
        await self._wait_for_docker()

        self._set_stage(operation, "STARTING_LANGFUSE", "启动 paw-langfuse Compose Stack")
        await self.service.executor.checked(
            ["bash", str(LANGFUSE_SCRIPT), "start"],
            timeout=260,
        )

        self._set_stage(operation, "WAITING_HEALTH", "等待 Langfuse Health Check")
        await self._wait_for_healthy_containers()
        self._finish(operation, "running", "RUNNING", "Infrastructure Ready")

    async def _stop(self, operation: Operation) -> None:
        operation.state = "stopping"
        self._set_stage(operation, "STOPPING_LANGFUSE", "检查工作负载并停止 Langfuse")
        runtime = await self.service.runtime_status()
        if not runtime["colima"].get("available"):
            raise StopBlocked("Colima status could not be confirmed; refusing to stop")
        if runtime["stop_blocked"]:
            raise StopBlocked(runtime["stop_block_reason"] or "other workloads are running")
        if runtime["colima"].get("running"):
            await self.service.executor.checked(
                ["bash", str(LANGFUSE_SCRIPT), "stop"],
                timeout=150,
            )
            runtime = await self.service.runtime_status()
            if any(item["running"] for item in runtime["compose"]["containers"]):
                raise CommandError("Langfuse containers are still running")
            if runtime["stop_blocked"]:
                raise StopBlocked(runtime["stop_block_reason"] or "other workloads appeared")

            self._set_stage(operation, "STOPPING_COLIMA", "关闭 Colima default Profile")
            await self.service.executor.checked(
                ["colima", "stop", COLIMA_PROFILE],
                timeout=240,
            )
        else:
            self._set_stage(operation, "STOPPING_COLIMA", "Colima already stopped")

        self._set_stage(operation, "VERIFYING_STOPPED", "确认 Colima VM 已停止")
        await self._wait_for_stopped()
        self._finish(operation, "stopped", "STOPPED", "Infrastructure Stopped")

    async def _wait_for_docker(self) -> None:
        for _ in range(90):
            docker = await self.service.docker_status()
            if docker["available"]:
                return
            await asyncio.sleep(2)
        raise CommandError("Docker Engine did not become ready")

    async def _wait_for_healthy_containers(self) -> None:
        for _ in range(90):
            runtime = await self.service.runtime_status()
            if (
                runtime["compose"]["all_expected_running"]
                and runtime["compose"]["all_expected_healthy"]
                and runtime["langfuse"].get("status") == "healthy"
            ):
                return
            await asyncio.sleep(2)
        raise CommandError("Langfuse Health Check timed out")

    async def _wait_for_stopped(self) -> None:
        last_error: str | None = None
        for _ in range(60):
            colima = await self.service.colima_status()
            if (
                colima.get("available")
                and colima.get("running") is False
                and colima.get("state") == "Stopped"
            ):
                return
            if colima.get("error"):
                last_error = str(colima["error"])
            elif not colima.get("available") or colima.get("state") != "Stopped":
                last_error = f"unexpected Colima state: {colima.get('state')}"
            await asyncio.sleep(2)
        detail = f": {last_error}" if last_error else ""
        raise CommandError(f"Colima stopped state could not be confirmed{detail}")


_controller: InfrastructureController | None = None


def get_infrastructure_controller() -> InfrastructureController:
    global _controller
    if _controller is None:
        _controller = InfrastructureController()
    return _controller
