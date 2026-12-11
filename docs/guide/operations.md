# Operations

## Where it runs

| Piece | Where | Owned by |
|---|---|---|
| The service | the homelab mini, `~/translation-service` (a checkout of this repo), container `translation-service` | this repo |
| Its TLS name | Caddy node `translate.tail6d0ed4.ts.net`, network `translation_ui` | agentic-ai-homelab `infra/reverse-proxy/Caddyfile` |
| The gateway and its aliases | LiteLLM on the mini, network `litellm_default` | agentic-ai-homelab `infra/litellm/config.yaml` |
| The engine | `vllm-translate` on the DGX, `:8005`, FP8, the plain-chat template from `vllm/` | chipi/infra `infra/ai/vllm/translate` |
| The editor | prod-vllm on the DGX, `:8003` (shared with the chat's `assistant`) | chipi/infra |

The DGX serves the engine only in GPU modes `prod` and `ollama`; in any other mode the gateway falls back to
`translate-cloud`.

## Deploy

On the mini:

```sh
cd ~/translation-service
git pull --ff-only
docker compose up -d --build
curl -s https://translate.tail6d0ed4.ts.net/health        # {"status":"ok"}
```

`.env` (mode 600, gitignored) holds `GATEWAY_KEY`, the LiteLLM key aliased `translation-service`, limited to the three
translate aliases with a budget of $5. `.env.example` lists what it needs.

A restart loses running jobs; it takes a few seconds.

## Verify

```sh
make live-check          # the sample document through the real gateway into de, ja, sr
make glossary-check      # eight glossary sentences, and the editor's repairs
```

Both need `GATEWAY_KEY` in the environment (`set -a; . ~/.config/translation-service/gateway.env; set +a` on the X3).
They cost nothing on the DGX; they reach the cloud fallback only if the DGX engine is down.

## Roll back

- **The service:** `git checkout <previous commit> && docker compose up -d --build` on the mini.
- **The engine** (FP8 back to bf16): as `ops` on the DGX, in `/home/ops/chipi-infra/infra/ai/vllm/translate`,
  `docker compose -f docker-compose.yml -f docker-compose.bf16.yml up -d`. The bf16 weights stay on the DGX as the
  standby.
- **The editor:** set `EDITOR_MODEL=` (empty) in the compose file and restart: no repairs, the rest unchanged.

## Observe

- Every engine and editor call goes through LiteLLM under the `translation-service` key, so it counts against that
  key's budget and lands wherever the gateway logs (Langfuse); tracing of the service's calls has not been checked yet.
- The answer's report names the engine endpoint that answered and counts fallbacks.
- The Grafana alert `dgx-translate-down` fires when the DGX engine stops answering.

## The engine's chat template

TranslateGemma's own chat template takes only structured language-code messages and refuses a plain chat message,
which a cloud fallback cannot send. `vllm/translategemma_plain_chat.jinja` renders a plain user message into the same
tokens as the model's raw prompt (checked 425/425 offline, and 20/20 served with identical tokens and outputs:
`scripts/template_check.py`, `scripts/chat_vs_completions.py`). chipi/infra mounts it as vLLM's `--chat-template`.
Change it here, re-run both checks, then update chipi/infra.
