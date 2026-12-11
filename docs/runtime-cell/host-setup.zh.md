# 速查：宿主机准备与镜像构建

[English](host-setup.md) | 中文

在 macOS 宿主机上一次性完成的准备：Podman、目录结构、fork 源码和 `localhost/dsh-privacy` 镜像。Cell、LiteLLM 和出口代理如何配合，见 [README](../../README.zh.md#run)。下一步：[LiteLLM 网关](litellm.zh.md)。

## 目录结构

```text
~/runtime-images/dsh-privacy/   fork checkout; builds localhost/dsh-privacy
~/runtime-services/
  litellm/                      LiteLLM and its PostgreSQL (litellm.md)
  egress-proxy/                 Squid egress proxy for all Cells
~/runtime-cells/<cell>/         one directory per Cell (cell.md)
  compose.yaml  .env  home/  state/  cache/
~/devel/<project>/              project directories, mounted as /workspace
```

Cell 只挂载它的项目目录和它自己的 `home`、`state`、`cache`。`runtime-services`、其他项目和宿主机凭证都不要放进任何 Cell。

## 安装并启动 Podman

```sh
brew install podman podman-compose
podman machine list                                # create a machine only if none is listed
podman machine init
podman machine start
podman info --format '{{.Host.Security.Rootless}}' # prints true
```

`podman machine start` 只启动 Linux 虚拟机，不会启动任何容器；Mac 重启后按[重启后全部启动](operations.zh.md#start-everything-after-a-restart)操作。

## 获取 fork

```sh
mkdir -p ~/runtime-images ~/runtime-services ~/runtime-cells
git clone https://github.com/masszhou/deepseek-harness-privacy.git ~/runtime-images/dsh-privacy
cd ~/runtime-images/dsh-privacy
git tag -l 'dsh-v*-privacy.*'                      # fork releases
```

留在 `master` 上即可跟随 fork 更新。要固定到某个版本，运行 `git switch --detach <tag>`；这样的 checkout 上 `git pull` 会失败，用 `git switch master` 回到分支即可。

fork 的版本 tag 格式是 `<上游 tag>-privacy.<n>`。前半部分是 fork 最后合并的上游版本，`<n>` 是在这个上游版本上 fork 自己发布的次数（[PRIVACY-FORK.md](../../PRIVACY-FORK.md#releases)）。

<a id="build-the-image"></a>

## 构建镜像

```sh
cd ~/runtime-images/dsh-privacy
podman build \
  --build-arg DSH_CLIENT_COMMIT_HASH="$(git rev-parse HEAD)" \
  --build-arg DSH_PRIVACY_GIT_DESCRIBE="$(git describe --tags --match 'dsh-v*-privacy.*' --long)" \
  --label org.opencontainers.image.revision="$(git rev-parse HEAD)" \
  -t localhost/dsh-privacy:latest \
  -t "localhost/dsh-privacy:$(git describe --tags)" .
```

Cell 运行的是 `localhost/dsh-privacy:latest`。第二个 tag 和 label 记录镜像对应的 fork 版本和 commit。已在运行的 Cell 会继续用旧镜像，直到[重建](operations.zh.md#upgrade-the-fork)。

容器构建排除了 `.git`，因此两个构建参数都必填。privacy 描述用于生成 [Web UI 版本](../../PRIVACY-FORK.md#releases)。如果 `git describe` 找不到 privacy tag，运行 `git fetch origin --tags`；浅克隆可能还需要 `git fetch --unshallow`。

## 查看正在运行的版本

```sh
podman images localhost/dsh-privacy
podman image inspect localhost/dsh-privacy:latest --format '{{index .Labels "org.opencontainers.image.revision"}}'
podman ps --format '{{.Names}}  {{.Image}}  {{.ImageID}}  {{.Status}}'
```

如果某个 Cell 的镜像 ID 和 `localhost/dsh-privacy:latest` 不同，它跑的还是之前构建的镜像。
