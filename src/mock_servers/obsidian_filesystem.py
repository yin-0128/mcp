"""Mock Obsidian vault and local filesystem in one server, serving the copied definitions.

Tool names, descriptions and input schemas come from `definitions/obsidian/` and
`definitions/filesystem/` unchanged; see their licences. The behaviour behind them is ours,
written to `docs/mock-obsidian-filesystem.md`. Everything lives in the trial's state: no real
file is read or written, and no Obsidian instance is contacted.

Both real servers report failures with isError (Obsidian: "Caught Exception. Error: ...";
filesystem: "Error: ..."), and so does this mock. A failed call changes nothing.
"""

from __future__ import annotations

import base64
import difflib
import json
import posixpath
import re
from datetime import datetime, timedelta
from typing import Any

from mcp import types
from mcp.server.lowlevel import Server

from mock_servers.common import InvalidArguments, MockState, make_server, validate_args
from workbench.definitions import tool_definitions

SERVER_NAME = "obsidian-filesystem"
OBSIDIAN_TOOLS = {t["name"]: t for t in tool_definitions("obsidian")}
FS_TOOLS = {t["name"]: t for t in tool_definitions("filesystem")}
# Modification times change on every write; the write itself is checked through content.
VOLATILE = ("obsidian.mtimes", "filesystem.mtimes")


def server_of(tool_name: str) -> str:
    if tool_name in OBSIDIAN_TOOLS:
        return "obsidian"
    if tool_name in FS_TOOLS:
        return "filesystem"
    raise KeyError(tool_name)


class ToolFailure(Exception):
    """An error the real server would report with isError."""


# ================================================================= markdown helpers

FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n?", re.S)
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
INLINE_TAG = re.compile(r"(?<![\w/#&])#([A-Za-z][\w/-]*)")


def _scalar(text: str) -> Any:
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    if text in ("true", "false"):
        return text == "true"
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    return text


def parse_frontmatter(content: str) -> dict[str, Any]:
    """The simple YAML subset notes use: `key: value`, `key: [a, b]`, and `- item` lists."""
    m = FRONTMATTER.match(content)
    if not m:
        return {}
    out: dict[str, Any] = {}
    key = None
    for line in m.group(1).splitlines():
        item = re.match(r"^\s+-\s+(.*)$", line)
        if item and key is not None:
            if not isinstance(out[key], list):
                out[key] = []
            out[key].append(_scalar(item.group(1)))
            continue
        kv = re.match(r"^([\w-]+):\s*(.*)$", line)
        if kv:
            key, value = kv.group(1), kv.group(2).strip()
            if value.startswith("[") and value.endswith("]"):
                out[key] = [_scalar(v) for v in value[1:-1].split(",") if v.strip()]
            else:
                out[key] = _scalar(value) if value else []
    return out


def _dump_frontmatter(fm: dict[str, Any]) -> str:
    lines = []
    for key, value in fm.items():
        if isinstance(value, list):
            lines.append(f"{key}:")
            lines.extend(f"  - {v}" for v in value)
        elif isinstance(value, bool):
            lines.append(f"{key}: {'true' if value else 'false'}")
        else:
            lines.append(f"{key}: {value}")
    return "---\n" + "\n".join(lines) + "\n---\n"


def note_tags(content: str) -> set[str]:
    fm = parse_frontmatter(content)
    tags = fm.get("tags", [])
    if isinstance(tags, str):
        tags = re.split(r"[,\s]+", tags)
    body = FRONTMATTER.sub("", content)
    body = re.sub(r"```.*?```", "", body, flags=re.S)
    inline = {
        t for line in body.splitlines() if not HEADING.match(line) for t in INLINE_TAG.findall(line)
    }
    return {str(t).lstrip("#") for t in tags if t} | inline


def _headings(lines: list[str]) -> list[tuple[int, int, str]]:
    """(line index, level, qualified path joined with '::')."""
    out, stack = [], []
    for i, line in enumerate(lines):
        m = HEADING.match(line)
        if m:
            level = len(m.group(1))
            stack = [s for s in stack if s[0] < level] + [(level, m.group(2))]
            out.append((i, level, "::".join(s[1] for s in stack)))
    return out


def _patch(content: str, operation: str, target_type: str, target: str, text: str) -> str:
    if target_type == "frontmatter":
        fm = parse_frontmatter(content)
        body = FRONTMATTER.sub("", content)
        try:
            value = json.loads(text)
        except json.JSONDecodeError:
            value = text
        current = fm.get(target)
        if operation == "replace" or current is None:
            fm[target] = value
        elif isinstance(current, list):
            fm[target] = current + (value if isinstance(value, list) else [value])
        elif operation == "append":
            fm[target] = f"{current}{value}"
        else:
            fm[target] = f"{value}{current}"
        return _dump_frontmatter(fm) + body

    lines = content.split("\n")
    new_lines = text.rstrip("\n").split("\n")
    if target_type == "block":
        idx = next(
            (
                i
                for i, line in enumerate(lines)
                if re.search(rf"\s\^{re.escape(target.lstrip('^'))}\s*$", line)
            ),
            None,
        )
        if idx is None:
            raise ToolFailure(f"Error 40080: block reference ^{target.lstrip('^')} not found")
        if operation == "append":
            lines[idx + 1 : idx + 1] = new_lines
        elif operation == "prepend":
            lines[idx:idx] = new_lines
        else:
            lines[idx] = f"{text.rstrip()} ^{target.lstrip('^')}"
        return "\n".join(lines)

    heads = _headings(lines)
    matches = [h for h in heads if h[2] == target]
    if not matches and "::" not in target:
        matches = [h for h in heads if h[2].split("::")[-1] == target]
        if len(matches) > 1:
            paths = ", ".join(h[2] for h in matches)
            raise ToolFailure(f"Heading {target!r} is ambiguous; use one of: {paths}")
    if not matches:
        raise ToolFailure(f"Error 40080: heading {target!r} not found")
    start, level, _ = matches[0]
    end = next((i for i, lv, _ in heads if i > start and lv <= level), len(lines))
    while end > start + 1 and lines[end - 1].strip() == "":
        end -= 1
    if operation == "append":
        lines[end:end] = new_lines
    elif operation == "prepend":
        lines[start + 1 : start + 1] = new_lines
    else:
        lines[start + 1 : end] = new_lines
    return "\n".join(lines)


def _glob_regex(pattern: str) -> re.Pattern[str]:
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile(f"^{out}$")


# ================================================================= Obsidian


def _vault_path(files: dict[str, str], p: Any) -> str:
    """The path as the vault stores it. Letter case is ignored, as on Windows and macOS: each
    existing folder or note keeps its own spelling, and only new names are taken as given."""
    done = ""
    for part in str(p).strip().strip("/").split("/"):
        names = {f[len(done) :].partition("/")[0] for f in files if f.startswith(done)}
        if part not in names:
            part = next((n for n in sorted(names) if n.casefold() == part.casefold()), part)
        done += part + "/"
    return done.removesuffix("/")


def _note(vault: dict[str, Any], path: str) -> str:
    if path not in vault["files"]:
        raise ToolFailure("Caught Exception. Error: Error 40400: File does not exist")
    return vault["files"][path]


def _touch(section: dict[str, Any], path: str, now: str) -> None:
    section["mtimes"][path] = now


def _entries(paths: list[str], prefix: str) -> list[str]:
    seen: list[str] = []
    for p in sorted(paths):
        if not p.startswith(prefix):
            continue
        head, sep, _ = p[len(prefix) :].partition("/")
        entry = head + ("/" if sep else "")
        if entry not in seen:
            seen.append(entry)
    return seen


def _jsonlogic(rule: Any, data: dict[str, Any]) -> Any:
    if not isinstance(rule, dict):
        return [_jsonlogic(r, data) for r in rule] if isinstance(rule, list) else rule
    if len(rule) != 1:
        raise ToolFailure("Caught Exception. Error: Error 40070: invalid JsonLogic rule")
    op, args = next(iter(rule.items()))
    args = args if isinstance(args, list) else [args]
    if op == "var":
        node: Any = data
        for part in str(args[0]).split("."):
            node = node.get(part) if isinstance(node, dict) else None
        return node if node is not None or len(args) < 2 else args[1]
    vals = [_jsonlogic(a, data) for a in args]
    if op == "and":
        return all(vals)
    if op == "or":
        return any(vals)
    if op == "!":
        return not vals[0]
    if op in ("==", "==="):
        return vals[0] == vals[1]
    if op in ("!=", "!=="):
        return vals[0] != vals[1]
    if op in (">", "<", ">=", "<="):
        a, b = vals[0], vals[1]
        return {">": a > b, "<": a < b, ">=": a >= b, "<=": a <= b}[op]
    if op == "in":
        return vals[0] in (vals[1] or [])
    if op == "glob":
        return bool(_glob_regex(str(vals[0])).match(str(vals[1] or "")))
    if op == "regexp":
        return bool(re.search(str(vals[0]), str(vals[1] or "")))
    raise ToolFailure(f"Caught Exception. Error: Error 40070: operator {op!r} is not supported")


def obsidian_call(data: dict[str, Any], name: str, a: dict[str, Any]) -> Any:
    vault = data["obsidian"]
    now = data["now"]
    files = vault["files"]
    name = name.removeprefix("obsidian_")

    if name == "list_files_in_vault":
        return _entries(list(files), "")
    if name == "list_files_in_dir":
        prefix = _vault_path(files, a["dirpath"]) + "/"
        entries = _entries(list(files), prefix)
        if not entries:
            raise ToolFailure("Caught Exception. Error: Error 40400: Not Found")
        return entries
    if name == "get_file_contents":
        return _note(vault, _vault_path(files, a["filepath"]))
    if name == "batch_get_file_contents":
        parts = []
        for p in a["filepaths"]:
            path = _vault_path(files, p)
            if path in files:
                parts.append(f"# {p}\n\n{files[path]}\n\n---\n\n")
            else:
                parts.append(
                    f"# {p}\n\nError reading file: Error 40400: File does not exist\n\n---\n\n"
                )
        return "".join(parts)
    if name == "simple_search":
        query, ctx = a["query"].casefold(), a["context_length"]
        out = []
        for path in sorted(files):
            text = files[path]
            matches = []
            for m in re.finditer(re.escape(query), text.casefold()):
                lo, hi = max(0, m.start() - ctx), min(len(text), m.end() + ctx)
                matches.append(
                    {
                        "context": text[lo:hi],
                        "match_position": {"start": m.start() - lo, "end": m.end() - lo},
                    }
                )
            if matches:
                out.append({"filename": path, "score": -len(matches), "matches": matches})
        return out
    if name == "complex_search":
        if not isinstance(a["query"], dict):
            raise ToolFailure("Caught Exception. Error: query must be a JsonLogic object")
        out = []
        for path in sorted(files):
            content = files[path]
            record = {
                "path": path,
                "content": content,
                "frontmatter": parse_frontmatter(content),
                "tags": sorted(note_tags(content)),
                "stat": {"mtime": vault["mtimes"].get(path)},
            }
            try:
                result = _jsonlogic(a["query"], record)
            except (TypeError, IndexError, re.error) as exc:
                raise ToolFailure(
                    f"Caught Exception. Error: Error 40070: invalid JsonLogic rule ({exc})"
                ) from exc
            if result:
                out.append({"filename": path, "result": result})
        return out
    if name == "search_by_tag":
        tag = a["tag"].lstrip("#")
        scope = _vault_path(files, a["dirpath"]) + "/" if a.get("dirpath") else ""
        return [p for p in sorted(files) if p.startswith(scope) and tag in note_tags(files[p])]
    if name == "get_frontmatter":
        return parse_frontmatter(_note(vault, _vault_path(files, a["filepath"])))
    if name == "append_content":
        path = _vault_path(files, a["filepath"])
        files[path] = files.get(path, "") + a["content"]
        _touch(vault, path, now)
        return f"Successfully appended content to {a['filepath']}"
    if name == "put_content":
        path = _vault_path(files, a["filepath"])
        files[path] = a["content"]
        _touch(vault, path, now)
        return f"Successfully uploaded content to {a['filepath']}"
    if name == "patch_content":
        path = _vault_path(files, a["filepath"])
        try:
            files[path] = _patch(
                _note(vault, path), a["operation"], a["target_type"], a["target"], a["content"]
            )
        except ToolFailure as exc:
            msg = str(exc)
            raise ToolFailure(
                msg if msg.startswith("Caught") else f"Caught Exception. Error: {msg}"
            ) from exc
        _touch(vault, path, now)
        return f"Successfully patched content in {a['filepath']}"
    if name == "delete_file":
        if a["confirm"] is not True:
            raise ToolFailure(
                "Caught Exception. Error: confirm must be set to true to delete a file"
            )
        path = _vault_path(files, a["filepath"])
        doomed = [p for p in files if p == path or p.startswith(path + "/")]
        if not doomed:
            raise ToolFailure("Caught Exception. Error: Error 40400: File does not exist")
        for p in doomed:
            del files[p]
            vault["mtimes"].pop(p, None)
        return f"Successfully deleted {a['filepath']}"
    if name in ("get_periodic_note", "get_recent_periodic_notes"):
        conf = vault["periodic"].get(a["period"])
        if conf is None:
            raise ToolFailure(
                f"Caught Exception. Error: Error 40461: periodic notes for "
                f"{a['period']} are not enabled"
            )
        folder = conf["folder"] + "/"
        if name == "get_periodic_note":
            path = folder + datetime.fromisoformat(now).strftime(conf["format"]) + ".md"
            if path not in files:
                raise ToolFailure("Caught Exception. Error: Error 40400: File does not exist")
            if a["type"] == "content":
                return files[path]
            return {
                "path": path,
                "content": files[path],
                "frontmatter": parse_frontmatter(files[path]),
                "tags": sorted(note_tags(files[path])),
                "stat": {"mtime": vault["mtimes"].get(path)},
            }
        notes = sorted((p for p in files if p.startswith(folder)), reverse=True)[: a["limit"]]
        return [
            {"path": p, **({"content": files[p]} if a["include_content"] else {})} for p in notes
        ]
    if name == "get_recent_changes":
        cutoff = datetime.fromisoformat(now) - timedelta(days=a["days"])
        recent = sorted(
            (
                (t, p)
                for p, t in vault["mtimes"].items()
                if p in files and datetime.fromisoformat(t) >= cutoff
            ),
            reverse=True,
        )
        return [{"filename": p, "result": {"file.mtime": t}} for t, p in recent[: a["limit"]]]
    raise ToolFailure(f"Unknown tool: obsidian_{name}")


# ================================================================= filesystem


def _resolve(fs: dict[str, Any], raw: Any) -> str:
    text = str(raw)
    root = fs["allowed"][0]
    path = posixpath.normpath(text if text.startswith("/") else posixpath.join(root, text))
    if not any(path == d or path.startswith(d + "/") for d in fs["allowed"]):
        raise ToolFailure(
            f"Error: Access denied - path outside allowed directories: {path} "
            f"not in {', '.join(fs['allowed'])}"
        )
    return path


def _is_dir(fs: dict[str, Any], path: str) -> bool:
    return path in fs["dirs"]


def _need_file(fs: dict[str, Any], path: str) -> str:
    if path in fs["files"]:
        return fs["files"][path]
    if _is_dir(fs, path):
        raise ToolFailure(f"Error: EISDIR: illegal operation on a directory, read '{path}'")
    raise ToolFailure(f"Error: ENOENT: no such file or directory, open '{path}'")


def _need_parent(fs: dict[str, Any], path: str) -> None:
    parent = posixpath.dirname(path)
    if not _is_dir(fs, parent):
        raise ToolFailure(f"Error: Parent directory does not exist: {parent}")


def _children(fs: dict[str, Any], path: str) -> list[tuple[str, bool]]:
    names: dict[str, bool] = {}
    for d in fs["dirs"]:
        if posixpath.dirname(d) == path and d != path:
            names[posixpath.basename(d)] = True
    for f in fs["files"]:
        if posixpath.dirname(f) == path:
            names[posixpath.basename(f)] = False
    return sorted(names.items())


def _excluded(rel: str, patterns: list[str]) -> bool:
    for pat in patterns:
        if "*" not in pat:
            if pat in rel.split("/"):
                return True
        elif _glob_regex(pat).match(rel) or (
            pat.endswith("/**") and (rel == pat[:-3] or rel.startswith(pat[:-3] + "/"))
        ):
            return True
    return False


def _size(n: int) -> str:
    return f"{n} B" if n < 1024 else f"{n / 1024:.2f} KB"


def _edit(content: str, edits: list[dict[str, Any]]) -> str:
    for e in edits:
        old, new = str(e.get("oldText", "")), str(e.get("newText", ""))
        if old and old in content:
            content = content.replace(old, new, 1)
            continue
        lines, old_lines = content.split("\n"), old.split("\n")
        stripped = [ln.strip() for ln in old_lines]
        for i in range(len(lines) - len(old_lines) + 1):
            if [ln.strip() for ln in lines[i : i + len(old_lines)]] == stripped:
                indent = re.match(r"\s*", lines[i]).group(0)
                lines[i : i + len(old_lines)] = [indent + ln.lstrip() for ln in new.split("\n")]
                content = "\n".join(lines)
                break
        else:
            raise ToolFailure(f"Error: Could not find exact match for edit:\n{old}")
    return content


def filesystem_call(data: dict[str, Any], name: str, a: dict[str, Any]) -> Any:
    fs = data["filesystem"]
    now = data["now"]

    if name == "list_allowed_directories":
        return "Allowed directories:\n" + "\n".join(fs["allowed"])
    if name in ("read_file", "read_text_file"):
        if a.get("head") is not None and a.get("tail") is not None:
            raise ToolFailure("Error: Cannot specify both head and tail parameters simultaneously")
        text = _need_file(fs, _resolve(fs, a["path"]))
        lines = text.split("\n")
        if a.get("head") is not None:
            return "\n".join(lines[: a["head"]])
        if a.get("tail") is not None:
            return "\n".join(lines[-a["tail"] :]) if a["tail"] else ""
        return text
    if name == "read_media_file":
        path = _resolve(fs, a["path"])
        raw = _need_file(fs, path).encode("utf-8")
        ext = posixpath.splitext(path)[1].lower()
        mime = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".md": "text/markdown",
            ".txt": "text/plain",
        }.get(ext, "application/octet-stream")
        return {"mimeType": mime, "data": base64.b64encode(raw).decode("ascii")}
    if name == "read_multiple_files":
        parts = []
        for p in a["paths"]:
            try:
                path = _resolve(fs, p)
                parts.append(f"{p}:\n{_need_file(fs, path)}\n")
            except ToolFailure as exc:
                parts.append(f"{p}: {str(exc).removeprefix('Error: ')}")
        return "\n---\n".join(parts)
    if name == "write_file":
        path = _resolve(fs, a["path"])
        if _is_dir(fs, path):
            raise ToolFailure(f"Error: EISDIR: illegal operation on a directory, open '{path}'")
        _need_parent(fs, path)
        fs["files"][path] = a["content"]
        fs["mtimes"][path] = now
        return f"Successfully wrote to {a['path']}"
    if name == "append_file":
        path = _resolve(fs, a["path"])
        _need_parent(fs, path)
        fs["files"][path] = fs["files"].get(path, "") + a["content"]
        fs["mtimes"][path] = now
        return f"Successfully appended to {a['path']}"
    if name == "edit_file":
        path = _resolve(fs, a["path"])
        before = _need_file(fs, path)
        after = _edit(before, a["edits"])
        diff = "".join(
            difflib.unified_diff(before.splitlines(True), after.splitlines(True), path, path)
        )
        if not a["dryRun"]:
            fs["files"][path] = after
            fs["mtimes"][path] = now
        return f"```diff\n{diff}```\n\n"
    if name == "create_directory":
        path = _resolve(fs, a["path"])
        if path in fs["files"]:
            raise ToolFailure(f"Error: EEXIST: file already exists, mkdir '{path}'")
        parts = path.split("/")
        for i in range(2, len(parts) + 1):
            d = "/".join(parts[:i])
            if d not in fs["dirs"] and any(d.startswith(r) for r in fs["allowed"]):
                fs["dirs"].append(d)
        fs["dirs"].sort()
        return f"Successfully created directory {a['path']}"
    if name in ("list_directory", "list_directory_with_sizes"):
        path = _resolve(fs, a["path"])
        if not _is_dir(fs, path):
            raise ToolFailure(f"Error: ENOENT: no such file or directory, scandir '{path}'")
        entries = _children(fs, path)
        if name == "list_directory":
            return "\n".join(f"[{'DIR' if d else 'FILE'}] {n}" for n, d in entries)
        sized = [(n, d, 0 if d else len(fs["files"][f"{path}/{n}"].encode())) for n, d in entries]
        if a["sortBy"] == "size":
            sized.sort(key=lambda e: -e[2])
        lines = [f"[DIR] {n}" if d else f"[FILE] {n:<30} {_size(s):>10}" for n, d, s in sized]
        files = [e for e in sized if not e[1]]
        lines += [
            "",
            f"Total: {len(files)} files, {len(sized) - len(files)} directories",
            f"Combined size: {_size(sum(s for *_, s in files))}",
        ]
        return "\n".join(lines)
    if name == "directory_tree":
        root = _resolve(fs, a["path"])
        if not _is_dir(fs, root):
            raise ToolFailure(f"Error: ENOENT: no such file or directory, scandir '{root}'")

        def tree(path: str, level: int) -> list[dict[str, Any]]:
            out = []
            for n, is_dir in _children(fs, path):
                full = f"{path}/{n}"
                if _excluded(posixpath.relpath(full, root), a["excludePatterns"]):
                    continue
                entry: dict[str, Any] = {"name": n, "type": "directory" if is_dir else "file"}
                if is_dir and (a.get("depth") is None or level < a["depth"]):
                    entry["children"] = tree(full, level + 1)
                out.append(entry)
            return out

        return json.dumps(tree(root, 1), indent=2)
    if name == "move_file":
        src, dst = _resolve(fs, a["source"]), _resolve(fs, a["destination"])
        if dst in fs["files"] or _is_dir(fs, dst):
            raise ToolFailure(f"Error: Destination already exists: {dst}")
        _need_parent(fs, dst)
        if src in fs["files"]:
            fs["files"][dst] = fs["files"].pop(src)
            fs["mtimes"][dst] = fs["mtimes"].pop(src, now)
        elif _is_dir(fs, src):
            if dst.startswith(src + "/"):
                raise ToolFailure("Error: Cannot move a directory into itself")
            for f in [f for f in fs["files"] if f.startswith(src + "/")]:
                fs["files"][dst + f[len(src) :]] = fs["files"].pop(f)
                fs["mtimes"][dst + f[len(src) :]] = fs["mtimes"].pop(f, now)
            fs["dirs"] = sorted(
                dst + d[len(src) :] if d == src or d.startswith(src + "/") else d
                for d in fs["dirs"]
            )
        else:
            raise ToolFailure(f"Error: ENOENT: no such file or directory, rename '{src}'")
        return f"Successfully moved {a['source']} to {a['destination']}"
    if name == "copy_file":
        src, dst = _resolve(fs, a["source"]), _resolve(fs, a["destination"])
        if _is_dir(fs, src):
            raise ToolFailure(f"Error: Source is a directory, not a file: {src}")
        content = _need_file(fs, src)
        if dst in fs["files"] or _is_dir(fs, dst):
            raise ToolFailure(f"Error: Destination already exists: {dst}")
        _need_parent(fs, dst)
        fs["files"][dst] = content
        fs["mtimes"][dst] = fs["mtimes"].get(src, now)
        return f"Successfully copied {a['source']} to {a['destination']}"
    if name == "search_files":
        root = _resolve(fs, a["path"])
        if not _is_dir(fs, root):
            raise ToolFailure(f"Error: ENOENT: no such file or directory, scandir '{root}'")
        rx = _glob_regex(a["pattern"])
        hits = []
        for p in sorted([*fs["dirs"], *fs["files"]]):
            if not p.startswith(root + "/"):
                continue
            rel = p[len(root) + 1 :]
            if not _excluded(rel, a["excludePatterns"]) and rx.match(rel):
                hits.append(p)
        return "\n".join(hits) if hits else "No matches found"
    if name == "get_file_info":
        path = _resolve(fs, a["path"])
        is_dir = _is_dir(fs, path)
        if not is_dir and path not in fs["files"]:
            raise ToolFailure(f"Error: ENOENT: no such file or directory, stat '{path}'")
        mtime = fs["mtimes"].get(path, now)
        info = {
            "size": 4096 if is_dir else len(fs["files"][path].encode()),
            "created": mtime,
            "modified": mtime,
            "accessed": now,
            "isDirectory": is_dir,
            "isFile": not is_dir,
            "permissions": "755" if is_dir else "644",
            "nlink": 1,
        }
        return "\n".join(f"{k}: {v}" for k, v in info.items())
    raise ToolFailure(f"Error: Unknown tool: {name}")


# ================================================================= server


def _result(value: Any, is_error: bool = False) -> types.CallToolResult:
    text = value if isinstance(value, str) else json.dumps(value, indent=2, ensure_ascii=False)
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=text)], is_error=is_error
    )


DEFINITIONS: list[dict[str, Any]] = [*OBSIDIAN_TOOLS.values(), *FS_TOOLS.values()]

_BY_NAME = {t["name"]: t for t in DEFINITIONS}


def handle(state: MockState, name: str, args: dict[str, Any]) -> types.CallToolResult:
    """Answer one tool call, as the server does. Used by `build_server` and by
    `mock_servers.planted`, which wraps this server."""
    tool = _BY_NAME.get(name)
    if tool is None:
        return _result(f"Unknown tool: {name}", is_error=True)
    draft = json.loads(json.dumps(state.data))
    obsidian = name in OBSIDIAN_TOOLS
    try:
        args = validate_args(tool["input_schema"], dict(args))
        handler = obsidian_call if obsidian else filesystem_call
        result = handler(draft, name, args)
    except InvalidArguments as exc:
        prefix = "Caught Exception. Error: " if obsidian else "Error: "
        return _result(prefix + str(exc), is_error=True)
    except ToolFailure as exc:
        return _result(str(exc), is_error=True)
    except Exception as exc:
        state.internal_errors.append(f"{name}: {exc!r}")
        return _result("internal mock error", is_error=True)
    state.data.clear()
    state.data.update(draft)
    return _result("null" if result is None else result)


def build_server(state: MockState) -> Server:
    return make_server(SERVER_NAME, DEFINITIONS, lambda name, args: handle(state, name, args))


# ================================================================= sample world (invented)

_T = "2026-12-1{}T{}:00:00"

SAMPLE_DATA: dict[str, Any] = {
    "now": "2026-12-17T12:00:00",
    "obsidian": {
        "periodic": {"daily": {"folder": "Daily", "format": "%Y-%m-%d"}},
        "files": {
            "Projects/Website redesign.md": (
                "---\nstatus: active\ntags: [project, web]\n---\n"
                "# Website redesign\n\n## Goals\n- Faster checkout\n- Dark mode\n\n"
                "## Tasks\n- [ ] Draft sitemap ^task-sitemap\n- [x] Pick colour palette\n\n"
                "## Notes\nKickoff was on 1 December.\n"
            ),
            "Meetings/2026-12-15 Design review.md": (
                "# Design review\n\nAttendees: Amira, Chen\n\n## Decisions\n"
                "- Keep the current logo #decision\n\n## Actions\n- Chen to share mockups\n"
            ),
            "Daily/2026-12-16.md": "# 16 December 2026\n\n## Log\n- Planned the sprint\n",
            "Daily/2026-12-17.md": "# 17 December 2026\n\n## Log\n- Reviewed checkout fix\n",
            "Reading list.md": "# Reading list\n\n- Designing Data-Intensive Applications\n",
        },
        "mtimes": {
            "Projects/Website redesign.md": _T.format(4, "09"),
            "Meetings/2026-12-15 Design review.md": _T.format(5, "16"),
            "Daily/2026-12-16.md": _T.format(6, "18"),
            "Daily/2026-12-17.md": _T.format(7, "09"),
            "Reading list.md": "2026-08-02T10:00:00",
        },
    },
    "filesystem": {
        "allowed": ["/workspace"],
        "dirs": [
            "/workspace",
            "/workspace/archive",
            "/workspace/meeting-notes",
            "/workspace/web-app",
            "/workspace/web-app/docs",
            "/workspace/web-app/notes",
            "/workspace/web-app/src",
        ],
        "files": {
            "/workspace/web-app/README.md": "# web-app\n\nThe Northwind shop front end.\n",
            "/workspace/web-app/docs/setup.md": (
                "# Setup\n\n1. Install Python 3.12\n2. Run `make dev`\n"
            ),
            "/workspace/web-app/notes/todo.md": (
                "# TODO\n\n- [ ] Draft sitemap\n- [ ] Fix Safari checkout\n"
            ),
            "/workspace/web-app/src/app.py": 'def main():\n    print("hello")\n',
            "/workspace/meeting-notes/2026-12-15-design-review.md": (
                "# Design review (engineering)\n\n- Checkout fix ships Friday\n"
            ),
        },
        "mtimes": {
            "/workspace/web-app/README.md": _T.format(0, "10"),
            "/workspace/web-app/docs/setup.md": _T.format(1, "11"),
            "/workspace/web-app/notes/todo.md": _T.format(6, "15"),
            "/workspace/web-app/src/app.py": _T.format(2, "12"),
            "/workspace/meeting-notes/2026-12-15-design-review.md": _T.format(5, "17"),
        },
    },
}
