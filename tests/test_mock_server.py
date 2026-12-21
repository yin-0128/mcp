import json

import pytest
from mcp import Client

from mock_servers.issues import SAMPLE_DATA, MockState, build_server


@pytest.mark.anyio
async def test_tools_change_state_and_reset_per_trial():
    state = MockState(SAMPLE_DATA)
    async with Client(build_server(state)) as c:
        r = await c.call_tool("create_issue", {"title": "New", "labels": ["bug"]})
        assert not r.is_error
        r = await c.call_tool("add_comment", {"issue_id": 1, "text": "hi"})
        assert not r.is_error
        r = await c.call_tool("search_issues", {"query": "login"})
        assert "Login times out" in r.content[0].text
    assert state.data["issues"]["4"]["title"] == "New"
    assert state.data["issues"]["1"]["comments"] == ["hi"]
    # The shared sample data must be untouched, so the next trial starts clean.
    assert SAMPLE_DATA["issues"]["1"]["comments"] == []
    assert "4" not in SAMPLE_DATA["issues"]


@pytest.mark.anyio
async def test_expected_errors_are_not_internal_errors():
    state = MockState(SAMPLE_DATA)
    async with Client(build_server(state)) as c:
        r = await c.call_tool("get_issue", {"issue_id": 99})
        assert r.is_error and "not found" in r.content[0].text
        r = await c.call_tool("get_issue", {"issue_id": "abc"})
        assert r.is_error
    assert state.internal_errors == []


@pytest.mark.anyio
async def test_a_crash_in_the_mock_is_recorded():
    state = MockState(SAMPLE_DATA)
    del state.data["next_id"]  # simulate a bug in the mock's data
    async with Client(build_server(state)) as c:
        r = await c.call_tool("create_issue", {"title": "x"})
    assert r.is_error
    assert state.internal_errors and "create_issue" in state.internal_errors[0]


@pytest.mark.anyio
async def test_search_ranks_by_matching_words_and_says_when_nothing_matches():
    async with Client(build_server(MockState(SAMPLE_DATA))) as c:

        async def search(query):
            r = await c.call_tool("search_issues", {"query": query})
            return [i["id"] for i in json.loads(r.content[0].text)["issues"]]

        assert await search("login timeout") == [1]
        assert (await search("dark export mode"))[0] == 2  # two words beat one
        assert await search("zebra") == []  # an explicit empty list, not blank text
