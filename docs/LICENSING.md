# Licences and Legal Use

This is a learning project, but **the GitHub repository is already public** (checked 22 Dec 2026), so these rules apply now. This file records what we use, under which licence, and the rules that keep it legal. It is a practical checklist, not legal advice.

Checked 17 December 2026.

## What we use now

| Item | Licence | Source of the licence fact | What it allows for us |
|---|---|---|---|
| `mcp` 2.3.0, `mcp-types` | MIT | Package metadata | Use, modify, publish |
| `pydantic`, `typer`, `pytest`, `ruff`, `anyio`, `jsonschema`, `rich` | MIT | Package metadata | Same |
| `httpx2`, `starlette`, `uvicorn`, `click` (via `mcp` or `typer`) | BSD-3-Clause | Package metadata | Same, keep the notice |
| `cryptography`, `opentelemetry-api`, `python-multipart` (via `mcp`) | Apache-2.0 (or BSD) | Package metadata | Same, keep the notice |
| `qwen3:8b`, `qwen3.5:9b` (Ollama) | Apache-2.0 | `ollama show <model> --license` | Run locally, publish outputs. We never redistribute the weights |
| Ollama (0.40.25 on 22 Dec 2026) | MIT [?] | Not checked today | We only run it |
| `uv` 0.13.16 | MIT or Apache-2.0 [?] | Not checked today | We only run it |
| `mock_servers/issues.py`, tasks in `tasks/dev/` | Our own work | Written in this repository | No restriction |
| Tool definitions in `definitions/` (GitHub, Jira, Slack, Obsidian: MIT; Teams: Apache-2.0; filesystem: MIT or Apache-2.0) | Each its own | The licence file in each source repository, copied next to the definitions | Copy and publish with the notice kept. See `definitions/README.md` |

All runtime dependencies are permissive. None is copyleft (GPL or AGPL), so publishing this code later is not restricted by them. Recheck with the command below after adding a dependency:

```bash
uv run python -c "import importlib.metadata as m; [print(d.metadata['Name'], d.metadata.get('License-Expression') or d.metadata.get('License')) for d in m.distributions()]"
```

## Rules

1. **Real tool definitions (milestone 2).** Before copying a tool's name, description or schema from a real MCP server, record its repository, version and licence in the snapshot (`ServerInfo.licence`). Permissive licences (MIT, Apache-2.0, BSD) allow copying with the notice kept. If there is no licence, or it forbids copying, use the definitions privately for learning only and do not publish them. `EXPERIMENTS.md` already requires recording source, version and licence.
2. **Never run third-party tools.** We copy definitions only. Calls always go to our own mock servers (`CLAUDE.md`, Safety).
3. **Papers and repositories.** Link to them and summarise in our own words, with short quotes only. Do not copy PDFs, figures or source code into this repository. `docs/prior-art.md` follows this.
4. **Other tools (MCPJam, mcp-tef).** Use them as installed tools. MCPJam has mixed licensing, so do not copy its code.
5. **Cloud models (later).** Read the provider's terms before the first call. Using outputs to *evaluate* is normal; using them to train a competing model is commonly forbidden. Keep API keys in `.env`.
6. **No personal or private data.** Mock data is invented. Do not put real names, emails or company data into tasks or mock servers.
7. **Still missing: a `LICENSE` file for our own code.** Until there is one, others have no clear permission to reuse it (MIT is the simple choice; your decision). At milestone 6, also add a notice listing any copied tool definitions with their licences.
