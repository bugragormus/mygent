"""Executable AgentRuntimeService — enforces permissions, reads memory, uses global scheduler."""

from __future__ import annotations

import threading
import time
from typing import Any

from studio.adapters.base import AdapterError
from studio.domain.models import AgentExecutionLog, AgentProfile
from studio.scheduler.runner import Scheduler
from studio.storage.repository import Repository


class AgentPermissionError(PermissionError):
    """Raised when an agent attempts a tool or capability not in its allowlist."""


class AgentRuntimeService:
    """Binds persisted AgentProfile records directly to runtime execution & logging."""

    def __init__(self, repo: Repository, scheduler: Scheduler) -> None:
        self.repo = repo
        self.scheduler = scheduler

    def build_effective_system_prompt(
        self, agent: AgentProfile, *, project_id: str | None = None
    ) -> str:
        mem = self.repo.agents.list_memory(agent.id, project_id=project_id)
        if not mem:
            return agent.system_prompt
        mem_lines = [f"- {m.key}: {m.value}" for m in mem[:12]]
        return (
            f"{agent.system_prompt}\n\n"
            f"Persistent project memory:\n" + "\n".join(mem_lines)
        )

    def assert_tool_allowed(self, agent: AgentProfile, tool_name: str) -> None:
        if not agent.enabled:
            raise AgentPermissionError(f"Agent '{agent.id}' is disabled.")
        if tool_name not in agent.allowed_tools:
            raise AgentPermissionError(
                f"Tool '{tool_name}' is not allowed for agent '{agent.id}'. "
                f"Allowed: {agent.allowed_tools}"
            )

    def run_logged(
        self,
        agent_id: str,
        tool_name: str,
        fn,
        *,
        input_payload: dict[str, Any],
        project_id: str | None = None,
        workflow_run_id: str | None = None,
        job_id: str | None = None,
        use_heavy_slot: bool = False,
        cancel_event: threading.Event | None = None,
    ) -> tuple[Any, AgentExecutionLog]:
        agent = self.repo.agents.get_agent(agent_id)
        if agent is None:
            raise AdapterError("AGENT_NOT_FOUND", f"Agent '{agent_id}' not found.")
        t0 = time.perf_counter()
        try:
            self.assert_tool_allowed(agent, tool_name)
            effective_prompt = self.build_effective_system_prompt(agent, project_id=project_id)
            if use_heavy_slot:
                with self.scheduler.acquire_heavy_slot(cancel_event, owner=f"agent:{agent.id}"):
                    output = fn(agent, effective_prompt)
            else:
                output = fn(agent, effective_prompt)
            elapsed = int((time.perf_counter() - t0) * 1000)
            log = self.repo.agents.record_execution(
                AgentExecutionLog(
                    agent_id=agent.id,
                    project_id=project_id,
                    workflow_run_id=workflow_run_id,
                    job_id=job_id,
                    status="succeeded",
                    input_payload=input_payload,
                    output_payload=output if isinstance(output, dict) else {"result": str(output)},
                    elapsed_ms=elapsed,
                )
            )
            return output, log
        except AgentPermissionError as exc:
            elapsed = int((time.perf_counter() - t0) * 1000)
            self.repo.agents.record_execution(
                AgentExecutionLog(
                    agent_id=agent.id,
                    project_id=project_id,
                    workflow_run_id=workflow_run_id,
                    job_id=job_id,
                    status="rejected",
                    input_payload=input_payload,
                    error_message=str(exc),
                    elapsed_ms=elapsed,
                )
            )
            raise
        except Exception as exc:
            elapsed = int((time.perf_counter() - t0) * 1000)
            self.repo.agents.record_execution(
                AgentExecutionLog(
                    agent_id=agent.id,
                    project_id=project_id,
                    workflow_run_id=workflow_run_id,
                    job_id=job_id,
                    status="failed",
                    input_payload=input_payload,
                    error_message=str(exc),
                    elapsed_ms=elapsed,
                )
            )
            raise
