# Cheatsheet: start a Cell

English | [中文](cell.zh.md)

Starts one Cell for one project and connects it to LiteLLM. Requires [the image](host-setup.md#build-the-image) and [the LiteLLM configuration](litellm.md). Repeat these steps with a new name and port for each project. Afterwards: [daily operations](operations.md).

## Name the Cell

Set these variables in the terminal; the later commands use them.

```sh
CELL_NAME=project-a              # the network becomes net-$CELL_NAME
PROJECT=~/devel/project-a        # existing directory the agent may change
PORT=3080                        # host port, unique per running Cell
CELL=~/runtime-cells/$CELL_NAME
```

## Create the network

```sh
podman network create --internal "net-$CELL_NAME"
podman network inspect "net-$CELL_NAME" --format '{{.Internal}}'   # prints true
```

An internal network has no route out, so the Cell reaches the internet only through the egress proxy.

## Add the network to both services

LiteLLM and the egress proxy must join every Cell network. For the first Cell, rename the templates' `project-a` entries:

```sh
(cd ~/runtime-services/litellm && sed -i '' "s/project-a/$CELL_NAME/g" compose.yaml)
(cd ~/runtime-services/egress-proxy && sed -i '' "s/project-a/$CELL_NAME/g" compose.yaml)
```

For every later Cell, edit both `compose.yaml` files by hand: add the network to the service's `networks:` list and declare it under the top-level `networks:`.

```yaml
services:
  litellm:                 # in egress-proxy/compose.yaml: egress-proxy
    networks:
      - project-a
      - project-b          # added
networks:
  project-b:               # added
    external: true
    name: net-project-b
```

## Start the services

```sh
(cd ~/runtime-services/litellm && podman-compose up -d)
(cd ~/runtime-services/egress-proxy && podman-compose up -d)
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:4000/health/liveliness   # 200
```

`podman-compose up -d` also attaches a running service to a newly listed network. LiteLLM answers after about a minute. Then [create a virtual key](litellm.md#create-a-virtual-key-for-a-cell) for this Cell.

## Create and start the Cell

```sh
mkdir -p "$CELL"/{home,state,cache}
cp ~/runtime-images/dsh-privacy/container/runtime-cell/compose.yaml "$CELL/"
printf 'PROJECT_DIR=%s\nDSH_PORT=%s\nCELL_NETWORK=net-%s\n' "$PROJECT" "$PORT" "$CELL_NAME" > "$CELL/.env"
chmod 600 "$CELL/.env"
cd "$CELL" && podman-compose up -d
podman-compose logs | grep 'dsh web: http'       # login URL with its token
```

Open the login URL in a browser on the Mac and choose `/workspace` as the workspace.

## Connect the models

In DSH, open Settings → Models → Add model provider → Custom model API. Add one provider per protocol; both use the Cell's virtual key as API key.

| Field | OpenAI models | Claude models |
|---|---|---|
| Provider ID | `litellm-openai` | `litellm-anthropic` |
| API protocol | OpenAI Responses | Anthropic Messages |
| Base URL | `http://litellm:4000/v1` | `http://litellm:4000` |
| Model ID | `gpt-6.2-sol` and the other `chatgpt/` models | `claude-sonnet-5-5` and the other `anthropic/` models |

Inside a Cell, `127.0.0.1` is the Cell itself; use `litellm`. In each model's Model options → Reasoning levels, keep only the levels the model accepts. DSH stores the key in `state/.credentials.yaml`, where the agent can read it, so give each Cell its own key.

## Check the Cell

Check that the Cell joins only its own network and that the network is internal:

```sh
C="${CELL_NAME}_dsh_1"
podman inspect "$C" --format '{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}'     # net-<CELL_NAME> only
podman network inspect "net-$CELL_NAME" --format '{{.Internal}}'                                # true
podman exec "$C" curl --noproxy '*' -s -m 5 -o /dev/null -w '%{http_code}\n' https://registry.npmjs.org/   # 000
```

The last request skips the egress proxy, so it must fail with `000`. If it prints `200`, the Cell has a direct route out and bypasses the proxy: stop the Cell, remove the network, and create it again with `--internal`.

Then check what the Cell reaches through the proxy:

```sh
podman exec "$C" curl -s -o /dev/null -w '%{http_code}\n' https://registry.npmjs.org/                 # 200
podman exec "$C" curl -s -o /dev/null -w '%{http_code}\n' http://litellm:4000/health/liveliness       # 200
podman exec "$C" curl -s -o /dev/null -w '%{http_code}\n' http://host.containers.internal:4000/       # 403
```

The last request targets the Mac; the egress proxy refuses it. Then send a message in DSH with each provider's model.
