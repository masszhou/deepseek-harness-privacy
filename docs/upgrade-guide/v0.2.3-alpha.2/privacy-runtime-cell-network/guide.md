---
kind: upgrade-guide
description: "The Runtime Cell template requires `CELL_NETWORK`, an internal Podman network, and the shared egress proxy and LiteLLM services; a Cell started from the old `.env` fails to start, and a Cell reaches the internet only through the proxy."
---
# Runtime Cells use an internal network, an egress proxy, and LiteLLM

English | [中文](guide.zh.md)

## Change

The previous [Cell template](../../../../container/runtime-cell/compose.yaml) used `network_mode: pasta`: a Cell reached the internet directly and also reached macOS loopback services through `host.containers.internal` and other Cells' published ports. The template now joins only the network named by `CELL_NETWORK` in the Cell's `.env`, which must be created with `podman network create --internal`. On that network, the [egress proxy](../../../../container/services/egress-proxy/compose.yaml) forwards HTTP and HTTPS to public addresses only, and [LiteLLM](../../../../container/services/litellm/compose.yaml) serves models as `http://litellm:4000`. The template sets `HTTP_PROXY`, `HTTPS_PROXY`, their lowercase forms, `NO_PROXY`, and `NODE_USE_ENV_PROXY`.

This affects every Cell created from the template. `podman-compose up` stops with `set CELL_NETWORK in .env` until the variable exists. Model providers that a Cell reached directly, through the host, or over a protocol other than HTTP and HTTPS are unreachable; Git over SSH stops working.

## Migration

1. Prepare both services as described in [Prepare the services](../../../../README.md#prepare-the-services).
2. For each Cell, create its network, for example `podman network create --internal net-project-a`, and add `CELL_NETWORK=net-project-a` to the Cell's `.env`.
3. List the network under `networks:` in `~/runtime-services/litellm/compose.yaml` and `~/runtime-services/egress-proxy/compose.yaml`, then run `podman-compose up -d` in both directories.
4. Copy the new `container/runtime-cell/compose.yaml` into the Cell directory and run `podman-compose up -d` there. A Cell whose data is still in `./state/dsh` first moves it as step 2 of the [mounts upgrade guide](../privacy-runtime-cell-mounts/guide.md) describes.
5. In the Web UI, point each model provider at LiteLLM with the Cell's virtual key: `http://litellm:4000/v1` for OpenAI Responses models or `http://litellm:4000` for Anthropic Messages models. Change Git remotes that use SSH to HTTPS.
6. Confirm the setup: `podman network inspect net-project-a --format '{{.Internal}}'` prints `true`, and inside the Cell `curl -sI https://registry.npmjs.org/` succeeds while `curl -sI http://host.containers.internal:4000/` is refused by the proxy.
