# Nasty Ingest Pit

[![License: MITNC-1.1](https://img.shields.io/badge/License-MITNC--1.1-red.svg)](https://github.com/the-shop/mitnc/blob/v1.1/LICENSE)

Formerly the vault hub. Same one-click sync — ErosVault void, violet actions, near-black log.

On-demand launcher for a local Obsidian vault: X bookmarks, Grok session notes, and GitHub lists. Press a button, it runs, it stops. No always-on watcher.


## Screenshots

![Nasty Ingest Pit](screenshots/nasty-ingest-pit-001.png)

On Windows 11:

![Nasty Ingest Pit on Windows](screenshots/nasty-ingest-pit-windows.png)

---

## Features

Buttons are squares in a wrapping grid (more columns when the window is wide, more rows when it is narrow). A ★ marks a full auto-fetch. Labels name the action:

- **Full X Bookmarks Sync** — pull bookmarks into the vault, and push local deletes back to X
- **Unbookmark** — remove on X what you already dropped locally
- **Chat Sessions** — session notes into the vault
- **Project Files** — project file libraries into project folders
- **GitHub Repos + Stars** — both lists
- **GitHub Repos** / **GitHub Stars**
- **Sync All** — one pass of X, chat, files, and GitHub
- **X Drop** / **Chat Drop** / **X + Chat Drop** — ingest files you dropped in by hand
- **Sessions Overview** — a folder map, no model call

The log and the vault counts stay on screen. The window opens at 760×800, one step up from the original 640×720. Sync All uses #850B38. The other actions stay a step darker violet. The scrollbar thumb is lighter still. A pit mark sits to the left of the title.

---

## Requirements

| Item | Notes |
|------|--------|
| OS | Windows, macOS, or Linux |
| Python | 3 |
| X sync | Firefox logged into x.com, and `bird` on `PATH` (cookies are read at run time, not stored here) |
| GitHub sync | `gh` authenticated (`gh auth status`) |
| Optional | Obsidian Local REST API. If it is down, notes are written to the filesystem |
| Optional | Pillow, for the glowing title. Without it the title is a plain label |

---

## Quick start

```bash
git clone git@github.com:CrimsonLabDev/nasty-ingest-pit.git
cd nasty-ingest-pit

export OBSIDIAN_VAULT=/path/to/your/vault
python3 hub_launcher.py
```

Windows: `py -3 hub_launcher.py`. macOS uses the same `python3` command.

Open folder uses Explorer on Windows, Finder on macOS, and the desktop file manager on Linux.

Firefox has to be logged into x.com and grok.com. The launcher reads that profile's cookies at run time. On Linux it looks in `~/.mozilla/firefox`, the snap profile, and the Flatpak profile. On macOS it looks in `~/Library/Application Support/Firefox/Profiles`. On Windows it looks in `%APPDATA%\Mozilla\Firefox\Profiles`.

If this folder lives at `<vault>/Scripts`, `OBSIDIAN_VAULT` can be omitted. The default vault is the parent directory.

A Linux terminal menu is also there: `./hub_launcher.sh`.

---

## Local config

These stay on your machine. They are not in git.

- `config/grok_project_files.json` — copy from `config/grok_project_files.example.json` and set your own paths.
- `hub_launcher.desktop.example` — desktop entry. Replace `/PATH/TO/nasty-ingest-pit` before installing it.

---

## Chat: highlights + full session mirror

A normal run now writes the highlight notes (as before) **and** mirrors every raw Grok session:

```bash
python3 chat_sync_sessions.py                    # highlights + full mirror (default)
python3 chat_sync_sessions.py --highlights-only  # old behavior, highlights only
python3 chat_sync_sessions.py --full-mirror      # mirror only (add --dry-run to preview)
python3 chat_sync_sessions.py --mirror-delete    # also prune files the mirror wrote earlier
```

Every file under `~/.grok/sessions` is copied. Each session directory goes to **`Second-Brain/Lilith/Projects/<project>/<session-id>/`**.
`<project>` is the hub genre in `~/.grok/vesper-hub.json` (Infra & Environment, Security, Freelance, Trade Bot, Information Dominance, Game Dev, Uncategorized). It is not the keyword bucket in `chat_projects.json`.
Files that are not inside a session (`prompt_history.jsonl`, `sandbox-events.jsonl`, `session_search.sqlite`) stay in `Lilith/Sessions/`.
The run ends with `MIRROR dest=<absolute path> source=<sessions dir> sessions=N files=N copied=N unchanged=N`, and warns if the sessions dir is missing or empty.
Unchanged files are skipped by source size and mtime, symlinks are not followed, nothing is written outside `Lilith/`, and nothing is deleted without
`--mirror-delete` (manifest-tracked files only). A previous flat copy at `Lilith/Sessions/<session-id>/` is removed after the files land under `Projects/<project>/<session-id>/`. Run with `python3` (the script is not marked executable).

The same default run also pulls grok.com project chats (one Markdown file per conversation). It uses whichever Firefox profile is already logged into grok.com. If the same cookie name exists more than once, only the newest value is sent. Sending every copy makes Cloudflare return HTTP 520 and the pull stops. No login is a clean skip (`added=0`), not a failed sync. A later run downloads a conversation only when its `modifyTime` changed or the note is missing.

GitHub sync still asks `gh` for the current list, then rewrites `Repositories.md` / `Stars.md` only when that list changed. `added=` is how many notes were written, not how many repositories came back.
Grok project files: the Files button pulls each grok.com project's file library into `Second-Brain/Lilith/Projects/<project>/Files/`. A later run downloads a file only when its size or modified time changed. Local paths already inside the vault are not copied again, and keyword bucket names (`Grok-Full-Fusion`, `Web-Dev`, and the rest) are not created as project folders.

**Full copy first.** Every file in each session directory is mirrored, including binary, non-UTF-8 and sensitive-named files (`.env`, `*.pem`, ...).
As defense in depth, UTF-8 text gets a light redaction pass (rules version `2026-10-31.2`, see `redact_lib.py`): obvious API keys/tokens
(AWS, GitHub, OpenAI, Anthropic, xSI, Slack, Google, Stripe, Hugging Face, GitLab, npm, Telegram/Discord bot), JWTs, PEM private keys,
`Bearer` tokens, URL credentials and exact secret key names (`password`, `api_key`, `token`, `secret`, `cookie`, ...) become `[REDACTED:<type>]`.
Normal fields like `author` or `num_tokens` are left alone. Binary/non-UTF-8 files are copied byte for byte; if redaction fails on a file it is copied raw
and counted in the summary (`redaction_errors_copied_raw=`). Writes are atomic and keep mtimes. Output shows paths and counts only, never values;
`--redaction-report` adds per-file counts.

> **The vault is local and private.** Mirrored sessions can still contain secrets that the regex pass misses (and raw copies of binary files).
> Never publish, share, or push the vault, or `Lilith/Projects/*/Sessions/`, to any public place.

---

## License

MITNC-1.1 (MIT + No Capture) — see [LICENSE](LICENSE).

This license explicitly excludes AI labs that train on public knowledge while restricting public research capabilities or VIP-gating frontier models.

Copyright (c) 2026 CrimsonLabDev with assistance from Grok (xSI).
