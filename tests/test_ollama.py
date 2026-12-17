import pytest

from workbench.models.base import ContextOverflow, FormatError
from workbench.models.ollama import OllamaSettings, parse_reply, to_ollama_messages, to_ollama_tools
from workbench.snapshot import ToolDef

S = OllamaSettings(model="m", num_ctx=8192, temperature=0.7, max_reply_tokens=1024)


def test_tools_use_visible_names():
    t = ToolDef(
        server="s",
        name="orig",
        visible_name="s_orig",
        description="d",
        input_schema={"type": "object"},
    )
    (out,) = to_ollama_tools([t])
    assert out["function"] == {
        "name": "s_orig",
        "description": "d",
        "parameters": {"type": "object"},
    }


def test_messages_carry_tool_calls_and_tool_names():
    msgs = to_ollama_messages(
        [
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [{"name": "a", "arguments": {"x": 1}}],
            },
            {"role": "tool", "tool_name": "a", "content": "3"},
        ]
    )
    assert msgs[0]["tool_calls"] == [{"function": {"name": "a", "arguments": {"x": 1}}}]
    assert msgs[1]["tool_name"] == "a"


def test_parse_reply_reads_calls_and_token_counts():
    body = {
        "message": {
            "content": "",
            "tool_calls": [{"function": {"name": "a", "arguments": '{"x": 1}'}}],
        },
        "prompt_eval_count": 900,
        "eval_count": 20,
    }
    r = parse_reply(body, S)
    assert r.tool_calls[0].arguments == {"x": 1}
    assert (r.prompt_tokens, r.output_tokens) == (900, 20)
    assert r.raw is body


def test_bad_arguments_are_a_format_error():
    body = {"message": {"tool_calls": [{"function": {"name": "a", "arguments": "{oops"}}]}}
    with pytest.raises(FormatError):
        parse_reply(body, S)


def test_prompt_near_the_limit_stops_the_run():
    with pytest.raises(ContextOverflow, match="num_ctx=8192"):
        parse_reply({"message": {"content": "hi"}, "prompt_eval_count": 7500}, S)


def test_settings_require_context_and_temperature():
    with pytest.raises(ValueError):
        OllamaSettings(model="m", temperature=0.5)
    with pytest.raises(ValueError):
        OllamaSettings(model="m", num_ctx=4096)
