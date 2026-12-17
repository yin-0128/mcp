"""Extract or rebuild real MCP tool definitions from Python source, without running it.

Some real servers (FastMCP-based) generate their schemas at run time from function
signatures. Our rules forbid running third-party code, so this script reads the file
with `ast`, evaluates only the annotation expressions, and only against a whitelist of
names that we supply (pydantic's Field, plain types, and constants resolved from the
same file). Anything else stops the script.

The result is a reconstruction: description = the cleaned docstring, schema = pydantic's
validation schema for the parameters, `ctx` removed, titles removed. It may differ in
small details from what the live server sends; each output says so.

Usage:
  python -I scripts/extract_definitions.py SOURCE.py --tools a,b,c --prefix jira_ \
      --const NAME=PYTHON_LITERAL ... --nullable-collapse > out.json
"""

from __future__ import annotations

import argparse
import ast
import inspect
import json
import sys
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import AliasChoices, Field, create_model

SAFE_NODES = (
    ast.Expression,
    ast.Name,
    ast.Load,
    ast.Constant,
    ast.Call,
    ast.keyword,
    ast.Subscript,
    ast.Tuple,
    ast.List,
    ast.BinOp,
    ast.BitOr,
    ast.Add,
    ast.Attribute,
    ast.JoinedStr,
    ast.FormattedValue,
    ast.IfExp,
    ast.Set,
    ast.UnaryOp,
    ast.Not,
    ast.Dict,
)


def body_format(markdown: str, subject: str, *, brief: bool = False) -> str:
    # mcp-atlassian helper; with markup translation on (the default) it returns markdown.
    return markdown


BASE_NAMES: dict[str, Any] = {
    "Annotated": Annotated,
    "Any": Any,
    "Literal": Literal,
    "Field": Field,
    "AliasChoices": AliasChoices,
    "str": str,
    "int": int,
    "float": float,
    "bool": bool,
    "list": list,
    "dict": dict,
    "None": None,
    "sorted": sorted,
    "_body_format": body_format,
    "get_regex_env": lambda _name, default: default,
}


def check_safe(node: ast.AST) -> None:
    for n in ast.walk(node):
        if not isinstance(n, SAFE_NODES):
            raise SystemExit(f"Refused: unexpected syntax {type(n).__name__}: {ast.unparse(node)}")
        if isinstance(n, ast.Attribute) and n.attr != "join":
            raise SystemExit(f"Refused: attribute access {ast.unparse(n)}")


def safe_eval(node: ast.AST, names: dict[str, Any]) -> Any:
    check_safe(node)
    expr = ast.Expression(body=node)
    return eval(compile(expr, "<ast>", "eval"), {"__builtins__": {}}, names)


def module_constants(tree: ast.Module, names: dict[str, Any]) -> None:
    """Resolve simple module-level constants, in file order; skip what cannot be resolved."""
    for stmt in tree.body:
        targets: list[str] = []
        value = None
        if isinstance(stmt, ast.Assign) and all(isinstance(t, ast.Name) for t in stmt.targets):
            targets = [t.id for t in stmt.targets]  # type: ignore[attr-defined]
            value = stmt.value
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.value:
            targets, value = [stmt.target.id], stmt.value
        if not targets or targets[0] in names:
            continue
        try:
            resolved = safe_eval(value, names)
        except (SystemExit, Exception):  # unresolvable constants are skipped
            continue
        for t in targets:
            names[t] = resolved


def strip_titles(schema: Any) -> Any:
    if isinstance(schema, dict):
        out = {}
        for k, v in schema.items():
            if k == "title" and isinstance(v, str):
                continue
            if k == "properties" and isinstance(v, dict):
                out[k] = {p: strip_titles(s) for p, s in v.items()}
            else:
                out[k] = strip_titles(v)
        return out
    if isinstance(schema, list):
        return [strip_titles(s) for s in schema]
    return schema


def collapse_nullable(schema: dict[str, Any]) -> dict[str, Any]:
    """Same rule as mcp-atlassian's _sanitize_schema_for_compatibility (top level only)."""

    def resolve(d: dict[str, Any]) -> dict[str, Any] | None:
        any_of = d.get("anyOf")
        if not isinstance(any_of, list):
            return None
        non_null = [v for v in any_of if v != {"type": "null"}]
        if {"type": "null"} not in any_of or len(non_null) != 1:
            return None
        cand = non_null[0]
        nested = resolve(cand)
        res = nested if nested is not None else cand
        if "type" not in res:
            return None
        return {k: v for k, v in res.items() if k != "anyOf"}

    for prop in schema.get("properties", {}).values():
        r = resolve(prop)
        if r is None:
            continue
        prop.pop("anyOf")
        for k, v in r.items():
            if k in {"default", "description"} and k in prop:
                continue
            prop[k] = v
    return schema


def tool_def(fn: ast.AsyncFunctionDef | ast.FunctionDef, names: dict[str, Any]) -> dict[str, Any]:
    args = fn.args.args
    defaults = [None] * (len(args) - len(fn.args.defaults)) + list(fn.args.defaults)
    fields: dict[str, Any] = {}
    for arg, default in zip(args, defaults, strict=True):
        if arg.arg in {"ctx", "self"} or arg.annotation is None:
            continue
        if isinstance(arg.annotation, ast.Name) and arg.annotation.id == "Context":
            continue
        annotation = safe_eval(arg.annotation, names)
        value = ... if default is None else safe_eval(default, names)
        fields[arg.arg] = (annotation, value)
    model = create_model(f"{fn.name}Arguments", **fields)
    schema = strip_titles(model.model_json_schema())
    return {
        "name": fn.name,
        "description": inspect.cleandoc(ast.get_docstring(fn, clean=False) or ""),
        "input_schema": schema,
    }


def mcpserver_defs(
    funcs: list[ast.AsyncFunctionDef | ast.FunctionDef], names: dict[str, Any]
) -> list[dict[str, Any]]:
    """For servers built on our own SDK (mcp 2.3.0 MCPServer): register empty stubs with the
    same decorator arguments and signature on our own server, then list them. Only the
    signature is reused; return annotations and bodies are dropped, so nothing of theirs runs.
    """
    import anyio
    from mcp import Client
    from mcp.server import MCPServer
    from mcp.server.mcpserver import Context

    stub_lines = []
    for fn in funcs:
        deco = [d for d in fn.decorator_list if ast.unparse(d).startswith("mcp.tool")]
        if len(deco) != 1:
            raise SystemExit(f"{fn.name}: expected one @mcp.tool decorator")
        if not isinstance(deco[0], ast.Call):
            raise SystemExit(f"{fn.name}: @mcp.tool must be called with arguments")
        for node in deco[0].args + [k.value for k in deco[0].keywords]:
            check_safe(node)
        for node in [a.annotation for a in fn.args.args if a.annotation] + fn.args.defaults:
            check_safe(node)
        sig = ast.unparse(fn.args)
        stub_lines.append(f"@{ast.unparse(deco[0])}\nasync def {fn.name}({sig}):\n    return ''\n")
    server = MCPServer("stub", log_level="WARNING")
    ns = dict(names, mcp=server, Context=Context, AppContext=object, __builtins__={})
    # dont_inherit: this file's `from __future__ import annotations` must not apply here.
    code = compile("\n".join(stub_lines), "<stubs>", "exec", dont_inherit=True)
    exec(code, ns)

    async def listing() -> list[dict[str, Any]]:
        async with Client(server) as client:
            tools = (await client.list_tools()).tools
        return [
            {"name": t.name, "description": t.description or "", "input_schema": t.input_schema}
            for t in tools
        ]

    by_name = {t["name"]: t for t in anyio.run(listing)}
    return [by_name[n] for n in by_name]


def static_defs(tree: ast.Module, names: dict[str, Any]) -> list[dict[str, Any]]:
    """Servers that build `Tool(name=self.name, description=..., inputSchema={...})` objects
    in handler classes (low-level SDK style). The tool name comes from the class's
    `super().__init__(NAME)` call. Only literal expressions are evaluated."""
    out = []
    for cls in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
        name = None
        tool_call = None
        for node in ast.walk(cls):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "__init__"
                and node.args
            ):
                name = safe_eval(node.args[0], names)
            if isinstance(node, ast.Call) and ast.unparse(node.func) == "Tool":
                tool_call = node
        if name is None or tool_call is None:
            continue
        kw = {k.arg: k.value for k in tool_call.keywords}
        out.append(
            {
                "name": name,
                "description": safe_eval(kw["description"], names),
                "input_schema": safe_eval(kw["inputSchema"], names),
            }
        )
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("source")
    p.add_argument("--tools", required=True)
    p.add_argument("--prefix", default="")
    p.add_argument("--const", action="append", default=[], help="NAME=PYTHON_LITERAL")
    p.add_argument("--nullable-collapse", action="store_true")
    p.add_argument("--mcpserver", action="store_true", help="source uses mcp 2.3.0 MCPServer")
    p.add_argument("--static", action="store_true", help="source builds Tool(...) literals")
    a = p.parse_args()
    if a.static:
        tree = ast.parse(Path(a.source).read_text(encoding="utf-8"))
        names = dict(BASE_NAMES)
        module_constants(tree, names)
        by_name = {t["name"]: t for t in static_defs(tree, names)}
        missing = [n for n in a.tools.split(",") if n not in by_name]
        if missing:
            raise SystemExit(f"Tools not found: {missing}")
        sys.stdout.reconfigure(encoding="utf-8")
        chosen = [by_name[n] for n in a.tools.split(",")]
        json.dump(chosen, sys.stdout, indent=2, ensure_ascii=False)
        return
    if a.mcpserver:
        tree = ast.parse(Path(a.source).read_text(encoding="utf-8"))
        names = dict(BASE_NAMES)
        for c in a.const:
            k, v = c.split("=", 1)
            names[k] = ast.literal_eval(v)
        module_constants(tree, names)
        found = {
            f.name: f for f in tree.body if isinstance(f, ast.AsyncFunctionDef | ast.FunctionDef)
        }
        out = mcpserver_defs([found[n] for n in a.tools.split(",")], names)
        sys.stdout.reconfigure(encoding="utf-8")
        json.dump(out, sys.stdout, indent=2, ensure_ascii=False)
        return

    tree = ast.parse(Path(a.source).read_text(encoding="utf-8"))
    names = dict(BASE_NAMES)
    for c in a.const:
        k, v = c.split("=", 1)
        names[k] = ast.literal_eval(v)
    module_constants(tree, names)

    wanted = a.tools.split(",")
    found = {f.name: f for f in tree.body if isinstance(f, ast.AsyncFunctionDef | ast.FunctionDef)}
    out = []
    for name in wanted:
        if name not in found:
            raise SystemExit(f"Tool function not found: {name}")
        t = tool_def(found[name], names)
        if a.nullable_collapse:
            t["input_schema"] = collapse_nullable(t["input_schema"])
        t["name"] = a.prefix + t["name"]
        out.append(t)
    sys.stdout.reconfigure(encoding="utf-8")
    json.dump(out, sys.stdout, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
