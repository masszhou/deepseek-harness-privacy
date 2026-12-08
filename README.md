# DeepSeek Harness

English | [中文](README.zh.md)

DeepSeek Harness (`dsh`) is an open-source agent harness developed by [DeepSeek AI](https://deepseek.com).

It is built on an **everything-is-a-plugin** architecture and powered by [Cordis](https://github.com/cordiverse/cordis), whose design is described in [_A Programming Paradigm for Spatiotemporal Composability_](https://arxiv.org/abs/2608.25512).

Documentation: [https://deepseek-harness.github.io/deepseek-harness/](https://deepseek-harness.github.io/deepseek-harness/)

Community, contribution, and citation information lives in the [upstream repository](https://github.com/deepseek-ai/deepseek-harness).

## Privacy fork

This repository is a privacy fork of DeepSeek Harness. The privacy patches disable nine bundle rows. See [PRIVACY-FORK.md](PRIVACY-FORK.md) for the full inventory, verification commands, and the upstream-merge checklist.

- **No conversation upload after feedback.** Upstream uploads the complete Session log to a DeepSeek collector when a user clicks Like or Dislike or sends `/feedback`, for every model provider. This fork never loads that uploader.
- **No feedback entry points.** The Like and Dislike buttons, the feedback dialog, and the `/feedback` command are absent from the Web UI.
- **No Session log on official API requests.** Requests to the official DeepSeek API carry neither the Session log nor the plugin package inventory, and Settings has no switch that turns the upload on.
- **Unchanged.** Desktop product analytics, which carries no message content, and the anonymous id header on DeepSeek provider requests stay as upstream.

## Developer preview

DeepSeek Harness is in _developer preview_ and iterating rapidly. **THERE WILL BE COMPATIBILITY-BREAKING CHANGES.**

Review the [safety notice](SAFETY.md) before running the project.

## Run

A DSH Runtime Cell runs the Web UI from this fork under rootless Podman. Each Cell gives the agent one project directory and its own home, DSH state, and cache. Use [the Compose template](container/runtime-cell/compose.yaml) to create a Cell.

### Build the image

Install rootless Podman with `pasta` networking and `podman-compose`. On macOS, start the Podman machine before building or starting a Cell. Run these commands in the fork checkout.

```sh
podman info --format '{{.Host.Security.Rootless}}'
podman build --build-arg DSH_CLIENT_COMMIT_HASH="$(git rev-parse HEAD)" -t localhost/dsh-privacy .
```

The first command should print `true`. The image builds DSH from the checked-out source and runs those artifacts. The host needs only the container tools.

### Start a Cell

Choose an existing project directory that the agent may change. Use a distinct Cell directory and `DSH_PORT` for each Cell. Run the setup from the fork checkout.

```sh
PROJECT=~/devel/project-a
CELL=~/runtime-cells/project-a
mkdir -p "$CELL/home" "$CELL/state" "$CELL/cache"
cp container/runtime-cell/compose.yaml "$CELL/"
printf 'PROJECT_DIR=%s\nDSH_PORT=3080\n' "$PROJECT" > "$CELL/.env"
cd "$CELL" && podman-compose up -d && podman-compose logs
```

Open the login URL from the logs in a host browser. In the Web UI, choose `/workspace` as the workspace and add a dedicated API key for the Cell. `podman-compose down` stops and removes the container. `podman-compose up -d` recreates it with the same bind mounts.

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

The template publishes the Web UI on host loopback only. The Cell uses its own `pasta` network namespace and can reach the public internet through the host's network. Host and peer reachability depend on the Podman platform and host network configuration.

Two Cells were tested on macOS with Podman 6.2.1 using its rootless Linux VM. Treat host services and other published ports as reachable if the host alias or routing allows it.

| Connection tested | Result |
|---|---|
| macOS loopback → each published Web UI | Reached DSH authentication |
| macOS LAN address → published Web UI | Connection failed |
| Cell → public npm registry and PyPI | HTTPS succeeded |
| Cell → macOS loopback test service through `host.containers.internal` | HTTP succeeded |
| Cell → Linux VM loopback test service through the alias or VM address | Connection failed |
| Cell → peer's unpublished listener through its advertised address | Connection failed |
| Cell → peer's published Web port through `host.containers.internal` | Reached the HTTP listener |

Running `pnpm dsh web` directly from a source checkout is available for [development](docs/development.md).

## License

[MIT](LICENSE)

Third-party dependencies and their licenses are disclosed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
