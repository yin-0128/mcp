"""Refuse a toolset that will not fit before spending any model time on it.

Ollama has no tokenizer endpoint, so this is an estimate. It assumes 3 characters per token,
which overestimates for English prose (closer to 4) and is about right for dense JSON
schemas. Erring high means a borderline toolset is refused rather than silently truncated.
The real count is checked again on every reply (see `models.ollama.parse_reply`).
"""

from __future__ import annotations

import math

from workbench.models.ollama import to_ollama_tools
from workbench.snapshot import ToolDef, canonical_json

CHARS_PER_TOKEN = 3.0
# Chat template, role markers and tool-format wrapping added by the runtime.
TEMPLATE_OVERHEAD_TOKENS = 300


class ToolsetTooLarge(ValueError):
    pass


def estimate_tokens(tools: list[ToolDef], system: str, prompt: str) -> int:
    chars = len(canonical_json(to_ollama_tools(tools))) + len(system) + len(prompt)
    return math.ceil(chars / CHARS_PER_TOKEN) + TEMPLATE_OVERHEAD_TOKENS


def check_fit(
    tools: list[ToolDef], system: str, prompt: str, num_ctx: int, reply_tokens: int, steps: int
) -> int:
    """Return the estimate, or raise if tools + task + room for the conversation do not fit.

    Each step adds a reply and a tool result, so room for `steps` replies is reserved.
    """
    estimate = estimate_tokens(tools, system, prompt)
    needed = estimate + reply_tokens * steps
    if needed > num_ctx:
        raise ToolsetTooLarge(
            f"Toolset does not fit: about {estimate} tokens for {len(tools)} tools and the task, "
            f"plus {reply_tokens} x {steps} steps reserved for the conversation = {needed}, "
            f"but num_ctx is {num_ctx}. Show fewer tools, raise num_ctx, or lower the step limit."
        )
    return estimate
