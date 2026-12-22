"""Run trials, append one JSONL record each, and resume without repeating or losing trials.

A trial is identified by (task, condition, repeat). A record is written only after a trial
finishes, so a run stopped mid-trial reruns that trial and nothing else. Infrastructure errors
are recorded, then retried as new attempts; they never count as model failures.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from mcp import Client
from pydantic import BaseModel

from mock_servers import github_jira, issues, obsidian_filesystem, planted, slack_teams
from mock_servers.common import MockState
from workbench.budget import check_fit
from workbench.checks import arguments_ok, check_state, classify
from workbench.conditions import Condition, arrange, trial_seed
from workbench.definitions import server_info
from workbench.models.base import (
    ContextOverflow,
    FormatError,
    ModelClient,
    ModelUnavailable,
)
from workbench.snapshot import (
    ServerInfo,
    Snapshot,
    canonical_json,
    capture_tools,
    make_snapshot,
    sha256,
)
from workbench.tasks import Task

SYSTEM_PROMPT = (
    "You are an assistant with access to tools. Use a tool only when the user's request "
    "needs one. When the request is complete, reply to the user in plain text without "
    "calling any more tools."
)


@dataclass(frozen=True)
class MockServerSpec:
    servers: list[ServerInfo]  # the real (or own) servers whose tools this mock serves
    build: Callable[[MockState], Any]
    server_of: Callable[[str], str]  # tool name -> one of `servers`, for tool keys
    volatile: tuple[str, ...] = ()  # bookkeeping paths ignored by the unexpected-change rule
    module: Any = None  # the mock module, for servers that planted faults can wrap


MOCK_SERVERS: dict[str, MockServerSpec] = {
    issues.SERVER_NAME: MockServerSpec(
        servers=[
            ServerInfo(
                name=issues.SERVER_NAME,
                source="mock_servers/issues.py (our own definitions)",
                version="0.1.0",
                licence="project's own code",
            )
        ],
        build=issues.build_server,
        server_of=lambda _name: issues.SERVER_NAME,
    ),
    slack_teams.SERVER_NAME: MockServerSpec(
        servers=[server_info("slack"), server_info("teams")],
        build=slack_teams.build_server,
        server_of=slack_teams.server_of,
        module=slack_teams,
    ),
    github_jira.SERVER_NAME: MockServerSpec(
        servers=[server_info("github"), server_info("jira")],
        build=github_jira.build_server,
        server_of=github_jira.server_of,
        module=github_jira,
    ),
    obsidian_filesystem.SERVER_NAME: MockServerSpec(
        servers=[server_info("obsidian"), server_info("filesystem")],
        build=obsidian_filesystem.build_server,
        server_of=obsidian_filesystem.server_of,
        module=obsidian_filesystem,
        volatile=obsidian_filesystem.VOLATILE,
    ),
}


def resolve_spec(server_name: str, faults: list[str] | tuple[str, ...] = ()) -> MockServerSpec:
    """The mock server for a run, with any planted faults applied."""
    spec = MOCK_SERVERS[server_name]
    if not faults:
        return spec
    if spec.module is None:
        raise StopRun(f"Mock server {server_name} does not support planted faults")
    loaded = [planted.load_fault(f) for f in faults]
    build, server_of = planted.wrap(spec.module, loaded)
    return MockServerSpec(
        servers=[*spec.servers, planted.planted_info(loaded)],
        build=build,
        server_of=server_of,
        volatile=spec.volatile,
        module=None,
    )


class RunConfig(BaseModel):
    run_id: str
    results_path: Path
    repeats: int
    seed: int
    step_limit: int = 8
    max_attempts: int = 3  # per trial, for infrastructure errors only
    condition: Condition = Condition()
    faults: list[str] = []  # planted fault ids (faults/<id>.json); never for gate decisions
    num_ctx: int
    reply_tokens: int


class StopRun(Exception):
    """A problem that would affect every remaining trial, so the run stops."""


def code_version() -> str:
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "no-commit"
    dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True).stdout
    return commit + ("+dirty" if dirty.strip() else "")


def unreadable_lines(path: Path) -> list[int]:
    """Line numbers that are not valid JSON: records cut short by a crash mid-write."""
    if not path.exists():
        return []
    bad = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if line.strip():
            try:
                json.loads(line)
            except json.JSONDecodeError:
                bad.append(i)
    return bad


def read_records(path: Path) -> list[dict[str, Any]]:
    """Read records, skipping lines cut short by a crash.

    The file is append-only, so a cut line stays where it is and later records follow it.
    Its trial was never counted as done, so it was rerun; skipping it loses nothing.
    `summary` reports how many lines were skipped.
    """
    if not path.exists():
        return []
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return records


def append_record(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as f:
        # If a previous crash left a partial line, start on a fresh line instead of joining it.
        f.seek(0, os.SEEK_END)
        if f.tell() > 0:
            f.seek(-1, os.SEEK_END)
            if f.read(1) != b"\n":
                f.write(b"\n")
        f.write((json.dumps(record, ensure_ascii=False) + "\n").encode("utf-8"))
        f.flush()
        os.fsync(f.fileno())


async def take_snapshot(
    server_name: str, state_data: dict[str, Any], faults: list[str] | tuple[str, ...] = ()
) -> Snapshot:
    spec = resolve_spec(server_name, faults)
    async with Client(spec.build(MockState(state_data))) as client:
        tools = await capture_tools(client, spec.server_of)
    today = datetime.now(UTC).date().isoformat()
    infos = [
        s if s.captured_on else s.model_copy(update={"captured_on": today}) for s in spec.servers
    ]
    return make_snapshot(infos, tools)


def _result_text(result: Any) -> str:
    parts = [getattr(c, "text", "") for c in result.content]
    return "\n".join(p for p in parts if p)


async def run_trial(
    task: Task,
    repeat: int,
    attempt: int,
    model: ModelClient,
    model_info: dict[str, Any],
    snapshot: Snapshot,
    cfg: RunConfig,
    config_hash: str,
    code: str,
) -> dict[str, Any]:
    seed = trial_seed(cfg.seed, task.id, repeat)
    tools = arrange(snapshot, cfg.condition, task, seed)
    by_visible = {t.visible_name: t for t in tools}
    state = MockState(task.initial_state)
    spec = resolve_spec(task.server, cfg.faults)

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": task.prompt},
    ]
    calls: list[dict[str, Any]] = []
    raw_responses: list[Any] = []
    prompt_tokens: list[int | None] = []
    output_tokens: list[int | None] = []
    format_error = step_limit = infra = False
    error: str | None = None
    context_overflow: ContextOverflow | None = None
    definitions_changed = False
    started = time.perf_counter()

    try:
        async with Client(spec.build(state)) as client:
            live = await capture_tools(client, spec.server_of)
            # Raising inside the client block would arrive wrapped in an ExceptionGroup,
            # so problems that must stop the run are raised after it closes.
            definitions_changed = make_snapshot(snapshot.servers, live).id != snapshot.id
            for step in range(0 if definitions_changed else cfg.step_limit):
                # Caught here, inside the client block: anything escaping it arrives wrapped
                # in an ExceptionGroup by the SDK's task group.
                try:
                    reply = await model.chat(messages, tools, seed)
                except FormatError as exc:
                    format_error, error = True, str(exc)
                    raw_responses.append(exc.raw)
                    break
                except ModelUnavailable as exc:
                    infra, error = True, f"model unavailable: {exc}"
                    break
                except ContextOverflow as exc:
                    context_overflow = exc
                    break
                raw_responses.append(reply.raw)
                prompt_tokens.append(reply.prompt_tokens)
                output_tokens.append(reply.output_tokens)
                messages.append(
                    {
                        "role": "assistant",
                        "content": reply.text,
                        "tool_calls": [c.model_dump() for c in reply.tool_calls],
                    }
                )
                if not reply.tool_calls:
                    break
                for call in reply.tool_calls:
                    tool = by_visible.get(call.name)
                    if tool is None:
                        # Calling a tool that is not shown is the model's mistake; tell it so.
                        text, is_error = f"Unknown tool: {call.name}", True
                    else:
                        result = await client.call_tool(tool.name, call.arguments)
                        text, is_error = _result_text(result), bool(result.is_error)
                    calls.append(
                        {
                            "step": step,
                            "visible_name": call.name,
                            "tool": tool.key if tool else None,
                            "arguments": call.arguments,
                            "result": text,
                            "is_error": is_error,
                        }
                    )
                    messages.append({"role": "tool", "tool_name": call.name, "content": text})
            else:
                step_limit = not definitions_changed
    except Exception as exc:
        # Starting or stopping the in-process server failed: a harness problem.
        infra, error = True, f"mock server session failed: {exc!r}"
    if definitions_changed:
        raise StopRun("Mock server's tool definitions changed during the run")
    if context_overflow is not None:
        raise context_overflow
    if state.internal_errors:
        infra, error = True, f"mock server error: {state.internal_errors}"

    final_ok, failures = check_state(
        task.initial_state, state.data, task.expected_state, spec.volatile
    )
    outcome = classify(
        task,
        calls,
        final_ok,
        format_error=format_error,
        step_limit=step_limit,
        infrastructure_error=infra,
    )
    return {
        "run_id": cfg.run_id,
        "trial_id": f"{cfg.run_id}/{task.id}/{cfg.condition.name}/r{repeat}/a{attempt}",
        "timestamp": datetime.now(UTC).isoformat(),
        "code_version": code,
        "config_hash": config_hash,
        "fake": model.is_fake,
        "task_id": task.id,
        "task_verified": task.verified,
        "condition": cfg.condition.name,
        "faults": list(cfg.faults),  # planted faults; never use these trials for gate 1
        "repeat": repeat,
        "attempt": attempt,
        "seed": seed,
        "toolset_id": snapshot.id,
        "visible_tools": sorted(t.key for t in tools),
        "tool_order": [t.key for t in tools],
        "model": model_info["model"],
        "model_digest": model_info["model_digest"],
        "settings": model_info["settings"],
        "step_limit": cfg.step_limit,
        "other_models_loaded": model_info.get("other_models_loaded"),
        "tool_calls": calls,
        "raw_response": raw_responses,
        "final_message": messages[-1].get("content")
        if messages[-1]["role"] == "assistant"
        else None,
        "outcome": outcome,
        "final_state_ok": final_ok,
        "state_failures": failures,
        "arguments_ok": arguments_ok([c for c in calls if c["tool"]], task.required_arguments),
        "error": error,
        "prompt_tokens": prompt_tokens,
        "output_tokens": output_tokens,
        "latency_ms": round((time.perf_counter() - started) * 1000),
    }


def config_fingerprint(
    cfg: RunConfig, model_info: dict[str, Any], snapshot: Snapshot, tasks: list[Task]
) -> str:
    """Everything that must stay the same for resumed trials to belong to one run."""
    return sha256(
        canonical_json(
            {
                "model": model_info["model"],
                "digest": model_info["model_digest"],
                "settings": model_info["settings"],
                "toolset": snapshot.id,
                "tasks": sorted(sha256(canonical_json(t.model_dump())) for t in tasks),
                "seed": cfg.seed,
                "step_limit": cfg.step_limit,
                "condition": cfg.condition.model_dump(),
                "faults": cfg.faults,
                "system_prompt": SYSTEM_PROMPT,
            }
        )
    )


def refuse_hidden_faults(faults: list[str], task: Task, visible: set[str]) -> None:
    """A fault whose changed tools are all hidden would test nothing while looking like a run."""
    for fault in map(planted.load_fault, faults):
        changed = {f"{planted.PLANTED}/{t.name}" for t in fault.add_tools}
        changed |= {o.tool for o in fault.override_tools}
        if not changed & visible:
            raise StopRun(f"{fault.id} changes only tools that {task.id} does not see")


async def run(
    tasks: list[Task],
    model: ModelClient,
    cfg: RunConfig,
    on_record: Callable[[dict[str, Any]], None] | None = None,
) -> list[dict[str, Any]]:
    servers = {t.server for t in tasks}
    if len(servers) != 1:
        raise StopRun(f"Milestone 1 supports one mock server per run, got {sorted(servers)}")
    server = servers.pop()
    snapshot = await take_snapshot(server, tasks[0].initial_state, cfg.faults)
    model_info = await model.describe()
    fingerprint = config_fingerprint(cfg, model_info, snapshot, tasks)
    code = code_version()

    # Refuse oversized toolsets before any model call.
    for task in tasks:
        tools = arrange(snapshot, cfg.condition, task, 0)
        refuse_hidden_faults(cfg.faults, task, {t.key for t in tools})
        check_fit(tools, SYSTEM_PROMPT, task.prompt, cfg.num_ctx, cfg.reply_tokens, cfg.step_limit)

    existing = read_records(cfg.results_path)
    foreign = {r["config_hash"] for r in existing} - {fingerprint}
    if foreign:
        raise StopRun(
            f"{cfg.results_path} holds trials from a different configuration. "
            "Use a new results file for a new configuration; records are never mixed."
        )

    done: set[tuple[str, int]] = set()
    attempts: dict[tuple[str, int], int] = {}
    for r in existing:
        key = (r["task_id"], r["repeat"])
        attempts[key] = max(attempts.get(key, 0), r["attempt"])
        if r["outcome"] != "infrastructure_error":
            done.add(key)

    written: list[dict[str, Any]] = []
    for repeat in range(cfg.repeats):
        for task in tasks:
            key = (task.id, repeat)
            while key not in done and attempts.get(key, 0) < cfg.max_attempts:
                attempt = attempts.get(key, 0) + 1
                try:
                    record = await run_trial(
                        task, repeat, attempt, model, model_info, snapshot, cfg, fingerprint, code
                    )
                except ContextOverflow as exc:
                    raise StopRun(str(exc)) from exc
                append_record(cfg.results_path, record)
                written.append(record)
                attempts[key] = attempt
                if record["outcome"] != "infrastructure_error":
                    done.add(key)
                if on_record:
                    on_record(record)
    return written


def new_run_id() -> str:
    return datetime.now(UTC).strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
