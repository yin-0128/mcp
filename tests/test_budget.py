import pytest

from workbench.budget import ToolsetTooLarge, check_fit, estimate_tokens
from workbench.snapshot import ToolDef


def tools(n, desc_len=2000):
    return [
        ToolDef(
            server="s",
            name=f"t{i}",
            visible_name=f"t{i}",
            description="x" * desc_len,
            input_schema={"type": "object", "properties": {}},
        )
        for i in range(n)
    ]


def test_small_toolset_fits():
    assert check_fit(tools(4, 200), "sys", "task", num_ctx=16384, reply_tokens=1024, steps=8) > 0


def test_oversized_toolset_is_refused_with_a_clear_message():
    with pytest.raises(ToolsetTooLarge) as exc:
        check_fit(tools(40), "sys", "task", num_ctx=16384, reply_tokens=1024, steps=8)
    msg = str(exc.value)
    assert "40 tools" in msg and "num_ctx is 16384" in msg and "Show fewer tools" in msg


def test_estimate_grows_with_tools():
    assert estimate_tokens(tools(10), "", "") > estimate_tokens(tools(5), "", "")
