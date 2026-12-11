# Getting started

The service runs on the homelab mini and answers on the tailnet at **`https://translate.tail6d0ed4.ts.net`**. It
needs no login: being on the tailnet is the access control. Pick the way your harness talks to tools.

## Claude Code

```sh
claude mcp add --transport http --scope user translation https://translate.tail6d0ed4.ts.net/mcp
claude mcp list          # translation: ... - Connected
```

Then ask in plain words: *"Translate docs/intro.md into German"*, or *"translate this into Japanese"* with the text
pasted. The agent passes the whole text in one `translate` call; it does not split or stitch anything itself.

## opencode

Add a remote MCP server to `~/.config/opencode/opencode.json`:

```json
{
  "mcp": {
    "translation": { "type": "remote", "url": "https://translate.tail6d0ed4.ts.net/mcp", "enabled": true }
  }
}
```

## Open WebUI

Two ways, both set up on the homelab's Open WebUI by `apply-ui-config.py` in agentic-ai-homelab:

- **The Translate model** in the model picker. A preset over the `assistant` model with only the translation tool,
  native tool calling, and a prompt that returns the service's translation **verbatim**. Pick it, paste the text,
  say the target language. This is the one to use when you want exactly what the engine produced.
- **The translation tool on the other models** (`assistant`, Chat). Useful when translation is one step of a
  conversation. Chat uses Open WebUI's legacy tool mode (it needs it for web search), and in that mode the model
  rewrites tool output in its own words, so for a faithful translation use the Translate model.

To add it to another Open WebUI by hand: *Admin Settings → External Tools → add*, type **MCP (Streamable HTTP)**, URL
`https://translate.tail6d0ed4.ts.net/mcp`, no auth.

## LibreChat

In `librechat.yaml`:

```yaml
mcpServers:
  translation:
    type: streamable-http
    url: https://translate.tail6d0ed4.ts.net/mcp
    timeout: 600000
```

LibreChat refuses private addresses unless listed: add the host and its tailnet IP with `:443` to
`mcpSettings.allowedAddresses`.

## Plain HTTP

```sh
curl -s https://translate.tail6d0ed4.ts.net/v1/translate \
  -H 'Content-Type: application/json' \
  -d '{"text": "# Hello\n\nThe launch window opens on Tuesday.", "target": "de"}' | jq -r .translation
```

The OpenAPI description is at [`/openapi.json`](https://translate.tail6d0ed4.ts.net/openapi.json) and the
interactive docs at [`/docs`](https://translate.tail6d0ed4.ts.net/docs) (tailnet only).

## What comes back

```json
{
  "job_id": "3f9c...",
  "status": "done",
  "translation": "# Hallo\n\nDas Startfenster öffnet sich am Dienstag.",
  "report": { "source": "en", "source_detected": true, "units": 1, "failed": [], "engines": {"http://100.69.49.126:8005/v1": 1}, "...": "..." }
}
```

A long document may answer `"status": "running"` instead. Call `translation_result` with the `job_id` (or
`GET /v1/jobs/{job_id}`) until it is done. [Usage](usage.md) explains each mode; the [reference](reference.md) lists
every parameter and report field.
