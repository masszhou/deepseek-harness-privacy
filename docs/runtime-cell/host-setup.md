# Cheatsheet: host setup and image build

English | [中文](host-setup.zh.md)

One-time setup on a macOS host: Podman, the folder layout, the fork checkout, and the `localhost/dsh-privacy` image. The [README](../../README.md#run) explains how Cells, LiteLLM, and the egress proxy fit together. Next: [LiteLLM gateway](litellm.md).

## Folder layout

```text
~/runtime-images/dsh-privacy/   fork checkout; builds localhost/dsh-privacy
~/runtime-services/
  litellm/                      LiteLLM and its PostgreSQL (litellm.md)
  egress-proxy/                 Squid egress proxy for all Cells
~/runtime-cells/<cell>/         one directory per Cell (cell.md)
  compose.yaml  .env  home/  state/  cache/
~/devel/<project>/              project directories, mounted as /workspace
```

A Cell mounts only its project directory and its own `home`, `state`, and `cache`. Keep `runtime-services`, other projects, and host credentials out of every Cell.

## Install and start Podman

```sh
brew install podman podman-compose
podman machine list                                # create a machine only if none is listed
podman machine init
podman machine start
podman info --format '{{.Host.Security.Rootless}}' # prints true
```

`podman machine start` starts the Linux VM but none of the containers; after a restart of the Mac, follow [start everything after a restart](operations.md#start-everything-after-a-restart).

## Get the fork

```sh
mkdir -p ~/runtime-images ~/runtime-services ~/runtime-cells
git clone https://github.com/masszhou/deepseek-harness-privacy.git ~/runtime-images/dsh-privacy
cd ~/runtime-images/dsh-privacy
git tag -l 'dsh-v*-privacy.*'                      # fork releases
```

Stay on `master` to follow the fork. To pin a release, run `git switch --detach <tag>`; `git pull` fails on such a checkout until `git switch master` returns to the branch.

A fork release tag is `<upstream tag>-privacy.<n>`. The first part names the last upstream release merged into the fork, and `<n>` counts fork releases on it ([PRIVACY-FORK.md](../../PRIVACY-FORK.md#releases)).

## Build the image

```sh
cd ~/runtime-images/dsh-privacy
podman build \
  --build-arg DSH_CLIENT_COMMIT_HASH="$(git rev-parse HEAD)" \
  --build-arg DSH_PRIVACY_GIT_DESCRIBE="$(git describe --tags --match 'dsh-v*-privacy.*' --long)" \
  --label org.opencontainers.image.revision="$(git rev-parse HEAD)" \
  -t localhost/dsh-privacy:latest \
  -t "localhost/dsh-privacy:$(git describe --tags)" .
```

Cells run `localhost/dsh-privacy:latest`. The second tag and the label record the fork version and commit that the image contains. A running Cell keeps its old image until it is [recreated](operations.md#upgrade-the-fork).

Both build arguments are required because the container build excludes `.git`. The privacy description supplies the [Web UI version](../../PRIVACY-FORK.md#releases). If `git describe` finds no privacy tag, run `git fetch origin --tags`; a shallow checkout may also need `git fetch --unshallow`.

## Check which version runs

```sh
podman images localhost/dsh-privacy
podman image inspect localhost/dsh-privacy:latest --format '{{index .Labels "org.opencontainers.image.revision"}}'
podman ps --format '{{.Names}}  {{.Image}}  {{.ImageID}}  {{.Status}}'
```

A Cell whose image ID differs from that of `localhost/dsh-privacy:latest` still runs an earlier build.
