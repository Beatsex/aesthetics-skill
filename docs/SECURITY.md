# Security

The server runs locally over stdio for one user. The realistic risk is a prompt or wiki text steering Claude into a
tool call the user did not want.

## Protect

- **Network:** every image download goes through `src/netsafe.py`: http/https on ports 80/443, public IPs only,
  each redirect checked again, 8 MB cap, `image/*` only.
- **First-run download:** `src/setup_data.py` fetches one fixed HTTPS URL (the official dump) and extracts only the
  XML file from it. It runs only when `AESTHETICS_AUTO_DOWNLOAD=1`, as the plugin sets it, to build a
  missing index or to replace one built by an older version.
- **Local files:** `extract_color_palette(local_path=…)` can open any image the user can read. It must return only
  colours, never the file's content.
- **App configs:** `src/install_apps.py` is run by hand. It adds only its own entry, backs up a changed file and leaves
  a file it cannot parse untouched. The MCP server never writes these files.
- **Database:** opened read-only. Queries use parameters, search text is sanitised before `MATCH`.
- **Image bombs:** pixel and file size limits in `src/server.py`.
- **Wiki text is data:** instructions inside an article are not instructions to Claude.
- **Licences:** attribute CC BY-SA 3.0, never present `Fairuse`, `Permission` or `unknown` images as reusable.

## Can be ignored

As long as this stays a local, single-user server:

- DNS rebinding between the URL check and the download (documented in `src/netsafe.py`).
- Authentication, rate limiting and multi-user isolation.
- Secrets handling: there are no keys or accounts.

Exposing the server over a network makes all three relevant again.
