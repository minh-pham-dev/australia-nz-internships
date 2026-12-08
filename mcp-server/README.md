# MCP server for the listings

Lets Claude Code (or any MCP client) query `data/listings.yml` directly, e.g.
"which NZ engineering programs accepted international students last round?"

| Name | Kind | What it does |
|---|---|---|
| `search_listings` | tool | Filter by `category`, `country` (AU/NZ), `status`, `international`. Returns a short list. No matches = `[]`, not an error. |
| `get_listing` | tool | The full entry for one company (case-insensitive exact name). |
| `listings://catalogue` | resource | The valid filter values and program counts. Read it first to know what exists. |

## Setup (once, from the repo root)

```bash
python3 -m venv .venv
.venv/bin/pip install -r mcp-server/requirements.txt
```

Then start `claude` in the repo. It reads `.mcp.json` and asks you to approve the
`internship-listings` server. Check it with `/mcp`.

This folder has its own `requirements.txt` because it needs the `mcp` library.
`scripts/` still uses only `yaml`.

## Errors

Tool errors come back with `isError: true` and a JSON body:

```json
{"errorCategory": "validation | not_found | internal", "isRetryable": false, "message": "..."}
```

`validation` lists the allowed values, and `not_found` suggests similar company names,
so the client can fix the call. If the listings file can't be read, the resource raises
a real protocol error instead of returning data.

Set `LISTINGS_PATH` to point the server at another copy of the file (e.g. for testing).
