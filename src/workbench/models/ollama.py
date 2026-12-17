"""Ollama client over its REST API, using only the standard library.

Context length is always sent explicitly: Ollama's default is small and it truncates
silently. Every reply's real prompt token count is checked against the limit.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

import anyio
from pydantic import BaseModel, Field

from workbench.models.base import (
    ContextOverflow,
    FormatError,
    ModelReply,
    ModelUnavailable,
    ToolCall,
)
from workbench.snapshot import ToolDef


class OllamaSettings(BaseModel):
    model: str
    num_ctx: int = Field(gt=0)  # required: never rely on the runtime default
    temperature: float = Field(ge=0)  # required: an experiment choice, so no default here
    max_reply_tokens: int = Field(default=1024, gt=0)
    think: bool = False
    host: str = "http://localhost:11434"
    timeout_s: float = 600


def to_ollama_tools(tools: list[ToolDef]) -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": t.visible_name,
                "description": t.description,
                "parameters": t.input_schema,
            },
        }
        for t in tools
    ]


def to_ollama_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for m in messages:
        msg: dict[str, Any] = {"role": m["role"], "content": m.get("content", "")}
        if m.get("tool_calls"):
            msg["tool_calls"] = [
                {"function": {"name": c["name"], "arguments": c["arguments"]}}
                for c in m["tool_calls"]
            ]
        if m["role"] == "tool":
            msg["tool_name"] = m["tool_name"]
        out.append(msg)
    return out


def parse_reply(body: dict[str, Any], settings: OllamaSettings) -> ModelReply:
    message = body.get("message") or {}
    calls = []
    for raw_call in message.get("tool_calls") or []:
        fn = raw_call.get("function") or {}
        args = fn.get("arguments")
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError as exc:
                raise FormatError(f"tool arguments are not JSON: {args!r}", raw=body) from exc
        if not isinstance(fn.get("name"), str) or not isinstance(args, dict):
            raise FormatError(f"malformed tool call: {raw_call!r}", raw=body)
        calls.append(ToolCall(name=fn["name"], arguments=args))

    prompt_tokens = body.get("prompt_eval_count")
    if prompt_tokens is not None and prompt_tokens + settings.max_reply_tokens > settings.num_ctx:
        raise ContextOverflow(
            f"Prompt used {prompt_tokens} tokens; with {settings.max_reply_tokens} reserved for "
            f"the reply that exceeds num_ctx={settings.num_ctx}. Raise num_ctx or show fewer tools."
        )
    return ModelReply(
        text=message.get("content") or "",
        tool_calls=calls,
        raw=body,
        prompt_tokens=prompt_tokens,
        output_tokens=body.get("eval_count"),
    )


class OllamaClient:
    is_fake = False

    def __init__(self, settings: OllamaSettings) -> None:
        self.settings = settings

    def _request(self, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        url = self.settings.host.rstrip("/") + path
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.settings.timeout_s) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            # Ollama answers 500 when it cannot parse the model's tool-call output.
            if "tool call" in detail.lower() and "pars" in detail.lower():
                raise FormatError(detail, raw=detail) from exc
            raise ModelUnavailable(f"HTTP {exc.code} from {path}: {detail[:300]}") from exc
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            raise ModelUnavailable(f"{path}: {exc}") from exc

    async def describe(self) -> dict[str, Any]:
        tags = await anyio.to_thread.run_sync(self._request, "/api/tags")
        digest = next(
            (
                m.get("digest")
                for m in tags.get("models", [])
                if m.get("name") == self.settings.model
            ),
            None,
        )
        if digest is None:
            raise ModelUnavailable(f"Model {self.settings.model!r} is not installed in Ollama")
        version = await anyio.to_thread.run_sync(self._request, "/api/version")
        loaded = await anyio.to_thread.run_sync(self._request, "/api/ps")
        others = [
            m.get("name") for m in loaded.get("models", []) if m.get("name") != self.settings.model
        ]
        return {
            "model": self.settings.model,
            "model_digest": digest,
            "settings": self.settings.model_dump(exclude={"host", "timeout_s"})
            | {"runtime": f"ollama {version.get('version')}"},
            # Another loaded model shares the GPU and distorts timing; record it.
            "other_models_loaded": others,
        }

    async def chat(
        self, messages: list[dict[str, Any]], tools: list[ToolDef], seed: int
    ) -> ModelReply:
        s = self.settings
        payload = {
            "model": s.model,
            "messages": to_ollama_messages(messages),
            "tools": to_ollama_tools(tools),
            "stream": False,
            "think": s.think,
            "options": {
                "num_ctx": s.num_ctx,
                "temperature": s.temperature,
                "seed": seed,
                "num_predict": s.max_reply_tokens,
            },
        }
        body = await anyio.to_thread.run_sync(self._request, "/api/chat", payload)
        return parse_reply(body, s)
