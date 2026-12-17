import pytest

from mock_servers.issues import SAMPLE_DATA
from workbench.runner import take_snapshot
from workbench.snapshot import ServerInfo, ToolDef, make_snapshot

INFO = ServerInfo(name="s", source="x", version="1", licence="MIT")


def tool(name, desc="d"):
    return ToolDef(server="s", name=name, visible_name=name, description=desc, input_schema={})


def test_hash_ignores_order_and_capture_date():
    a = make_snapshot([INFO], [tool("a"), tool("b")])
    dated = INFO.model_copy(update={"captured_on": "2030-01-01"})
    b = make_snapshot([dated], [tool("b"), tool("a")])
    assert a.id == b.id


def test_hash_changes_when_a_description_changes():
    a = make_snapshot([INFO], [tool("a"), tool("b")])
    b = make_snapshot([INFO], [tool("a"), tool("b", desc="other")])
    assert a.id != b.id


@pytest.mark.anyio
async def test_mock_server_snapshot_is_stable():
    first = await take_snapshot("issues", SAMPLE_DATA)
    second = await take_snapshot("issues", SAMPLE_DATA)
    assert first.id == second.id
    assert [t.name for t in first.tools] == [
        "add_comment",
        "create_issue",
        "get_issue",
        "search_issues",
    ]
