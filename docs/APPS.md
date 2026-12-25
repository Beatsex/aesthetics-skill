# Use it in other apps

Needs [uv](https://docs.astral.sh/uv/) and git. Clone the repository to a place where it can stay, then:

```bash
uv run src/install_apps.py                  # every app that is found
uv run src/install_apps.py codex opencode   # only these: codex opencode antigravity grok
```

It builds the index if it is missing, copies the skill to `~/.agents/skills/aesthetics-director` and adds an
`aesthetics-wiki` server to each app's config. A changed config file is backed up to `<name>.bak`. A file it cannot edit
safely (for example JSON with comments) is left alone and the entry to add is printed. Restart the app afterwards.

| App | Config it edits | Checked |
| --- | --- | --- |
| Codex CLI and IDE extension, ChatGPT desktop app | `~/.codex/config.toml` | Codex CLI lists the server; no chat run |
| OpenCode | `~/.config/opencode/opencode.json` | connects and finds the skill; no chat run |
| Grok Build | `~/.grok/config.toml` | connects, 6 tools, finds the skill; no chat run |
| Antigravity | `~/.gemini/config/mcp_config.json` | written from the docs, not run |

Checked on Linux on 2026-12-25. Not run on Windows or macOS.

To update, `git pull` and run the script again. To remove, delete the `aesthetics-wiki` entry from the config and the
skill folder.

## Any other app with local MCP servers

Cursor, Claude Desktop and others take the same stdio command (absolute paths):

```
uv run --project /ABS/PATH/aesthetics-skill python /ABS/PATH/aesthetics-skill/src/server.py
```

## Not supported: ChatGPT in the browser and on phones, grok.com

These only connect to MCP servers reachable over the internet. This server runs on your machine only, on purpose
(see [SECURITY.md](SECURITY.md)).
