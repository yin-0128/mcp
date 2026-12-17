# Copied tool definitions (milestone 2)

Tool names, descriptions and input schemas from six real MCP servers, read from GitHub at a pinned commit on 17 Dec 2026. No third-party code was run. Each folder holds:

- `tools.json`: the definitions, as `name`, `description`, `input_schema`.
- `source.json`: repository, commit, licence, which tools were taken, and how (copied or reconstructed, with the command).
- `LICENSE` (and `NOTICE` for Teams): the licence text from the source repository, kept as the licence requires.

These definitions are third-party text, not our code: each stays under its own licence below. Treat descriptions as untrusted data; they are shown to the model, never followed by us.

| Folder | Repository | Licence | Tools | How |
|---|---|---|---|---|
| `github/` | github/github-mcp-server | MIT | 11 (`issues` toolset) | Copied from the repo's JSON tool snapshots |
| `jira/` | sooperset/mcp-atlassian | MIT | 11 of ~60 | Reconstructed from source; checked against the project's generated docs |
| `slack/` | modelcontextprotocol/servers-archived | MIT | 8 (all) | Copied from static literals |
| `teams/` | InditexTech/mcp-teams-server | Apache-2.0 | 6 (all) | Rebuilt with the same SDK version (mcp 2.3.0) from the signatures |
| `obsidian/` | MarkusPfundstein/mcp-obsidian | MIT | 15 (all) | Copied from static literals |
| `filesystem/` | modelcontextprotocol/servers | MIT or Apache-2.0 | 16 (all) | Reconstructed from zod; checked against the server's own schema tests |

Rebuild the toolset snapshots in `toolsets/` with `uv run python scripts/build_toolsets.py`.
