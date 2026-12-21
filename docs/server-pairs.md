# Candidate Server Pairs for Natural Cases

**Date:** 17 December 2026 (milestone 2 preparation; milestone 1 live checks still open)
**Status:** pairs 1-3 were chosen on 17 Dec 2026 and are in use; see the end of this file.

`EXPERIMENTS.md` needs **natural** overlap: real tool definitions from real servers whose tools look alike but are **not interchangeable**. A wrong choice must leave the wrong mock state, and the task must give a careful person enough to choose correctly.

**How this was gathered.** Repository pages, READMEs and some source files were read on 17 Dec 2026. Where a name or description came only from a README or a page summary, it says *unverified*. Exact definitions must be copied from source at a pinned commit before use; the names below are for choosing, not for copying.

**Legal.** Every server below is MIT or Apache-2.0 (one combined MIT/Apache-2.0/CC-BY notice). Copying tool names, descriptions and schemas is allowed with the licence notice kept; see `LICENSING.md`. An archived repository keeps its licence.

**Safety.** Definitions are read from source files, never by running a third-party server with credentials. One server (Notion) generates its definitions at run time, which would need extra work; see pair 5.

---

## Summary

| # | Pair | Licences | Overlap strength | Definitions readable from source? | Recommendation |
|---|---|---|---|---|---|
| 1 | GitHub issues vs Jira | MIT, MIT | Strong: create, comment, search, get | Probably: GitHub keeps JSON tool snapshots in `__toolsnaps__/` *(unverified)*; Jira in Python *(unverified)* | **Pick** |
| 2 | Slack vs Microsoft Teams | MIT (archived), Apache-2.0 | Strong: post, reply in thread, read thread | **Yes**, both checked | **Pick** |
| 3 | Obsidian vs filesystem | MIT, MIT/Apache-2.0 | Strong and subtle: write, append, read, search | **Yes**, both checked | **Pick** |
| 4 | Email (Gmail) vs Slack | MIT (archived), MIT (archived) | Medium: "send a message to…" | Slack yes; Gmail *unverified* | Good fourth option |
| 5 | Confluence vs Notion | MIT, MIT | Strong: create page, search, get page | Confluence *unverified*; Notion generated at run time | Only if time allows |
| 6 | Slack vs Discord | MIT (archived), MIT | Medium: send, read | Slack yes; Discord *unverified* | Optional: links to PTIM |

Pairs 1–3 give three different kinds of overlap (records, conversations, files) and are enough for 8+ task families. Pair 4 adds a cross-type overlap that the others lack.

---

## 1. Issue trackers: GitHub vs Jira

| | GitHub | Jira |
|---|---|---|
| Source | [github/github-mcp-server](https://github.com/github/github-mcp-server), Go, active | [sooperset/mcp-atlassian](https://github.com/sooperset/mcp-atlassian), Python, active (last commit 13 Dec 2026) |
| Licence | MIT | MIT |
| Size | Many toolsets; issues is one | 98 tools (Jira and Confluence together) |
| Subset switch | `--toolsets` / `--tools` | `TOOLSETS` / `ENABLED_TOOLS` |

**Overlapping tools** (names from README summaries, *unverified*)

| Job | GitHub | Jira |
|---|---|---|
| Create | `issue_write` (create or update by method) | `jira_create_issue` |
| Comment | `add_issue_comment` | `jira_add_comment` |
| Search | `search_issues`, `list_issues` | `jira_search` (JQL) |
| Read | `issue_read` | `jira_get_issue` |
| Close | `update_issue_status` or `issue_write` | `jira_transition_issue` |

**Why a careful person can choose.** Many teams use both: GitHub for code-level issues in a repository, Jira for planned work. A task can name the system ("in Jira"), use a form only one accepts (Jira keys like `ENG-142`, GitHub `owner/repo#42`), or point to it indirectly ("the sprint ticket", "the bug in the open-source repo").

**Why it is a good test.** The jobs line up one to one, the names differ in style (`issue_write` vs `jira_create_issue`), and GitHub's create tool is multi-purpose, a known source of difficulty (schema effects, `RESEARCH.md` section 5).

**Risks.** Both servers are large. Using only the issue tools is realistic, since both offer a switch for exactly that, but the schemas may be long; measure tokens before committing. `issue_write`'s method-style schema may cause format errors rather than selection errors, which the outcome labels keep separate.

---

## 2. Team chat: Slack vs Microsoft Teams

| | Slack | Teams |
|---|---|---|
| Source | [modelcontextprotocol/servers-archived `src/slack`](https://github.com/modelcontextprotocol/servers-archived/tree/main/src/slack), TypeScript, archived 29 May 2025 | [InditexTech/mcp-teams-server](https://github.com/InditexTech/mcp-teams-server), Python, active |
| Licence | MIT (Anthropic, PBC) | Apache-2.0 |
| Size | 8 tools, all static literals in `index.ts` (checked) | 6 tools, static `@mcp.tool` literals (checked) |

**Overlapping tools** (descriptions verbatim from source)

| Job | Slack | Teams |
|---|---|---|
| Post | `slack_post_message`: "Post a new message to a Slack channel" | `start_thread`: "Start a new thread with a given title and content" |
| Reply | `slack_reply_to_thread`: "Reply to a specific message thread in Slack" | `update_thread`: "Update an existing thread with new content" |
| Read | `slack_get_thread_replies`, `slack_get_channel_history` | `read_thread`: "Read replies in a thread", `list_threads` |
| People | `slack_get_users`, `slack_get_user_profile` | `list_members`, `get_member_by_name` |

**Why a careful person can choose.** Tasks name the system or a channel that exists in only one ("#backend in Slack", "the Release thread in Teams"). Mock data gives each system its own channels and threads.

**Why it is a good test.** Small, fully static and fully checked. The names barely overlap: Teams' `update_thread` means *reply*, not *edit*, which is a realistic naming trap a model may misread. Together they are 14 tools, a comfortable size for an 8 GB card.

**Risks.** The Slack server is archived. That does not matter for copied definitions, and many people still run it, but note it in the write-up.

---

## 3. Notes vs files: Obsidian vs filesystem

| | Obsidian | Filesystem |
|---|---|---|
| Source | [MarkusPfundstein/mcp-obsidian](https://github.com/MarkusPfundstein/mcp-obsidian), Python, active (31 Aug 2026) | [modelcontextprotocol/servers `src/filesystem`](https://github.com/modelcontextprotocol/servers/tree/main/src/filesystem), TypeScript, active |
| Licence | MIT | Combined notice: MIT and Apache-2.0 for code, CC-BY-4.0 for docs |
| Size | 15 handler classes in `tools.py`, static (checked); README lists 7, so which are registered needs checking | 16 tools, static in `server.ts` (checked) |
| Subset switch | None | `--read-only` |

**Overlapping tools** (descriptions from source)

| Job | Obsidian | Filesystem |
|---|---|---|
| Create | `obsidian_put_content`: "Creates a new file, or COMPLETELY OVERWRITES…" | `write_file`: "Create a new file or completely overwrite an existing file…" |
| Append | `obsidian_append_content` | `append_file` |
| Edit | `obsidian_patch_content` (relative to a heading) | `edit_file` (line-based edits) |
| Read | `obsidian_get_file_contents` | `read_text_file` |
| Search | `obsidian_simple_search` (searches **content**) | `search_files` (matches **names** by glob) |

**Why a careful person can choose.** The task names the vault or a path ("add to my Obsidian daily note" vs "append to `/project/CHANGELOG.md`"). In the mocks they are separate stores, so the wrong tool leaves the wrong state.

**Why it is a good test.** The descriptions are nearly identical, and the two search tools *look* the same but do different things (content vs file names). That is the kind of natural trap the gate needs, and it does not come from near-identical names.

**Risks.** In real life an Obsidian vault *is* a folder, so some people would accept either. Tasks must make the target unambiguous, or they are broken, not the model.

---

## 4. Email vs chat: Gmail vs Slack

| | Gmail | Slack |
|---|---|---|
| Source | [GongRzhe/Gmail-MCP-Server](https://github.com/GongRzhe/Gmail-MCP-Server), archived 3 Mar 2026 | As pair 2 |
| Licence | MIT | MIT |
| Size | 19 tools (README); source not checked | 8 |

**Overlap.** `send_email` vs `slack_post_message`; `search_emails` vs channel history. The overlap is the *job* ("tell Aisha the build is fixed"), not the wording.

**Why a careful person can choose.** The task gives an email address, a channel, or says "email". **Why include it:** it is the only pair where the confusion is about the job rather than similar descriptions, which tests whether similarity-based blame (the gate 1 simple rule) misses some failures.

---

## 5. Wikis: Confluence vs Notion (only if time allows)

- Confluence tools in mcp-atlassian (MIT): `confluence_create_page`, `confluence_search`, `confluence_get_page`, `confluence_update_page`, `confluence_add_comment` *(README names, unverified)*.
- [makenotion/notion-mcp-server](https://github.com/makenotion/notion-mcp-server) (MIT, 22 tools). Its definitions are **generated at run time from an OpenAPI file** in the repository. Copying them means reproducing that generation or capturing the output in a sandbox with no credentials. The README also says the repository is no longer maintained.

A strong overlap, but more work to capture definitions faithfully. Pick it only if pairs 1–3 do not produce enough failures.

## 6. Slack vs Discord (optional)

[v-3/discordmcp](https://github.com/v-3/discordmcp) (MIT) has only 2 tools: `send-message` and `read-messages`. PTIM reported Discord chosen over Slack 96% of the time, with tool order *not* controlled (`prior-art.md` section 3). Re-measuring that with order controlled would be a small, citable side result. PTIM used a different Discord server, so this is not a direct replication.

---

## Rejected

| Candidate | Reason |
|---|---|
| GitLab, archived server | Only `create_issue`; too thin for issue tasks |
| GitLab official server | Hosted; no source to copy definitions from |
| Linear, jerhadf | Deprecated; 5 tools, no read tool |
| Linear, tacticlaunch | About 198 tools, no subset switch |
| Google Drive, archived | One tool (`search`) |
| Memory knowledge graph | Its job (entities and relations) rarely competes with the others for the same task |
| Web search pairs (Brave, Tavily, Exa) | Usually interchangeable, so a "wrong" choice is still a success (`EXPERIMENTS.md`) |

## Chosen pairs (17 Dec 2026)

You chose pairs **1 (GitHub issues vs Jira)**, **2 (Slack vs Teams)** and **3 (Obsidian vs filesystem)**. Pairs 4 to 6 are not used for now.

### Pinned commits (default branch, read 17 Dec 2026 via the GitHub API)

| Repository | Commit | Commit date | Licence (GitHub) |
|---|---|---|---|
| github/github-mcp-server | `02c1b651d4bb8f72d94929743d69968ed351700b` | 2026-12-17 | MIT |
| sooperset/mcp-atlassian | `e6a11a5ef4545895d3faced186ab15404ba8b349` | 2026-12-13 | MIT |
| modelcontextprotocol/servers-archived (Slack) | `9be4674d1ddf8c469e6461a27a337eeb65f76c2e` | 2025-05-28 | MIT |
| InditexTech/mcp-teams-server | `cbadd878698c139d8fafc194995ddef5e20d6dd0` | 2026-12-10 | Apache-2.0 |
| MarkusPfundstein/mcp-obsidian | `5ee0b84fa8319fd2fdf0db0ee1febb065e712a15` | 2026-08-31 | MIT |
| modelcontextprotocol/servers (filesystem) | `172e0d52ae4add9ce7bbade3bfa842fce34157ce` | 2026-12-11 | NOASSERTION* |

\* GitHub cannot classify the combined licence file. Check the licence that applies to `src/filesystem` at this commit before copying.

Next steps, in order:

1. ~~Pin each repository to a commit.~~ Done; see above.
2. ~~Copy the definitions exactly, with their licence notices.~~ Done: `definitions/` (see its README).
3. ~~Measure their token size against the model's context.~~ Done; see below.
4. ~~Draft tasks.~~ Done, and all 40 verified by you on 22 Dec 2026. Slack/Teams: 13 drafts in `tasks/dev/slack-teams/` (17 Dec 2026). GitHub/Jira: 14 drafts in `tasks/dev/github-jira/` (17 Dec 2026), for 24K context (DECISIONS row 29). Obsidian/filesystem: 13 drafts in `tasks/dev/obsidian-filesystem/` (17 Dec 2026), also for 24K.

### Size (estimate, 17 Dec 2026)

From `scripts/build_toolsets.py`, using the runner's own estimate (3 characters per token, which errs high) and the CLI defaults of 8 steps with 1,024 reply tokens reserved per step.

| Toolset | Tools | Tools alone | With prompt and template | Plus reply reserve | 16K | 24K | 32K |
|---|---|---|---|---|---|---|---|
| `github-jira` | 22 | ~13,270 | ~13,614 | ~21,806 | No | Yes | Yes |
| `slack-teams` | 14 | ~2,120 | ~2,474 | ~10,666 | Yes | Yes | Yes |
| `obsidian-filesystem` | 31 | ~8,071 | ~8,411 | ~16,603 | No (just over) | Yes | Yes |

What this means: the two larger pairs need more than 16K context, or a smaller reserve (fewer steps or shorter replies), or fewer tools per pair. On this 8 GB card, `qwen3:8b` does not fit fully in VRAM at 24K or 32K (see DECISIONS, seconds per trial). **Decision (21 Dec 2026): pair runs use 24K** (`--num-ctx 24576`; DECISIONS row 29), replacing 32K, which was measured and is slower. GitHub's `issue_read` (~1,309) and Jira's `jira_update_issue` (~1,809) are the largest single tools.
