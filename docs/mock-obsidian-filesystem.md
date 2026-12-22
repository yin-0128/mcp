# Obsidian/filesystem mock: state rules

17 Dec 2026, by Claude. Server `obsidian-filesystem`, in `src/mock_servers/obsidian_filesystem.py`, checked by `tests/test_obsidian_filesystem_mock.py`. It serves the copied definitions unchanged (`definitions/obsidian/`: 15 tools; `definitions/filesystem/`: 16 tools), with tool keys `obsidian/<name>` and `filesystem/<name>`. Its snapshot id equals `toolsets/obsidian-filesystem.json` (tested). No real file is read or written: both the vault and the disk live in the trial's state. Tasks for this pair are in `tasks/dev/obsidian-filesystem/` (13, all verified by the owner), checked by `tests/test_obsidian_filesystem_tasks.py`.

The sample world (`SAMPLE_DATA`) is invented and overlaps on purpose: the vault and `/workspace` both hold a 15 December design review and a "Draft sitemap" to-do.

## State layout

```
now                                    fixed clock, "2026-12-17T12:00:00"; every write uses it
obsidian.files.<vault path>            note text, e.g. obsidian.files.Daily/2026-12-17.md
obsidian.mtimes.<vault path>           last modified (bookkeeping, see below)
obsidian.periodic.<period>             {folder, format}; only "daily" is enabled
filesystem.allowed                     ["/workspace"]
filesystem.dirs                        sorted list of directories (empty ones included)
filesystem.files.<absolute path>       file text
filesystem.mtimes.<absolute path>      last modified (bookkeeping)
```

File names contain dots, so a check path such as `obsidian.files.Daily/2026-12-17.md` relies on the path rule in `checks.get_path`: at each step, the longest key matching the rest of the path wins.

**Bookkeeping paths.** Every write sets the file's `mtimes` entry to `now`. Those changes are ignored by the unexpected-change rule (`VOLATILE`, passed by the runner), because the write itself shows in `files`. Writing to the wrong store still changes `files` there and fails.

## Write rules

**Obsidian** (paths are relative to the vault; a leading `/` is ignored)
- Letter case in paths is ignored, as on Windows and macOS (on Linux it would matter): `Reading List.md` opens `Reading list.md`. Existing folders and notes keep their spelling; new names are taken as given. This holds for every tool that takes a vault path. The filesystem server's `/workspace` stays case-sensitive.
- `obsidian_append_content`: adds the text exactly as given to the end of the note, creating it if needed.
- `obsidian_put_content`: creates or replaces the whole note.
- `obsidian_patch_content`:
  - `heading`: the target is a `::` path. A bare heading name is accepted if it matches exactly one heading. `append` inserts the text at the end of the section, before trailing blank lines. `prepend` inserts it right after the heading line. `replace` replaces the section body.
  - `block`: the target is a `^id` at the end of a line. `append` adds the text after that line, `prepend` adds it before, and `replace` replaces the line but keeps `^id`.
  - `frontmatter`: the content is read as JSON when possible. `replace` sets the field. `append` adds the value to a list field.
- `obsidian_delete_file`: needs `confirm: true`. A folder path deletes everything in it.

**Filesystem** (absolute paths, or paths relative to `/workspace`; anything resolving outside is refused)
- `write_file`: create or overwrite; the parent directory must exist.
- `append_file`: append exactly as given; creates the file; the parent must exist.
- `edit_file`: each edit replaces the first exact match. If there is none, a run of lines that match once leading and trailing spaces are ignored is replaced, keeping the first line's indentation. If any edit fails, nothing is written. `dryRun` returns the diff only.
- `create_directory`: creates the directory and any missing parents.
- `move_file`: moves a file or a whole directory. The destination must not exist and its parent must.
- `copy_file`: files only, never overwrites.

## Reads and searches

- **Obsidian listings:** folders are shown as `Name/`.
- `obsidian_simple_search`: case-insensitive substring match. Results come in path order, with the context around each match.
- `obsidian_complex_search`: JsonLogic `var`, `and`, `or`, `!`, `==`, `!=`, `<`, `>`, `<=`, `>=`, `in`, `glob` and `regexp`, over `path`, `content`, `frontmatter`, `tags` and `stat`. Other operators are refused.
- **Tags:** frontmatter `tags` plus inline `#tag` (not in headings or code blocks). The match is exact.
- **Periodic notes:** `Daily/<YYYY-MM-DD>.md`. Other periods answer "not enabled".
- `obsidian_get_recent_changes`: newest `mtimes` first.
- `search_files`: the glob is matched against the path relative to `path`. `*` stays inside one level and `**/` crosses levels. Exclude patterns follow the real server's description.
- `read_media_file`: returns `{"mimeType", "data"}` as JSON text, not an image or resource block. This is a simplification, because the runner passes only text to the model.

## Errors

Both real servers report failures with isError, and so does the mock. Obsidian messages start with `Caught Exception. Error:` and filesystem messages with `Error:`, as in the real servers. A failed call changes nothing. A JsonLogic rule the mock cannot evaluate returns an Obsidian error, not a crash.
