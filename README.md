# DeepSeek Harness

English | [中文](README.zh.md)

DeepSeek Harness (`dsh`) is an open-source agent harness developed by [DeepSeek AI](https://deepseek.com).

It is built on an **everything-is-a-plugin** architecture and powered by [Cordis](https://github.com/cordiverse/cordis), whose design is described in [_A Programming Paradigm for Spatiotemporal Composability_](https://arxiv.org/abs/2608.25512).

Documentation: [https://deepseek-harness.github.io/deepseek-harness/](https://deepseek-harness.github.io/deepseek-harness/)

Community, contribution, and citation information lives in the [upstream repository](https://github.com/deepseek-ai/deepseek-harness).

## Privacy fork

This repository is a privacy fork of DeepSeek Harness for running the DSH Web UI as a **Runtime Cell**: one container per project, in which the agent works with full access while the host, the LAN, and the real model credentials stay outside. The fork adds two things to upstream: privacy patches that remove data uploads, and container templates that run each project in its own Cell. It follows upstream releases every one to two months; [the sync reports](docs/fork-sync/README.md) record each evaluated release.

### Runtime Cell architecture

```text
macOS host ── browser at 127.0.0.1:<DSH_PORT>
└─ rootless Podman VM
   ├─ Cell project-a ──┐ internal network net-project-a, no route out
   │  /workspace, home, state, cache
   ├─ Cell project-b ──┤ internal network net-project-b
   ├─ LiteLLM ─────────┼─> model providers; holds the real keys
   │  └─ PostgreSQL    │   virtual keys and usage
   └─ egress proxy ────┴─> public internet only
```

- **Files stay outside.** A Cell mounts only its project directory and its own home, state, and cache. It runs rootless, without capabilities, and without the host home, host credentials, or container sockets.
- **Credentials stay outside.** Provider API keys and the ChatGPT sign-in stay in LiteLLM. Each Cell holds one revocable virtual key that can call model routes only.
- **The network stays outside.** A Cell's internal network reaches only LiteLLM and the egress proxy. The proxy forwards to public addresses and refuses the host, the LAN, and other Cells.
- **The agent is free inside.** DSH runs with Full access; the agent installs tools and plugins with npm, pnpm, uv, or mise, and they persist in the Cell.
- **What remains.** Anything a Cell can read, including its virtual key, can leave through the internet; keep data that must not leave out of the Cell.

| To | Read |
|---|---|
| Set up a host and start a Cell | [Cheatsheets](#cheatsheets) |
| Understand mounts, users, and access | [Persistent data and permissions](#persistent-data-and-permissions) |
| Let the agent install tools | [Install tools and plugins](#install-tools-and-plugins) |
| Check what a Cell can reach | [Network reachability](#network-reachability) |
| Verify that a Cell is isolated | [Manual security check](docs/runtime-cell/security-check.md) |
| Upgrade a Cell to a new fork release | [Fork releases](PRIVACY-FORK.md#releases) and the [upgrade guides](docs/upgrade-guide/v0.2.3-alpha.2/) |

### Privacy patches

The privacy patches disable nine bundle rows. See [PRIVACY-FORK.md](PRIVACY-FORK.md) for the full inventory, verification commands, and the upstream-merge checklist.

- **No conversation upload after feedback.** Upstream uploads the complete Session log to a DeepSeek collector when a user clicks Like or Dislike or sends `/feedback`, for every model provider. This fork never loads that uploader.
- **No feedback entry points.** The Like and Dislike buttons, the feedback dialog, and the `/feedback` command are absent from the Web UI.
- **No Session log on official API requests.** Requests to the official DeepSeek API carry neither the Session log nor the plugin package inventory, and Settings has no switch that turns the upload on.
- **Unchanged.** Desktop product analytics, which carries no message content, and the anonymous id header on DeepSeek provider requests stay as upstream.

## Developer preview

DeepSeek Harness is in _developer preview_ and iterating rapidly. **THERE WILL BE COMPATIBILITY-BREAKING CHANGES.**

Review the [safety notice](SAFETY.md) before running the project.

## Run

These steps build the [Runtime Cell architecture](#runtime-cell-architecture) under rootless Podman. [The Compose template](container/runtime-cell/compose.yaml) creates a Cell; [LiteLLM](container/services/litellm/compose.yaml) and [the egress proxy](container/services/egress-proxy/compose.yaml) are the services that every Cell shares.

### Cheatsheets

Command sequences for a macOS host, one topic per page:

- [Host setup and image build](docs/runtime-cell/host-setup.md): Podman, the folder layout, fork releases, and image versions.
- [LiteLLM gateway](docs/runtime-cell/litellm.md): secrets, ChatGPT sign-in, models, virtual keys, and tests.
- [Start a Cell](docs/runtime-cell/cell.md): the network, the services, the Cell directory, and model providers in DSH.
- [Daily operations](docs/runtime-cell/operations.md): restarts, logs, upgrades, key replacement, backups, and troubleshooting.
- [Manual security check](docs/runtime-cell/security-check.md): ordered checks with expected results for host access, mounts, file permissions, the network, and keys.

The sections below describe the same setup and what each part does.

### Build the image

Install rootless Podman and `podman-compose`. On macOS, start the Podman machine before building or starting a Cell. Run these commands in the fork checkout.

```sh
podman info --format '{{.Host.Security.Rootless}}'
podman build \
  --build-arg DSH_CLIENT_COMMIT_HASH="$(git rev-parse HEAD)" \
  --build-arg DSH_PRIVACY_GIT_DESCRIBE="$(git describe --tags --match 'dsh-v*-privacy.*' --long)" \
  -t localhost/dsh-privacy .
```

The first command should print `true`. The image builds DSH from the checked-out source and runs those artifacts. The host needs only the container tools.

### Prepare the services

Copy both services out of the fork checkout once, then fill in LiteLLM's model list and keys.

```sh
mkdir -p ~/runtime-services
cp -R container/services/litellm container/services/egress-proxy ~/runtime-services/
cd ~/runtime-services/litellm
cp config.example.yaml config.yaml
cp secrets/proxy.env.example secrets/proxy.env && cp secrets/db.env.example secrets/db.env && chmod 600 secrets/*.env
podman volume create litellm-chatgpt-auth
```

Edit `config.yaml` and the two `secrets/*.env` files. The services start together with the first Cell. Keys in `secrets/` stay on the host; a Cell receives only its own virtual key.

### Start a Cell

Choose an existing project directory that the agent may change. Use a distinct Cell directory, `DSH_PORT`, and internal network for each Cell. Run the setup from the fork checkout.

```sh
PROJECT=~/devel/project-a
CELL=~/runtime-cells/project-a
podman network create --internal net-project-a
mkdir -p "$CELL/home" "$CELL/state" "$CELL/cache"
cp container/runtime-cell/compose.yaml "$CELL/"
printf 'PROJECT_DIR=%s\nDSH_PORT=3080\nCELL_NETWORK=net-project-a\n' "$PROJECT" > "$CELL/.env"
```

List the Cell's network under `networks:` in both `~/runtime-services/litellm/compose.yaml` and `~/runtime-services/egress-proxy/compose.yaml`, following their `project-a` entries. Then start or update the services, and start the Cell. `podman-compose up -d` attaches a running service to a newly listed network.

```sh
(cd ~/runtime-services/litellm && podman-compose up -d)
(cd ~/runtime-services/egress-proxy && podman-compose up -d)
cd "$CELL" && podman-compose up -d && podman-compose logs
```

LiteLLM needs about a minute to start; `curl http://127.0.0.1:4000/health/liveliness` returns HTTP 200 once it is ready. Create a virtual key for the Cell in the LiteLLM admin UI at `http://127.0.0.1:4000/ui` with the master key. Open the login URL from the Cell's logs in a host browser, choose `/workspace` as the workspace, and add LiteLLM as a model provider with the virtual key: base URL `http://litellm:4000/v1` for OpenAI Responses models or `http://litellm:4000` for Anthropic Messages models. `podman-compose down` stops and removes the container. `podman-compose up -d` recreates it with the same bind mounts.

### Persistent data and permissions

| Host directory | Container path | Contents |
|---|---|---|
| `PROJECT_DIR` | `/workspace` | Project files |
| `./home` | `/home/node` (`HOME`) | User-installed tools and tool configuration |
| `./state` | `/state/dsh` (`DSH_HOME`) | Sessions, settings, plugins, and `.credentials.yaml` |
| `./cache` | `/cache` (`XDG_CACHE_HOME`) | Tool caches |

A Cell or container created before this layout keeps its data at the earlier paths; follow the [upgrade guide](docs/upgrade-guide/v0.2.3-alpha.2/privacy-runtime-cell-mounts/guide.md) to move it.

DSH Web and the agent's commands run as `node` (UID 1000). The template maps your host user to `node`, drops all capabilities, sets `no-new-privileges`, and mounts `/tmp` as tmpfs. The four mounts above are the Cell's only host file mounts. Keep host credentials, the host home directory, and Podman or Docker sockets outside them.

A fresh DSH session uses **Full access** (`danger-full-access`, approval policy `never`) inside the Cell. Check the access-mode control in the composer. The agent can change any mounted file its user can write and read the Cell's API key in `.credentials.yaml`. A prompt or plugin can send that data to any reachable service. Limit each Cell's credentials to the work it needs.

### Install tools and plugins

The image provides Git, Node.js, npm, pnpm, Python, compiler tools, uv, uvx, and mise. The Dockerfile sets each manager's user paths and puts its executable or shim directory on `PATH` for non-interactive commands. For example, an agent can install and run these tools from a DSH session.

```sh
npm install -g cowsay@1.6.0 && cowsay hello
pnpm add -g semver@7.7.2 && semver 1.2.3
uv tool install ruff==0.14.6 && ruff --version
mise use -g jq@1.8.1 && jq --version
```

Add a DSH bundle from the Web UI's Plugins panel. The plugin manager invokes pnpm and stores the installation under `DSH_HOME`. Tool and plugin installations survive container recreation. Review packages before installing them because they run with the Cell user's access.

### Network reachability

The template publishes the Web UI on host loopback only. The Cell joins only its own internal network, which has no route out. On that network, LiteLLM serves models and the egress proxy forwards HTTP and HTTPS requests. The proxy refuses every private, loopback, link-local, and Podman host address after resolving the name, so the Cell reaches the public internet but not the host, the LAN, or another Cell. The template sets `HTTP_PROXY`, `HTTPS_PROXY`, their lowercase forms, `NO_PROXY=litellm`, and `NODE_USE_ENV_PROXY=1`, which npm, pnpm, uv, mise, Git, curl, and DSH follow. Other protocols, such as Git over SSH, have no route; use HTTPS remotes.

Check that a Cell network is internal before starting a Cell on it; without `--internal`, the Cell bypasses the proxy and reaches the host directly.

```sh
podman network inspect net-project-a --format '{{.Internal}}'
```

The command should print `true`. The proxy log lists every forwarded and refused request:

```sh
podman exec service-egress-proxy_egress-proxy_1 pebble logs squid
```

Two Cells with these templates were tested on macOS with Podman 6.2.1 using its rootless Linux VM.

| Connection tested | Result |
|---|---|
| macOS loopback → each published Web UI | Reached DSH authentication |
| Cell → npm registry, PyPI, GitHub, plain-HTTP sites | Succeeded through the proxy |
| Cell → `npm install -g`, `pnpm add -g`, `uv tool install`, `uv pip install`, `mise use -g`, `git clone` over HTTPS, Node `fetch` | Succeeded through the proxy |
| Cell → LiteLLM by name | Succeeded directly |
| Cell → macOS loopback or LAN service, including through `host.containers.internal` | Refused by the proxy |
| Cell → another Cell's published port or container address | Refused by the proxy |
| Cell → LAN router, or a public name that resolves to a loopback address | Refused by the proxy |
| Cell → public address without the proxy | No route |

Running `pnpm dsh web` directly from a source checkout is available for [development](docs/development.md).

## License

[MIT](LICENSE)

Third-party dependencies and their licenses are disclosed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
