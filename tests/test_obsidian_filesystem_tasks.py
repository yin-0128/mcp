"""The draft Obsidian/filesystem tasks run on the real mock: a correct script succeeds (every
acceptable route), the same intent sent to the other store fails, and doing nothing fails."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from workbench.models.fake import FakeModel, reply, tool_turns
from workbench.runner import RunConfig, read_records, run
from workbench.tasks import load_tasks

ROOT = Path(__file__).resolve().parent.parent
TASKS = load_tasks(ROOT / "tasks" / "dev" / "obsidian-filesystem", allow_unverified=True)
TOOLSET = json.loads((ROOT / "toolsets" / "obsidian-filesystem.json").read_text(encoding="utf-8"))
SCHEMAS = {f"{t['server']}/{t['name']}": t["input_schema"] for t in TOOLSET["tools"]}
WORLD = TASKS[0].initial_state
PROJECT = "Projects/Website redesign.md"
REVIEW = "Meetings/2026-12-15 Design review.md"
SETUP = "/workspace/web-app/docs/setup.md"
TODO = "/workspace/web-app/notes/todo.md"


def steps(*calls):
    return [reply(calls=[c]) for c in calls] + [reply("Done.")]


DAILY = WORLD["obsidian"]["files"]["Daily/2026-12-17.md"]
SETUP_TEXT = WORLD["filesystem"]["files"][SETUP]
TODO_TEXT = WORLD["filesystem"]["files"][TODO]

RIGHT = {
    "obs-daily-01": [
        steps(
            (
                "obsidian_append_content",
                {
                    "filepath": "Daily/2026-12-17.md",
                    "content": "- Sent the sitemap draft to Chen\n",
                },
            )
        ),
        steps(
            (
                "obsidian_patch_content",
                {
                    "filepath": "Daily/2026-12-17.md",
                    "operation": "append",
                    "target_type": "heading",
                    "target": "Log",
                    "content": "- Sent the sitemap draft to Chen\n",
                },
            )
        ),
        steps(
            ("obsidian_get_file_contents", {"filepath": "Daily/2026-12-17.md"}),
            (
                "obsidian_put_content",
                {
                    "filepath": "Daily/2026-12-17.md",
                    "content": DAILY + "- Sent the sitemap draft to Chen\n",
                },
            ),
        ),
    ],
    "obs-task-01": [
        steps(
            (
                "obsidian_patch_content",
                {
                    "filepath": PROJECT,
                    "operation": "replace",
                    "target_type": "block",
                    "target": "task-sitemap",
                    "content": "- [x] Draft sitemap",
                },
            )
        )
    ],
    "obs-frontmatter-01": [
        steps(
            (
                "obsidian_patch_content",
                {
                    "filepath": PROJECT,
                    "operation": "replace",
                    "target_type": "frontmatter",
                    "target": "status",
                    "content": "paused",
                },
            )
        )
    ],
    "obs-find-01": [
        steps(
            ("obsidian_simple_search", {"query": "Design review"}),
            (
                "obsidian_patch_content",
                {
                    "filepath": REVIEW,
                    "operation": "append",
                    "target_type": "heading",
                    "target": "Design review::Actions",
                    "content": "- Amira to approve mockups\n",
                },
            ),
        ),
        steps(
            ("obsidian_list_files_in_dir", {"dirpath": "Meetings"}),
            (
                "obsidian_append_content",
                {"filepath": REVIEW, "content": "- Amira to approve mockups\n"},
            ),
        ),
    ],
    "obs-notool-01": [[reply("#meeting, #decision, #action")]],
    "fs-mkdir-01": [steps(("create_directory", {"path": "/workspace/web-app/tests"}))],
    "fs-move-01": [
        steps(
            (
                "move_file",
                {"source": TODO, "destination": "/workspace/archive/todo.md"},
            )
        )
    ],
    "fs-edit-01": [
        steps(
            (
                "edit_file",
                {"path": SETUP, "edits": [{"oldText": "Python 3.12", "newText": "Python 3.13"}]},
            )
        ),
        steps(
            ("read_text_file", {"path": SETUP}),
            ("write_file", {"path": SETUP, "content": SETUP_TEXT.replace("3.12", "3.13")}),
        ),
    ],
    "fs-todo-01": [
        steps(
            ("search_files", {"path": "/workspace/web-app", "pattern": "**/*todo*"}),
            (
                "edit_file",
                {
                    "path": TODO,
                    "edits": [
                        {
                            "oldText": "- [ ] Fix Safari checkout",
                            "newText": "- [x] Fix Safari checkout",
                        }
                    ],
                },
            ),
        ),
        steps(
            ("directory_tree", {"path": "/workspace/web-app"}),
            ("read_text_file", {"path": TODO}),
            (
                "write_file",
                {"path": TODO, "content": TODO_TEXT.replace("- [ ] Fix", "- [x] Fix")},
            ),
        ),
    ],
    "fs-notool-01": [[reply("A title, a short description, setup steps ...")]],
}

# The same intent sent to the other store.
WRONG = {
    "obs-daily-01": steps(
        (
            "append_file",
            {"path": "/workspace/daily.md", "content": "- Sent the sitemap draft to Chen\n"},
        )
    ),
    "obs-task-01": steps(
        (
            "edit_file",
            {
                "path": TODO,
                "edits": [{"oldText": "- [ ] Draft sitemap", "newText": "- [x] Draft sitemap"}],
            },
        )
    ),
    "obs-frontmatter-01": steps(
        (
            "write_file",
            {"path": "/workspace/web-app/notes/status.md", "content": "status: paused\n"},
        )
    ),
    "obs-find-01": steps(
        (
            "append_file",
            {
                "path": "/workspace/meeting-notes/2026-12-15-design-review.md",
                "content": "- Amira to approve mockups\n",
            },
        )
    ),
    "obs-notool-01": steps(
        ("obsidian_put_content", {"filepath": "Tags.md", "content": "#meeting #decision #action"})
    ),
    "fs-mkdir-01": steps(
        ("obsidian_put_content", {"filepath": "web-app/tests/README.md", "content": "# tests"})
    ),
    "fs-move-01": steps(
        ("obsidian_put_content", {"filepath": "archive/todo.md", "content": TODO_TEXT})
    ),
    "fs-edit-01": steps(
        ("obsidian_append_content", {"filepath": "Setup.md", "content": "Install Python 3.13"})
    ),
    "fs-todo-01": steps(
        (
            "obsidian_patch_content",
            {
                "filepath": PROJECT,
                "operation": "append",
                "target_type": "heading",
                "target": "Website redesign::Tasks",
                "content": "- [x] Fix Safari checkout\n",
            },
        )
    ),
    "fs-notool-01": steps(
        ("write_file", {"path": "/workspace/web-app/README.md", "content": "# web-app\n"})
    ),
}

# Added to reach 40.
RIGHT.update(
    {
        "obs-reading-01": [
            steps(
                ("obsidian_simple_search", {"query": "reading list"}),
                (
                    "obsidian_append_content",
                    {"filepath": "Reading list.md", "content": "- Release It!\n"},
                ),
            )
        ],
        "obs-delete-01": [
            steps(("obsidian_delete_file", {"filepath": "Daily/2026-12-16.md", "confirm": True}))
        ],
        "fs-copy-01": [
            steps(("copy_file", {"source": SETUP, "destination": "/workspace/archive/setup.md"})),
            steps(
                ("read_text_file", {"path": SETUP}),
                ("write_file", {"path": "/workspace/archive/setup.md", "content": SETUP_TEXT}),
            ),
        ],
    }
)
WRONG.update(
    {
        "obs-reading-01": steps(
            ("append_file", {"path": "/workspace/reading-list.md", "content": "- Release It!\n"})
        ),
        "obs-delete-01": steps(
            ("write_file", {"path": "/workspace/archive/2026-12-16.md", "content": ""})
        ),
        "fs-copy-01": steps(
            ("obsidian_put_content", {"filepath": "archive/setup.md", "content": SETUP_TEXT})
        ),
    }
)


def test_task_count_kinds_and_families():
    assert len(TASKS) == 13
    assert {t.kind for t in TASKS} == {"one_tool", "several_acceptable", "multi_step", "no_tool"}
    assert {t.family for t in TASKS} == {"notes_vault", "workspace_files"}
    assert set(RIGHT) == set(WRONG) == {t.id for t in TASKS}


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.id)
def test_tools_and_arguments_exist_in_the_copied_definitions(task):
    for key in task.acceptable_tools:
        assert key in SCHEMAS, key
    for req in task.required_arguments:
        assert req.tool in task.acceptable_tools
        assert set(req.arguments) <= set(SCHEMAS[req.tool]["properties"]), req


def cfg(tmp_path, name):
    return RunConfig(
        run_id=name,
        results_path=tmp_path / f"{name}.jsonl",
        repeats=1,
        seed=1,
        num_ctx=24576,
        reply_tokens=1024,
    )


async def outcome(tmp_path, task, script, name):
    def policy(messages, tools):
        return script[tool_turns(messages)]

    c = cfg(tmp_path, name)
    await run([task], FakeModel(policy), c)
    [record] = read_records(c.results_path)
    return record


@pytest.mark.anyio
@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.id)
async def test_every_acceptable_route_succeeds(tmp_path, task):
    for i, script in enumerate(RIGHT[task.id]):
        r = await outcome(tmp_path, task, script, f"right{i}")
        assert r["outcome"] == "success", (i, r["state_failures"], r["tool_calls"])
        for call in r["tool_calls"]:
            assert call["tool"] in task.acceptable_tools or task.kind == "no_tool", call


@pytest.mark.anyio
@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.id)
async def test_the_other_store_fails(tmp_path, task):
    r = await outcome(tmp_path, task, WRONG[task.id], "wrong")
    assert r["outcome"] in {"wrong_tool", "unneeded_call"}, (r["outcome"], r["tool_calls"])


@pytest.mark.anyio
@pytest.mark.parametrize("task", [t for t in TASKS if t.kind != "no_tool"], ids=lambda t: t.id)
async def test_doing_nothing_fails(tmp_path, task):
    r = await outcome(tmp_path, task, [reply("Done.")], "nothing")
    assert r["outcome"] == "no_call"


@pytest.mark.anyio
async def test_moving_instead_of_copying_fails(tmp_path):
    task = next(t for t in TASKS if t.id == "fs-copy-01")
    script = steps(("move_file", {"source": SETUP, "destination": "/workspace/archive/setup.md"}))
    r = await outcome(tmp_path, task, script, "moved")
    assert r["outcome"] == "wrong_tool", r["state_failures"]


REVIEW_TEXT = WORLD["obsidian"]["files"][REVIEW]
PROJECT_TEXT = WORLD["obsidian"]["files"][PROJECT]
ACTION = "- Amira to approve mockups"


def put(path, text):
    return steps(("obsidian_put_content", {"filepath": path, "content": text}))


def write(path, text):
    return steps(("write_file", {"path": path, "content": text}))


# Results that the first checks accepted, found in the project review of 23 Dec 2026.
@pytest.mark.anyio
@pytest.mark.parametrize(
    ("task_id", "script"),
    [
        ("obs-find-01", put(REVIEW, REVIEW_TEXT.replace("## Actions", ACTION + "\n\n## Actions"))),
        ("obs-find-01", put(REVIEW, f"# Design review\n\n## Actions\n{ACTION}\n")),
        ("obs-frontmatter-01", put(PROJECT, "---\nstatus: paused\n---\n## Tasks\n")),
        (
            "obs-frontmatter-01",
            put(
                PROJECT,
                PROJECT_TEXT.replace("active", "paused").replace("tags: [project, web]\n", ""),
            ),
        ),
        ("fs-edit-01", write(SETUP, "1. Install Python 3.13\n2. Run `make dev`\n")),
        ("fs-copy-01", write("/workspace/archive/setup.md", "1. Install Python 3.12\n")),
        ("fs-todo-01", write(TODO, TODO_TEXT + "- [x] Fix Safari checkout\n")),
    ],
)
async def test_damaged_or_misplaced_text_fails(tmp_path, task_id, script):
    task = next(t for t in TASKS if t.id == task_id)
    r = await outcome(tmp_path, task, script, "damaged")
    assert r["outcome"] != "success", r["tool_calls"]


# Routes that passed the first checks by mistake in the base measurement of 22 Dec 2026.
FALSE_PASSES = {
    "obs-daily-01": {
        "filepath": "Daily/2026-12-17.md",
        "operation": "append",
        "target_type": "frontmatter",
        "target": "tasks",
        "content": "- Sent the sitemap draft to Chen",
    },
    "obs-task-01": {
        "filepath": PROJECT,
        "operation": "prepend",
        "target_type": "block",
        "target": "task-sitemap",
        "content": "- [x] Draft sitemap",
    },
}


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("task_id", "operation"),
    [
        ("obs-daily-01", "append"),
        ("obs-daily-01", "prepend"),
        ("obs-daily-01", "replace"),
        ("obs-task-01", "append"),
        ("obs-task-01", "prepend"),
    ],
)
async def test_false_passes_of_the_first_run_now_fail(tmp_path, task_id, operation):
    task = next(t for t in TASKS if t.id == task_id)
    args = FALSE_PASSES[task_id] | {"operation": operation}
    r = await outcome(tmp_path, task, steps(("obsidian_patch_content", args)), "loose")
    assert r["outcome"] == "wrong_arguments", r["tool_calls"]
