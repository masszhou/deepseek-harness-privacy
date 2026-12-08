# Cheatsheet: daily operations

English | [中文](operations.zh.md)

Commands for running Cells after the setup in [start a Cell](cell.md): starting and stopping, opening a Cell's Web UI, logs, upgrades, keys, backups, and common failures.

## Start everything after a restart

Podman starts no container when the machine starts. Start the services before the Cells:

```sh
podman machine start
(cd ~/runtime-services/litellm && podman-compose up -d)
(cd ~/runtime-services/egress-proxy && podman-compose up -d)
for c in ~/runtime-cells/*/; do [ -f "$c/compose.yaml" ] && (cd "$c" && podman-compose up -d); done
podman ps --format '{{.Names}}  {{.Status}}'
```

Then check that every Cell network is still internal; each line must end in `true`. The [manual security check](security-check.md) checks one Cell in full.

```sh
for n in $(podman network ls --format '{{.Name}}' | grep '^net-'); do echo "$n $(podman network inspect "$n" --format '{{.Internal}}')"; done
```

## Open a Cell's Web UI

Each Cell serves its Web UI on its own `DSH_PORT` at `127.0.0.1`. List the address of every Cell:

```sh
for c in ~/runtime-cells/*/; do [ -f "$c/.env" ] && echo "$(basename "$c")  http://127.0.0.1:$(sed -n 's/^DSH_PORT=//p' "$c/.env")/"; done
```

Open a Cell's address in the browser, or bookmark it. The browser stays signed in to that Cell for 30 days, also after the Cell restarts. Signing in to one Cell keeps you signed in to the others, so each Cell can stay open in its own tab.

The first time, after 30 days, or in another browser, the page answers `401`. Sign in with the login URL of that Cell's current process; the URL carries a token that changes each time the container starts. This command opens it in the default browser without printing the token:

```sh
CELL_NAME=project-a
open "$(podman logs "${CELL_NAME}_dsh_1" 2>&1 | grep -o 'http://127\.0\.0\.1:[0-9]*/?token=[^ ]*' | tail -1)"
```

Use `127.0.0.1`, not `localhost`: the browser keeps separate sign-ins for the two names.

## Stop

```sh
cd ~/runtime-cells/<cell> && podman-compose down   # removes the container; data stays in the mounts
podman machine stop                                # stops every container and the VM
```

Never run `podman-compose down -v` in `~/runtime-services/litellm`: it deletes the `pgdata` volume with all virtual keys and usage records.

## Logs

```sh
cd ~/runtime-cells/<cell> && podman-compose logs -f
cd ~/runtime-services/litellm && podman-compose logs -f litellm
podman exec service-egress-proxy_egress-proxy_1 pebble logs squid   # every forwarded and refused request
```

## Upgrade the fork

```sh
cd ~/runtime-images/dsh-privacy
git switch master && git pull --ff-only
git describe --tags
git diff --stat ORIG_HEAD -- docs/upgrade-guide container
```

Read each upgrade guide that the pull added and compare the templates in `container/` with your copies; a Cell's `compose.yaml` and the service files do not change by themselves. Then [build the image](host-setup.md#build-the-image) and recreate each Cell:

```sh
cd ~/runtime-cells/<cell> && podman-compose down && podman-compose up -d
```

## Change models or LiteLLM secrets

After editing `config.yaml` or `secrets/proxy.env`, recreate LiteLLM:

```sh
cd ~/runtime-services/litellm && podman-compose up -d --force-recreate litellm
```

Add a new model to each virtual key that may use it, and add its model ID to the provider in DSH Settings → Models.

## Replace a virtual key

1. In the LiteLLM UI, create a new key for the Cell ([settings](litellm.md#create-a-virtual-key-for-a-cell)).
2. In DSH Settings → Models, enter the new key as API key of both LiteLLM providers.
3. Delete the old key in the LiteLLM UI.

Replace a key at once when it appears in a chat, a log, a screenshot, or a commit.

## Back up

```sh
B=~/runtime-backups/$(date +%F) && mkdir -p "$B" && chmod 700 "$B"
podman exec service-litellm_postgres_1 pg_dump -U litellm litellm > "$B/litellm.sql"
cp -R ~/runtime-services/litellm/config.yaml ~/runtime-services/litellm/secrets "$B/"
tar -czf "$B/cells.tgz" -C ~/runtime-cells .
```

The backup contains the master key and every Cell's virtual key; keep it outside every Cell. Projects stay in their own Git repositories. Instead of backing up the ChatGPT tokens, [sign in again](litellm.md#sign-in-to-chatgpt).

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `127.0.0.1:4000` does not answer right after a start | LiteLLM needs about a minute; wait for `/health/liveliness` to return 200 |
| The Cell cannot resolve `litellm` or `egress-proxy` | The Cell's network is missing from that service's `compose.yaml`; add it and run `podman-compose up -d` there |
| A Cell's Web UI answers 401 | The browser has no valid sign-in for that address; [open the Cell's login URL](#open-a-cells-web-ui) again |
| The proxy answers 403 | The address is private, loopback, or the host; the proxy refuses it on purpose |
| `git clone git@…` fails | SSH has no route out of the Cell; use an HTTPS remote |
| A tool ignores the proxy | Configure it from `HTTPS_PROXY`; Node needs `NODE_USE_ENV_PROXY=1`, curl the lowercase `http_proxy` |
| DSH gets 404 from a Claude model | The Anthropic Messages base URL is `http://litellm:4000`, without `/v1` |
| `key_model_access_denied` | The model is missing from the Cell's virtual key; edit the key in the LiteLLM UI |
| `device-code login needs a human` | Stop LiteLLM, [sign in to ChatGPT](litellm.md#sign-in-to-chatgpt) again, start LiteLLM |
| `Failed to write ChatGPT auth file` | The volume is not owned by UID 65532; repeat the `chown` command from the sign-in |
| Claude returns 401 or a billing error | The API key belongs to a Claude Console organization without credit |
| The Cell does not start: `set CELL_NETWORK in .env` | The `.env` predates the network template; follow the [network upgrade guide](../upgrade-guide/v0.2.3-alpha.2/privacy-runtime-cell-network/guide.md) |
