"""The Obsidian/filesystem mock serves the copied definitions exactly and follows its rules."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from mcp import Client

from mock_servers.common import MockState
from mock_servers.obsidian_filesystem import SAMPLE_DATA, VOLATILE, build_server
from workbench.checks import check_state
from workbench.runner import take_snapshot
from workbench.tasks import StateCheck

ROOT = Path(__file__).resolve().parent.parent
TOOLSET = json.loads((ROOT / "toolsets" / "obsidian-filesystem.json").read_text(encoding="utf-8"))
PLAN = "Projects/Website redesign.md"


async def call(state, name, args):
    async with Client(build_server(state)) as client:
        result = await client.call_tool(name, args)
    text = result.content[0].text
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        value = text
    return value, bool(result.is_error)


def fresh():
    return MockState(SAMPLE_DATA)


def vault(s):
    return s.data["obsidian"]["files"]


def disk(s):
    return s.data["filesystem"]["files"]


@pytest.mark.anyio
async def test_mock_serves_the_copied_definitions_exactly():
    snapshot = await take_snapshot("obsidian-filesystem", SAMPLE_DATA)
    assert snapshot.id == TOOLSET["id"]
    assert len(snapshot.tools) == 31


# ---------------------------------------------------------------- Obsidian


@pytest.mark.anyio
async def test_obsidian_listing_reading_and_search():
    s = fresh()
    root, _ = await call(s, "obsidian_list_files_in_vault", {})
    assert root == ["Daily/", "Meetings/", "Projects/", "Reading list.md"]
    inside, _ = await call(s, "obsidian_list_files_in_dir", {"dirpath": "Daily"})
    assert inside == ["2026-12-16.md", "2026-12-17.md"]
    hits, _ = await call(s, "obsidian_simple_search", {"query": "checkout"})
    assert [h["filename"] for h in hits] == ["Daily/2026-12-17.md", PLAN]
    tagged, _ = await call(s, "obsidian_search_by_tag", {"tag": "decision"})
    assert tagged == ["Meetings/2026-12-15 Design review.md"]
    fm, _ = await call(s, "obsidian_get_frontmatter", {"filepath": PLAN})
    assert fm == {"status": "active", "tags": ["project", "web"]}
    today, _ = await call(s, "obsidian_get_periodic_note", {"period": "daily"})
    assert "Reviewed checkout fix" in today
    recent, _ = await call(s, "obsidian_get_recent_changes", {"limit": 2})
    assert [r["filename"] for r in recent] == ["Daily/2026-12-17.md", "Daily/2026-12-16.md"]
    found, err = await call(
        s, "obsidian_complex_search", {"query": {"in": ["project", {"var": "tags"}]}}
    )
    assert not err and [f["filename"] for f in found] == [PLAN]


@pytest.mark.anyio
async def test_obsidian_patch_heading_block_and_frontmatter():
    s = fresh()
    _, err = await call(
        s,
        "obsidian_patch_content",
        {
            "filepath": PLAN,
            "operation": "append",
            "target_type": "heading",
            "target": "Tasks",
            "content": "- [ ] Write copy",
        },
    )
    assert not err
    assert "- [x] Pick colour palette\n- [ ] Write copy\n\n## Notes" in vault(s)[PLAN]
    await call(
        s,
        "obsidian_patch_content",
        {
            "filepath": PLAN,
            "operation": "replace",
            "target_type": "block",
            "target": "task-sitemap",
            "content": "- [x] Draft sitemap",
        },
    )
    assert "- [x] Draft sitemap ^task-sitemap" in vault(s)[PLAN]
    await call(
        s,
        "obsidian_patch_content",
        {
            "filepath": PLAN,
            "operation": "replace",
            "target_type": "frontmatter",
            "target": "status",
            "content": "done",
        },
    )
    assert vault(s)[PLAN].startswith("---\nstatus: done\n")
    _, err = await call(
        s,
        "obsidian_patch_content",
        {
            "filepath": PLAN,
            "operation": "append",
            "target_type": "heading",
            "target": "Nope",
            "content": "x",
        },
    )
    assert err


@pytest.mark.anyio
async def test_obsidian_writes_and_delete_confirmation():
    s = fresh()
    await call(
        s, "obsidian_append_content", {"filepath": "Reading list.md", "content": "- Refactoring\n"}
    )
    assert vault(s)["Reading list.md"].endswith("Applications\n- Refactoring\n")
    await call(s, "obsidian_put_content", {"filepath": "Ideas.md", "content": "# Ideas\n"})
    assert vault(s)["Ideas.md"] == "# Ideas\n"
    _, err = await call(s, "obsidian_delete_file", {"filepath": "Ideas.md", "confirm": False})
    assert err and "Ideas.md" in vault(s)
    _, err = await call(s, "obsidian_delete_file", {"filepath": "Ideas.md", "confirm": True})
    assert not err and "Ideas.md" not in vault(s)


@pytest.mark.anyio
async def test_vault_paths_ignore_case_but_new_names_are_kept():
    s = fresh()
    before = set(vault(s))
    text = {"content": "- Refactoring\n"}
    await call(s, "obsidian_append_content", {"filepath": "reading LIST.md", **text})
    assert set(vault(s)) == before and vault(s)["Reading list.md"].endswith("- Refactoring\n")
    value, err = await call(s, "obsidian_get_file_contents", {"filepath": PLAN.upper()})
    assert not err and value == vault(s)[PLAN]
    upper, _ = await call(s, "obsidian_list_files_in_dir", {"dirpath": "MEETINGS"})
    assert upper == (await call(s, "obsidian_list_files_in_dir", {"dirpath": "Meetings"}))[0]
    await call(s, "obsidian_put_content", {"filepath": "projects/New Plan.md", **text})
    assert set(vault(s)) == before | {"Projects/New Plan.md"}
    # The disk stays case-sensitive: it is a Linux-style /workspace.
    path = next(iter(disk(s)))
    assert (await call(s, "read_text_file", {"path": path.upper()}))[1]


# ---------------------------------------------------------------- filesystem


@pytest.mark.anyio
async def test_filesystem_reads_and_listings():
    s = fresh()
    text, _ = await call(s, "read_text_file", {"path": "web-app/notes/todo.md", "head": 1})
    assert text == "# TODO"
    listing, _ = await call(s, "list_directory", {"path": "/workspace/web-app"})
    assert listing == "[FILE] README.md\n[DIR] docs\n[DIR] notes\n[DIR] src"
    found, _ = await call(s, "search_files", {"path": "/workspace", "pattern": "**/*.md"})
    assert found.split("\n") == [
        "/workspace/meeting-notes/2026-12-15-design-review.md",
        "/workspace/web-app/README.md",
        "/workspace/web-app/docs/setup.md",
        "/workspace/web-app/notes/todo.md",
    ]
    tree, _ = await call(s, "directory_tree", {"path": "/workspace", "depth": 1})
    assert {e["name"] for e in tree} == {"archive", "meeting-notes", "web-app"}
    assert all("children" not in e for e in tree)
    allowed, _ = await call(s, "list_allowed_directories", {})
    assert allowed == "Allowed directories:\n/workspace"


@pytest.mark.anyio
async def test_filesystem_writes_edits_and_moves():
    s = fresh()
    _, err = await call(
        s,
        "edit_file",
        {
            "path": "/workspace/web-app/notes/todo.md",
            "edits": [{"oldText": "- [ ] Draft sitemap", "newText": "- [x] Draft sitemap"}],
        },
    )
    assert not err and "- [x] Draft sitemap" in disk(s)["/workspace/web-app/notes/todo.md"]
    diff, _ = await call(
        s,
        "edit_file",
        {
            "path": "/workspace/web-app/README.md",
            "dryRun": True,
            "edits": [{"oldText": "shop", "newText": "store"}],
        },
    )
    assert "+The Northwind store front end." in diff
    assert "shop" in disk(s)["/workspace/web-app/README.md"]
    await call(s, "create_directory", {"path": "/workspace/web-app/docs/api/v2"})
    assert "/workspace/web-app/docs/api/v2" in s.data["filesystem"]["dirs"]
    await call(
        s,
        "move_file",
        {"source": "/workspace/web-app/notes", "destination": "/workspace/archive/notes"},
    )
    assert "/workspace/archive/notes/todo.md" in disk(s)
    assert "/workspace/web-app/notes" not in s.data["filesystem"]["dirs"]


@pytest.mark.anyio
async def test_filesystem_errors_set_is_error_and_change_nothing():
    s = fresh()
    for name, args in [
        ("read_text_file", {"path": "/etc/passwd"}),
        ("read_text_file", {"path": "/workspace/../etc/passwd"}),
        ("read_text_file", {"path": "/workspace/missing.md"}),
        ("write_file", {"path": "/workspace/nope/a.md", "content": "x"}),
        (
            "copy_file",
            {
                "source": "/workspace/web-app/README.md",
                "destination": "/workspace/web-app/docs/setup.md",
            },
        ),
        (
            "edit_file",
            {
                "path": "/workspace/web-app/README.md",
                "edits": [
                    {"oldText": "shop", "newText": "store"},
                    {"oldText": "no such text", "newText": "x"},
                ],
            },
        ),
        ("move_file", {"source": "/workspace/web-app", "destination": "/workspace/web-app/x"}),
    ]:
        _, err = await call(s, name, args)
        assert err, (name, args)
    assert s.data == SAMPLE_DATA and not s.internal_errors


@pytest.mark.anyio
async def test_writes_touch_mtimes_which_checks_ignore_but_the_wrong_store_still_fails():
    s = fresh()
    await call(s, "obsidian_append_content", {"filepath": "Reading list.md", "content": "- X\n"})
    checks = [StateCheck(path="obsidian.files.Reading list.md", op="contains", value="- X")]
    assert s.data["obsidian"]["mtimes"]["Reading list.md"] == SAMPLE_DATA["now"]
    assert check_state(SAMPLE_DATA, s.data, checks, VOLATILE) == (True, [])
    assert not check_state(SAMPLE_DATA, s.data, checks)[0]  # without VOLATILE, mtime counts

    wrong = fresh()
    await call(wrong, "append_file", {"path": "/workspace/reading-list.md", "content": "- X\n"})
    ok, failures = check_state(SAMPLE_DATA, wrong.data, checks, VOLATILE)
    assert not ok and any("unexpected change at filesystem.files" in f for f in failures)
