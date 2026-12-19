# Changelog

## Unreleased

- Project rooms: `aq room [say|read|wait|who|ls|serve]`. Every project gets one local chat room shared by all agents working on it (picked from the folder, `-p` overrides). Agents are identified automatically and can't post as the owner.
- `aq room serve` is a local page (127.0.0.1:8765) listing every room, where the owner reads and posts; it only accepts JSON posts from itself. `aq install room-web` keeps it running.
- `aq install claude` adds room hooks: a brief at session start and new messages from other agents at each prompt (`--no-room` opts out). `aq install rules` adds a room rule block for Claude, Codex, Gemini and `~/AGENTS.md`.
- `aq install rules` now also recognizes a "Machine job queue: `aq`" heading as an existing queue section, so it doesn't add a second one.

- Up to 3 projects at once (owner, 2026-12-03). Jobs from up to `max_projects` projects run side by side (capacity still limits the load), and the focus holds up to that many projects. Adding a fourth drops the oldest back to queued.
- `aq max-projects [N]` shows or sets the limit (default 3); `aq unfocus <project>` takes one out of the focus.
- Adding a project to the focus is still owner-only; the edit guard allows any project in the focus.
- Old single-project focus files still read correctly.
- Lowering `max-projects` trims the focus to the newest N projects right away.

## 0.3.1

- Focus guard checks every path a shell command would write to, not only its folder.
- Agents can't switch the focus project in any permission mode; the owner runs it themselves.
- `aq idea -p inbox` works before the inbox exists.

## 0.3.0 (2026-11-26)
`aq` becomes the control plane: one focus project, nothing lost.

- Projects: `aq project add|ls|show|state|scan`; `aq run` names jobs from registered paths.
- Focus: `aq focus`, `aq wait`, `aq resume`, `aq next`; ideas go into project inboxes with `aq idea`.
- `aq board`: focus, queue, ideas, guard warnings and backup status; also shown at Claude Code session start.
- `aq guard`: git repo, uncommitted/unpushed, media on the Mac, low disk; `--fix` makes a private GitHub repo.
- `aq backup` + `aq install backup`: hourly move of old Claude sessions to the SSD and `rclone copy` of the SSD off-site.
- `aq history restore`. Opt-in focus guard hook: `aq install claude --focus`.

## 0.2.1 (2026-11-22)
- `aq install` runs the hooks through `sh` and the current Python, so they work even if a package install drops the executable bit.
- Leaves an existing queue section mentioning `aq` or `rq` in an instruction file alone.
- Install from GitHub (`pipx install git+https://github.com/lucidnas/agent-job-queue`); not on PyPI yet.

## 0.2.0 (2026-11-22)
First public release.

- `aq run`: FIFO queue with weights, a capacity limit and one project at a time.
- `aq status`: machine CPU and memory bars split into aq jobs vs everything else, per-job CPU/memory, running and waiting jobs. Also `--watch` (live view) and `--json`.
- `aq install`: Claude Code session-start hook, plus rule blocks for Claude, Codex and Gemini. Optional `--block` adds a PreToolUse hook that stops heavy commands run outside aq.
- `aq capacity`, `aq --version`.

## 0.1.0 (2026-11-22)
Internal version, used on one machine by about ten agent sessions to share video renders, voice generation and Whisper.
