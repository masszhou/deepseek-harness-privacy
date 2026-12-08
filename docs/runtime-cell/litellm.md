# Cheatsheet: LiteLLM gateway

English | [中文](litellm.zh.md)

One-time LiteLLM setup: secrets, ChatGPT sign-in, and the model list, then a virtual key per Cell. LiteLLM holds every real provider credential; a Cell holds only its own virtual key. Previous: [host setup](host-setup.md). LiteLLM first starts together with the first Cell in [start a Cell](cell.md).

## Copy the service files

```sh
cd ~/runtime-images/dsh-privacy
cp -R container/services/litellm container/services/egress-proxy ~/runtime-services/
cd ~/runtime-services/litellm
cp config.example.yaml config.yaml
cp secrets/proxy.env.example secrets/proxy.env
cp secrets/db.env.example secrets/db.env
chmod 700 secrets && chmod 600 secrets/*.env
```

## Fill in the secrets

```sh
openssl rand -hex 32   # 1: master key, written as sk-<value>
openssl rand -hex 32   # 2: salt key
openssl rand -hex 32   # 3: database password
```

| File | Variable | Value |
|---|---|---|
| `secrets/proxy.env` | `LITELLM_MASTER_KEY` | `sk-` and value 1; also the admin UI password |
| `secrets/proxy.env` | `LITELLM_SALT_KEY` | value 2 |
| `secrets/proxy.env` | `DATABASE_URL` | `postgresql://litellm:<value 3>@postgres:5432/litellm` |
| `secrets/proxy.env` | `ANTHROPIC_API_KEY` | a Claude Console API key, for `anthropic/` models |
| `secrets/proxy.env` | `CHATGPT_DEFAULT_INSTRUCTIONS` | a short neutral system prompt, described below |
| `secrets/db.env` | `POSTGRES_PASSWORD` | value 3 |

LiteLLM encrypts the credentials it stores with the salt key, so keep the salt key unchanged after the first start. PostgreSQL applies `POSTGRES_PASSWORD` only when it creates an empty data volume; a later edit does not change the database password.

When a request to a `chatgpt/` model has no `instructions`, LiteLLM sends its built-in Codex CLI system prompt. A non-empty `CHATGPT_DEFAULT_INSTRUCTIONS` replaces that prompt.

## Sign in to ChatGPT

Run once before the first start of LiteLLM. The `litellm-chatgpt-auth` volume holds the OAuth tokens; it is never mounted into a Cell.

```sh
podman volume create litellm-chatgpt-auth
podman run --rm --user 0:0 -v litellm-chatgpt-auth:/tokens/chatgpt \
  --entrypoint /bin/sh ghcr.io/berriai/litellm:v1.112.2 \
  -c 'chown 65532:65532 /tokens/chatgpt && chmod 700 /tokens/chatgpt'
podman run --rm -it --user 65532:65532 -e CHATGPT_TOKEN_DIR=/tokens/chatgpt \
  -v litellm-chatgpt-auth:/tokens/chatgpt --entrypoint python ghcr.io/berriai/litellm:v1.112.2 \
  -c 'from litellm.llms.chatgpt.authenticator import Authenticator; Authenticator().get_access_token()'
```

Open the printed URL and enter the device code. If ChatGPT refuses the code, turn on device code authorization in ChatGPT Settings → Security. LiteLLM refreshes the tokens itself. Repeat the last command only after LiteLLM logs `device-code login needs a human`, with LiteLLM stopped, and never run two LiteLLM instances on the same volume.

Every Cell shares the one ChatGPT subscription and its usage limits. Check that OpenAI's terms permit this use for your account.

## Choose the models

Each `model_list` entry in `config.yaml` maps the model ID that DSH sends to a provider model. A `chatgpt/` entry needs `mode: responses`; an `anthropic/` entry reads its key from the environment.

```yaml
model_list:
  - model_name: gpt-6.2-sol
    litellm_params:
      model: chatgpt/gpt-6.2-sol
    model_info:
      mode: responses
  - model_name: claude-sonnet-5-5
    litellm_params:
      model: anthropic/claude-sonnet-5-5
      api_key: os.environ/ANTHROPIC_API_KEY
```

Write keys only as `os.environ/<NAME>`, never as values. `/v1/models` lists every configured model, but the provider may still refuse one; test each model once.

## Create a virtual key for a Cell

LiteLLM must be running ([start a Cell](cell.md#start-the-services)). Open `http://127.0.0.1:4000/ui`, sign in as `admin` with the master key, and choose Virtual Keys → Create New Key.

| Setting | Value |
|---|---|
| Key Name | `cell-<cell>` |
| Models | the model IDs this Cell may use |
| Key Type | AI APIs, not Full Access |
| Max Budget and reset | a monthly limit if wanted |

LiteLLM shows the key only once. After creating it, check that Allowed routes shows `llm_api_routes`. A budget limits LiteLLM's own spend accounting; it does not change ChatGPT subscription limits or the Claude Console bill.

## Test from the Mac

```sh
read -rs 'LITELLM_API_KEY?Virtual key: '; export LITELLM_API_KEY; echo
curl -sS http://127.0.0.1:4000/v1/models -H "Authorization: Bearer $LITELLM_API_KEY"
curl -sS http://127.0.0.1:4000/v1/responses -H "Authorization: Bearer $LITELLM_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"gpt-6.2-sol","input":[{"role":"user","content":"Reply with Hello"}]}'
curl -sS http://127.0.0.1:4000/v1/messages -H "Authorization: Bearer $LITELLM_API_KEY" \
  -H 'anthropic-version: 2023-06-01' -H 'Content-Type: application/json' \
  -d '{"model":"claude-sonnet-5-5","max_tokens":64,"messages":[{"role":"user","content":"Reply with Hello"}]}'
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:4000/key/list \
  -H "Authorization: Bearer $LITELLM_API_KEY"      # 403: the key has no admin access
```

`read -rs` is zsh syntax; it keeps the key out of the terminal and the shell history. Never paste a key into a chat, a document, or a screenshot; [replace a key](operations.md#replace-a-virtual-key) that appeared in one.
