# DeepSeek Harness

English | [中文](README.zh.md)

DeepSeek Harness (`dsh`) is an open-source agent harness developed by [DeepSeek AI](https://deepseek.com).

It is built on an **everything-is-a-plugin** architecture and powered by [Cordis](https://github.com/cordiverse/cordis), whose design is described in [_A Programming Paradigm for Spatiotemporal Composability_](https://arxiv.org/abs/2608.25512).

Documentation: [https://deepseek-harness.github.io/deepseek-harness/](https://deepseek-harness.github.io/deepseek-harness/)

Community, contribution, and citation information lives in the [upstream repository](https://github.com/deepseek-ai/deepseek-harness).

## Privacy fork

This repository is a privacy fork of DeepSeek Harness. It differs from upstream only in bundle configuration: nine `disabled: true` rows, with no source change under `packages/`. See [PRIVACY-FORK.md](PRIVACY-FORK.md) for the full inventory, verification commands, and the upstream-merge checklist.

- **No conversation upload after feedback.** Upstream uploads the complete Session log to a DeepSeek collector when a user clicks Like or Dislike or sends `/feedback`, for every model provider. This fork never loads that uploader.
- **No feedback entry points.** The Like and Dislike buttons, the feedback dialog, and the `/feedback` command are absent from the Web UI.
- **No Session log on official API requests.** Requests to the official DeepSeek API carry neither the Session log nor the plugin package inventory, and Settings has no switch that turns the upload on.
- **Unchanged.** Desktop product analytics, which carries no message content, and the anonymous id header on DeepSeek provider requests stay as upstream.

## Developer preview

DeepSeek Harness is in _developer preview_ and iterating rapidly. **THERE WILL BE COMPATIBILITY-BREAKING CHANGES.**

Review the [safety notice](SAFETY.md) before running the project.

## Run

For security, this fork supports one way to run: the Web UI inside a Docker or Podman container built from this repository. The agent reads, writes, and executes only inside the container, sees only the project directory you mount at `/workspace`, and keeps its settings, credentials, and Sessions in a named volume. The `@deepseek-ai/dsh` package on npm is the upstream build without the privacy changes, so `npx @deepseek-ai/dsh` is not a way to run this fork.

### Build the image

Check out a fork release tag. Each tag is named after the upstream release it is based on, with a `-privacy.<n>` suffix:

```sh
git clone https://github.com/masszhou/deepseek-harness-privacy.git
cd deepseek-harness-privacy
git checkout dsh-v0.2.3-alpha.2-privacy.2
docker build --build-arg DSH_CLIENT_COMMIT_HASH=$(git rev-parse HEAD) -t dsh-privacy .
```

With Podman, run the same command with `podman build`. The build installs dependencies and compiles inside the build stage; the host needs no Node.js or `pnpm`.

### Start the container

Replace `/path/to/project` with the directory the agent may work on.

Docker:

```sh
docker run --rm -it --init --cap-drop ALL --security-opt no-new-privileges \
  -p 127.0.0.1:3080:3080 \
  -v dsh-home:/home/node/.dsh \
  -v /path/to/project:/workspace \
  dsh-privacy
```

Podman:

```sh
podman run --rm -it --init --cap-drop ALL --security-opt no-new-privileges \
  --userns keep-id:uid=1000,gid=1000 \
  --network pasta -e DSH_BIND_HOST=127.0.0.1 \
  -p 127.0.0.1:3080:3080 \
  -v dsh-home:/home/node/.dsh \
  -v /path/to/project:/workspace:Z \
  dsh-privacy
```

Open the tokenized login URL that the container prints, which starts with `http://127.0.0.1:3080/`. Add the DeepSeek API key in the Web UI, or pass it from the host environment with `-e DEEPSEEK_API_KEY`. Stop the server with Ctrl+C.

- `-p 127.0.0.1:3080:3080` publishes the Web UI on host loopback only. To use another host port, change the left number and set the printed URL with the same port, for example `-p 127.0.0.1:8080:3080 -e DSH_PUBLIC_URL=http://127.0.0.1:8080/`.
- The server runs as the unprivileged `node` user (uid 1000); with Docker, the mounted project directory must be writable by that uid. Podman's `--userns keep-id:uid=1000,gid=1000` maps your host user to it, so files the agent writes in the project stay owned by you.
- Podman's `pasta` network delivers the published port to the container's loopback address, so the Podman command binds the server there with `DSH_BIND_HOST=127.0.0.1`; Docker reaches the container's own address, which the server binds by default. Podman 4 needs the `passt` package for `pasta`.
- Under Docker, the startup warning about plain HTTP names the address inside the container; `-p 127.0.0.1:...` keeps the port reachable from the host only.
- Arguments after the image name go to `dsh web`, for example `dsh-privacy --help`. See the [Web UI guide](docs/user/guide/index.md).

Running from a source checkout with `pnpm dsh web` remains available for development only; see the [development guide](docs/development.md).

## License

[MIT](LICENSE)

Third-party dependencies and their licenses are disclosed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
