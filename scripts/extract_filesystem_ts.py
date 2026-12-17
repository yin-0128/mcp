"""Rebuild the reference filesystem server's tool definitions from its TypeScript source.

The server declares arguments with zod and renders them to JSON Schema when it runs. We do
not run it. This script reads `server.ts` as text and converts the small zod subset it
uses, following the rendering its own tests pin (`__tests__/server-tools.test.ts`): input
mode (fields with a default are not required, no additionalProperties), `.int()` adds
`maximum: Number.MAX_SAFE_INTEGER`, `$schema` is draft 2020-12.

One uncertainty: `.int().positive()` (only `directory_tree.depth`) is rendered as
`exclusiveMinimum: 0` plus the safe-integer maximum; the test pins only `exclusiveMinimum`.

Usage: python -I scripts/extract_filesystem_ts.py path/to/server.ts > out.json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

MAX_SAFE_INTEGER = 9007199254740991
DIALECT = "https://json-schema.org/draft/2020-12/schema"
STRING = re.compile(r'"((?:[^"\\]|\\.)*)"')


def ts_concat(expr: str) -> str:
    """Join a `"a" + "b"` expression of double-quoted literals; refuse anything else."""
    rest = STRING.sub("", expr)
    if rest.strip(" \n\t+,()"):
        raise SystemExit(f"Not a plain string expression: {expr!r}")
    return "".join(json.loads(f'"{m}"') for m in STRING.findall(expr))


def call_args(text: str, start: int) -> tuple[str, int]:
    """Given text[start] == '(', return the inside of the balanced parentheses and the end."""
    depth = 0
    in_str = False
    i = start
    while i < len(text):
        c = text[i]
        if in_str:
            if c == "\\":
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return text[start + 1 : i], i + 1
        i += 1
    raise SystemExit("Unbalanced parentheses")


def chain(expr: str) -> list[tuple[str, str]]:
    """Split `z.string().min(1).describe("x")` into [("string",""),("min","1"),...]."""
    expr = expr.strip()
    if not re.match(r"z\s*\.", expr):
        raise SystemExit(f"Unsupported field expression: {expr[:60]!r}")
    out = []
    i = 1
    while i < len(expr):
        m = re.compile(r"\s*\.(\w+)").match(expr, i)
        if not m:
            if expr[i:].strip(" \n,"):
                raise SystemExit(f"Cannot parse: {expr[i:][:60]!r}")
            break
        args, i = call_args(expr, m.end())
        out.append((m.group(1), args.strip()))
    return out


def field_schema(expr: str, objects: dict[str, Any], path_rule: str) -> tuple[dict, bool]:
    """Return (schema, required) for one zod field expression."""
    expr = expr.strip()
    m = re.match(r"pathArg\(", expr)
    if m:
        args, _ = call_args(expr, m.end() - 1)
        return {"type": "string", "description": f"{ts_concat(args)}. {path_rule}"}, True
    s: dict[str, Any] = {}
    required = True
    for name, args in chain(expr):
        if name == "string":
            s["type"] = "string"
        elif name == "number":
            s["type"] = "number"
        elif name == "boolean":
            s["type"] = "boolean"
        elif name == "int":
            s["type"] = "integer"
            s["minimum"] = -MAX_SAFE_INTEGER
            s["maximum"] = MAX_SAFE_INTEGER
        elif name == "min" and s.get("type") == "array":
            s["minItems"] = int(args)
        elif name == "min":
            s["minimum"] = int(args)
        elif name == "positive":
            s.pop("minimum", None)
            s["exclusiveMinimum"] = 0
        elif name == "enum":
            s["type"] = "string"
            s["enum"] = [json.loads(f'"{v}"') for v in STRING.findall(args)]
        elif name == "array":
            s["type"] = "array"
            if args == "z.string()":
                s["items"] = {"type": "string"}
            elif args in objects:
                s["items"] = objects[args]
            else:
                raise SystemExit(f"Unsupported array item: {args}")
        elif name == "optional":
            required = False
        elif name == "default":
            s["default"] = json.loads(args)
            required = False
        elif name == "describe":
            s["description"] = ts_concat(args)
        else:
            raise SystemExit(f"Unsupported zod method: .{name}()")
    return s, required


def object_schema(body: str, objects: dict[str, Any], path_rule: str) -> dict[str, Any]:
    props: dict[str, Any] = {}
    required: list[str] = []
    parts = re.split(r"^  (\w+): ", body, flags=re.M)
    for name, expr in zip(parts[1::2], parts[2::2], strict=True):
        schema, req = field_schema(expr.rstrip().rstrip(","), objects, path_rule)
        props[name] = schema
        if req:
            required.append(name)
    out: dict[str, Any] = {"type": "object", "properties": props}
    if required:
        out["required"] = required
    return out


def main() -> None:
    src = Path(sys.argv[1]).read_text(encoding="utf-8")
    rule = re.search(r"const PATH_RULE =\s*(.*?);\n", src, re.S)
    path_rule = ts_concat(rule.group(1))

    objects: dict[str, Any] = {}
    for m in re.finditer(r"^const (\w+) = z\.object\(\{\n(.*?)^\}\);", src, re.S | re.M):
        objects[m.group(1)] = object_schema(m.group(2), objects, path_rule)

    tools = []
    for m in re.finditer(
        r'server\.registerTool\(\s*"(\w+)",\s*\{\s*title: "[^"]*",\s*description:(.*?),\s*'
        r"inputSchema: jsonSchema2020\((\w+\.shape|\{\})\)",
        src,
        re.S,
    ):
        name, desc, shape = m.group(1), m.group(2), m.group(3)
        schema = (
            {"type": "object", "properties": {}}
            if shape == "{}"
            else json.loads(json.dumps(objects[shape.removesuffix(".shape")]))
        )
        tools.append(
            {
                "name": name,
                "description": ts_concat(desc),
                "input_schema": {"$schema": DIALECT, **schema},
            }
        )
    sys.stdout.reconfigure(encoding="utf-8")
    json.dump(tools, sys.stdout, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
