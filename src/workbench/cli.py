"""Command line: `workbench snapshot`, `workbench run`, `workbench summary`,
`workbench compare`, `workbench reproduce`."""

from __future__ import annotations

import json
import statistics
from collections import Counter
from pathlib import Path
from typing import Literal

import anyio
import typer

from workbench.budget import ToolsetTooLarge
from workbench.compare import NotComparable
from workbench.compare import compare as compare_records
from workbench.conditions import Condition, InvalidToolset
from workbench.models.base import ModelUnavailable
from workbench.models.ollama import OllamaClient, OllamaSettings
from workbench.reproduce import reproduce as reproduce_results
from workbench.runner import (
    RunConfig,
    StopRun,
    new_run_id,
    read_records,
    run,
    take_snapshot,
    unreadable_lines,
)
from workbench.tasks import UnverifiedTasks, load_tasks

app = typer.Typer(no_args_is_help=True, add_completion=False)


@app.command()
def snapshot(
    server: str = typer.Option("issues", help="Mock server name"),
    tasks: Path = typer.Option(Path("tasks/dev"), help="Folder whose first task gives the data"),
    out: Path = typer.Option(..., help="Where to write the snapshot JSON"),
    fault: list[str] = typer.Option([], help="Planted fault id from faults/ (repeatable)"),
) -> None:
    """Capture a mock server's tool definitions with a stable hash."""
    first = load_tasks(tasks, allow_unverified=True)[0]
    snap = anyio.run(take_snapshot, server, first.initial_state, fault)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(snap.model_dump_json(indent=2), encoding="utf-8")
    typer.echo(f"{snap.id}  {len(snap.tools)} tools -> {out}")


@app.command(name="run")
def run_cmd(
    model: str = typer.Option(..., help="Ollama model tag, e.g. qwen3:8b"),
    num_ctx: int = typer.Option(..., help="Context length. Required: never use the default"),
    temperature: float = typer.Option(..., help="Sampling temperature. Required, recorded"),
    condition: Literal["base", "added"] = typer.Option(
        ..., help="base: only the task's own app. added: both apps of the pair. Required, recorded"
    ),
    tasks: Path = typer.Option(Path("tasks/dev")),
    task: list[str] = typer.Option([], help="Run only this task id (repeatable)"),
    repeats: int = typer.Option(5),
    seed: int = typer.Option(..., help="Run seed. Required, recorded"),
    run_id: str = typer.Option(None, help="Reuse an id to resume a stopped run"),
    results_dir: Path = typer.Option(Path("results")),
    step_limit: int = typer.Option(8),
    max_reply_tokens: int = typer.Option(1024),
    think: bool = typer.Option(False, help="Let thinking models think before answering"),
    allow_unverified: bool = typer.Option(False, help="Debugging only: use unverified tasks"),
    fault: list[str] = typer.Option(
        [], help="Planted fault id from faults/ (repeatable). Harness checks only, not gates"
    ),
) -> None:
    """Run every task REPEATS times on a local model and append trial records."""
    try:
        task_list = load_tasks(tasks, allow_unverified=allow_unverified)
    except UnverifiedTasks as exc:
        typer.echo(f"Refused: {exc}", err=True)
        raise typer.Exit(2) from exc
    unknown = sorted(set(task) - {t.id for t in task_list})
    if unknown:
        typer.echo(f"Refused: no such task in {tasks}: {unknown}", err=True)
        raise typer.Exit(2)
    if task:
        task_list = [t for t in task_list if t.id in task]
    rid = run_id or new_run_id()
    cfg = RunConfig(
        run_id=rid,
        results_path=results_dir / f"{rid}.jsonl",
        repeats=repeats,
        seed=seed,
        step_limit=step_limit,
        num_ctx=num_ctx,
        reply_tokens=max_reply_tokens,
        faults=fault,
        condition=Condition(name=condition),
    )
    client = OllamaClient(
        OllamaSettings(
            model=model,
            num_ctx=num_ctx,
            temperature=temperature,
            max_reply_tokens=max_reply_tokens,
            think=think,
        )
    )

    def show(record: dict) -> None:
        typer.echo(
            f"{record['task_id']:24} r{record['repeat']} a{record['attempt']}  "
            f"{record['outcome']:20} {record['latency_ms'] / 1000:6.1f}s"
        )

    typer.echo(f"run {rid} -> {cfg.results_path}")
    try:
        anyio.run(run, task_list, client, cfg, show)
    except (ToolsetTooLarge, InvalidToolset, StopRun, ModelUnavailable) as exc:
        typer.echo(f"Refused: {exc}", err=True)
        raise typer.Exit(2) from exc
    summary(cfg.results_path)


@app.command()
def summary(results: Path) -> None:
    """Count outcomes and time per trial in a results file."""
    records = read_records(results)
    if not records:
        typer.echo("No records.")
        return
    if any(r.get("fake") for r in records):
        typer.echo("FAKE MODEL: these numbers test the code only and are not findings.")
    counts = Counter(r["outcome"] for r in records)
    model_trials = [r for r in records if r["outcome"] != "infrastructure_error"]
    typer.echo(f"{len(records)} records, {len(model_trials)} excluding infrastructure errors")
    for outcome, n in counts.most_common():
        typer.echo(f"  {outcome:22} {n}")
    if model_trials:
        secs = [r["latency_ms"] / 1000 for r in model_trials]
        typer.echo(
            f"seconds per trial: median {statistics.median(secs):.1f}, "
            f"mean {statistics.mean(secs):.1f}, min {min(secs):.1f}, max {max(secs):.1f}"
        )
        shared = sorted({m for r in records for m in (r.get("other_models_loaded") or [])})
        if shared:
            typer.echo(f"WARNING: other models were loaded during the run: {shared}")
        unverified = sorted({r["task_id"] for r in records if not r.get("task_verified")})
        if unverified:
            typer.echo(f"WARNING: unverified tasks used (debugging only): {unverified}")
    given_up = {(r["task_id"], r["repeat"]) for r in records} - {
        (r["task_id"], r["repeat"]) for r in model_trials
    }
    if given_up:
        typer.echo(
            f"WARNING: {len(given_up)} trial(s) have only infrastructure errors, so there is no "
            f"result for them (task, repeat): {sorted(given_up)}"
        )
    cut = unreadable_lines(results)
    if cut:
        typer.echo(
            f"Skipped {len(cut)} line(s) cut short by a crash (lines {cut}); rerun, not lost."
        )
    typer.echo(json.dumps(dict(counts)))


@app.command()
def compare(
    before: list[Path] = typer.Option(..., help="Results file of the first condition (repeatable)"),
    after: list[Path] = typer.Option(..., help="Results file of the second (repeatable)"),
) -> None:
    """Drop in success from BEFORE to AFTER on the same tasks, with a 95% interval over tasks."""
    left = [r for f in before for r in read_records(f)]
    right = [r for f in after for r in read_records(f)]
    try:
        c = compare_records(left, right)
    except NotComparable as exc:
        typer.echo(f"Refused: {exc}", err=True)
        raise typer.Exit(2) from exc
    if any(r.get("fake") for r in left):
        typer.echo("FAKE MODEL: these numbers test the code only and are not findings.")
    for r in c.tasks:
        typer.echo(
            f"{r.task_id:24} {r.before:6.0%} -> {r.after:6.0%}  "
            f"({r.trials} per side, new tool called in {r.new_tool_trials})"
        )
    typer.echo(f"success {c.before:.1%} -> {c.after:.1%}")
    typer.echo(
        f"drop {c.drop * 100:.1f} points, 95% interval {c.low * 100:.1f} to {c.high * 100:.1f} "
        f"(bootstrap over {len(c.tasks)} tasks)"
    )
    typer.echo(
        f"failed after: {c.failed_after}, of which called a new tool (one not shown before): "
        f"{c.failed_after_with_new_tool}"
    )
    typer.echo(f"infrastructure errors, not counted: {c.infrastructure_errors}")


@app.command()
def reproduce() -> None:
    """Recompute the published results from the raw trials and check them. No model needed."""
    lines = reproduce_results()
    study = ""
    for line in lines:
        if line.study != study:
            study = line.study
            typer.echo(f"\n{study}")
        mark = "same" if line.same else f"DIFFERENT, published: {line.published}"
        typer.echo(f"  {line.what:30} {line.found}  [{mark}]")
    wrong = sum(not line.same for line in lines)
    if wrong:
        typer.echo(f"\n{wrong} of {len(lines)} values differ from the published ones.", err=True)
        raise typer.Exit(1)
    typer.echo(f"\nAll {len(lines)} values match the published ones.")


if __name__ == "__main__":
    app()
