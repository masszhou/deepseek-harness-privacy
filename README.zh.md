# DeepSeek Harness

[English](README.md) | 中文

DeepSeek Harness（`dsh`）是由 [DeepSeek AI](https://deepseek.com) 开发的开源 agent harness（智能体框架）。

它构建于**一切皆插件**的架构之上，由 [Cordis](https://github.com/cordiverse/cordis) 驱动，其设计参见论文 [_A Programming Paradigm for Spatiotemporal Composability_](https://arxiv.org/abs/2608.25512)。

文档：[https://deepseek-harness.github.io/deepseek-harness/](https://deepseek-harness.github.io/deepseek-harness/)

社区、参与贡献和引用信息见[上游仓库](https://github.com/deepseek-ai/deepseek-harness)。

## 隐私分支

本仓库是 DeepSeek Harness 的隐私分支，用来把 DSH Web UI 作为 **Runtime Cell** 运行：每个项目一个容器，agent 在容器里拥有完全的权限，而宿主机、局域网和真实的模型凭证都在容器之外。本分支在上游之上增加两部分：去掉数据上传的隐私补丁，以及让每个项目运行在独立 Cell 中的容器模板。本分支每一到两个月跟进一次上游版本；[同步报告](docs/fork-sync/README.zh.md)记录了每个评估过的版本。

<a id="runtime-cell-architecture"></a>

### Runtime Cell 架构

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

- **文件留在外面。** Cell 只挂载它的项目目录和它自己的主目录、状态和缓存。它以 rootless 方式运行，没有任何 capability，也挂载不到宿主机主目录、宿主机凭证或容器 socket。
- **凭证留在外面。** 模型服务商的 API key 和 ChatGPT 登录都只在 LiteLLM 里。每个 Cell 只持有一个可撤销、只能调用模型接口的 virtual key。
- **网络留在外面。** Cell 的 internal 网络只能访问 LiteLLM 和出口代理。代理只转发到公网地址，拒绝访问宿主机、局域网和其他 Cell。
- **里面的 agent 是自由的。** DSH 以 Full access 运行；agent 用 npm、pnpm、uv 或 mise 安装工具和插件，这些安装会保留在 Cell 里。
- **剩余风险。** Cell 能读到的任何内容，包括它的 virtual key，都可能经互联网发出；不能外传的数据不要放进 Cell。

| 想要 | 阅读 |
|---|---|
| 准备宿主机并启动 Cell | [速查](#cheatsheets) |
| 了解挂载、用户和权限 | [持久化数据与权限](#persistent-data-and-permissions) |
| 让 agent 安装工具 | [安装工具和插件](#install-tools-and-plugins) |
| 检查 Cell 能访问什么 | [网络可达性](#network-reachability) |
| 确认 Cell 是隔离的 | [手动安全检查](docs/runtime-cell/security-check.zh.md) |
| 把 Cell 升级到新的 fork 版本 | [fork 版本](PRIVACY-FORK.md#releases)和[升级指南](docs/upgrade-guide/v0.2.3-alpha.2/) |

<a id="privacy-patches"></a>

### 隐私补丁

隐私补丁禁用了九个 bundle 条目。完整清单、验证命令和合并上游后的检查步骤见 [PRIVACY-FORK.md](PRIVACY-FORK.md)。

- **反馈后不上传对话。** 上游在用户点击 Like、Dislike 或发送 `/feedback` 时，会把完整 Session log 上传到 DeepSeek 的收集端，且与模型 provider 无关。本分支不加载这个上传器。
- **没有反馈入口。** Web UI 中没有 Like 和 Dislike 按钮、反馈对话框以及 `/feedback` 命令。
- **官方 API 请求不携带 Session log。** 发往官方 DeepSeek API 的请求既不携带 Session log，也不携带 plugin 包清单；设置页中也没有可以打开上传的开关。
- **保持不变。** Desktop 产品埋点（不含消息内容）以及 DeepSeek provider 请求中的匿名 id 请求头与上游一致。

## 开发者预览

DeepSeek Harness 处于 _开发者预览_ 阶段，正在快速迭代。**未来将出现破坏兼容性的变更。**

运行本项目前，请阅读[安全说明](SAFETY.zh.md)。

<a id="run"></a>

## 运行

以下步骤在 rootless Podman 上搭建 [Runtime Cell 架构](#runtime-cell-architecture)。[Compose 模板](container/runtime-cell/compose.yaml)用来创建 Cell；[LiteLLM](container/services/litellm/compose.yaml) 和[出口代理](container/services/egress-proxy/compose.yaml)是所有 Cell 共用的服务。

<a id="cheatsheets"></a>

### 速查

macOS 宿主机上的操作命令，每页一个主题：

- [宿主机准备与镜像构建](docs/runtime-cell/host-setup.zh.md)：Podman、目录结构、fork 版本和镜像版本。
- [LiteLLM 网关](docs/runtime-cell/litellm.zh.md)：密钥、ChatGPT 登录、模型、virtual key 和测试。
- [启动 Cell](docs/runtime-cell/cell.zh.md)：网络、服务、Cell 目录，以及 DSH 里的模型提供商。
- [日常运维](docs/runtime-cell/operations.zh.md)：重启、日志、升级、更换 key、备份和故障排查。
- [手动安全检查](docs/runtime-cell/security-check.zh.md)：按顺序检查宿主机访问、挂载、文件权限、网络和 key，并写明每一步的期望结果。

下面各节说明同一套配置，以及每个部分的作用。

<a id="build-the-image"></a>

### 构建镜像

安装 rootless Podman 和 `podman-compose`。在 macOS 上，先启动 Podman machine，再构建或启动 Cell。在分支的检出目录中执行以下命令。

```sh
podman info --format '{{.Host.Security.Rootless}}'
podman build \
  --build-arg DSH_CLIENT_COMMIT_HASH="$(git rev-parse HEAD)" \
  --build-arg DSH_PRIVACY_GIT_DESCRIBE="$(git describe --tags --match 'dsh-v*-privacy.*' --long)" \
  -t localhost/dsh-privacy .
```

第一条命令应输出 `true`。镜像从检出的源代码构建 DSH 并运行构建产物。宿主机只需安装容器工具。

<a id="prepare-the-services"></a>

### 准备服务

从分支的检出目录中复制这两个服务，只需一次，然后填写 LiteLLM 的模型列表和密钥。

```sh
mkdir -p ~/runtime-services
cp -R container/services/litellm container/services/egress-proxy ~/runtime-services/
cd ~/runtime-services/litellm
cp config.example.yaml config.yaml
cp secrets/proxy.env.example secrets/proxy.env && cp secrets/db.env.example secrets/db.env && chmod 600 secrets/*.env
podman volume create litellm-chatgpt-auth
```

编辑 `config.yaml` 和两个 `secrets/*.env` 文件。服务和第一个 Cell 一起启动。`secrets/` 中的密钥只留在宿主机上；Cell 只拿到它自己的 virtual key。

<a id="start-a-cell"></a>

### 启动 Cell

选择一个允许 agent 修改的现有项目目录。为每个 Cell 分配单独的目录、`DSH_PORT` 和 internal 网络。在分支的检出目录中执行以下命令。

```sh
PROJECT=~/devel/project-a
CELL=~/runtime-cells/project-a
podman network create --internal net-project-a
mkdir -p "$CELL/home" "$CELL/state" "$CELL/cache"
cp container/runtime-cell/compose.yaml "$CELL/"
printf 'PROJECT_DIR=%s\nDSH_PORT=3080\nCELL_NETWORK=net-project-a\n' "$PROJECT" > "$CELL/.env"
```

参照 `~/runtime-services/litellm/compose.yaml` 和 `~/runtime-services/egress-proxy/compose.yaml` 中的 `project-a` 条目，把该 Cell 的网络加到两个文件的 `networks:` 下。然后启动或更新服务，再启动 Cell。对运行中的服务执行 `podman-compose up -d`，会把它接入新列出的网络。

```sh
(cd ~/runtime-services/litellm && podman-compose up -d)
(cd ~/runtime-services/egress-proxy && podman-compose up -d)
cd "$CELL" && podman-compose up -d && podman-compose logs
```

LiteLLM 启动需要大约一分钟；就绪后 `curl http://127.0.0.1:4000/health/liveliness` 返回 HTTP 200。用 master key 在 LiteLLM 管理界面 `http://127.0.0.1:4000/ui` 中为该 Cell 创建一个 virtual key。在宿主机浏览器中打开 Cell 日志里的登录链接，选择 `/workspace` 作为工作区，并用这个 virtual key 把 LiteLLM 添加为模型 provider：OpenAI Responses 模型的 base URL 是 `http://litellm:4000/v1`，Anthropic Messages 模型的是 `http://litellm:4000`。`podman-compose down` 停止并移除容器。再次运行 `podman-compose up -d` 会用原有的绑定挂载重新创建容器。

<a id="persistent-data-and-permissions"></a>

### 持久化数据与权限

| 宿主机目录 | 容器路径 | 内容 |
|---|---|---|
| `PROJECT_DIR` | `/workspace` | 项目文件 |
| `./home` | `/home/node`（`HOME`） | 用户安装的工具和工具配置 |
| `./state` | `/state/dsh`（`DSH_HOME`） | 会话、设置、插件和 `.credentials.yaml` |
| `./cache` | `/cache`（`XDG_CACHE_HOME`） | 工具缓存 |

在此布局之前创建的 Cell 或容器仍把数据保存在旧路径中；按[升级指南](docs/upgrade-guide/v0.2.3-alpha.2/privacy-runtime-cell-mounts/guide.zh.md)迁移。

DSH Web 和 agent 的命令均由 `node`（UID 1000）运行。模板将宿主机用户映射为 `node`，丢弃所有 capability，设置 `no-new-privileges`，并把 `/tmp` 挂载为 tmpfs。Cell 只从宿主机挂载上表中的四个目录。将宿主机凭据、宿主机主目录以及 Podman 和 Docker socket 放在这些目录之外。

新建的 DSH 会话在 Cell 内默认使用 **完全权限**（`danger-full-access`，审批策略为 `never`）。可在输入框的访问模式控件中查看。Agent 可以修改其用户有权写入的所有挂载文件，也可以读取 `.credentials.yaml` 中的 Cell API key。提示词或插件可以将这些数据发送到任何可访问的服务。请按各 Cell 的用途限制凭据授权。

<a id="install-tools-and-plugins"></a>

### 安装工具和插件

镜像提供 Git、Node.js、npm、pnpm、Python、编译工具、uv、uvx 和 mise。Dockerfile 为各工具管理器设置用户级路径，并将其可执行文件或 shim 所在的目录加入 `PATH`，供非交互命令使用。例如，agent 可在 DSH 会话中安装并运行以下工具。

```sh
npm install -g cowsay@1.6.0 && cowsay hello
pnpm add -g semver@7.7.2 && semver 1.2.3
uv tool install ruff==0.14.6 && ruff --version
mise use -g jq@1.8.1 && jq --version
```

在 Web UI 的插件面板中添加 DSH bundle。插件管理器调用 pnpm，并将安装内容保存在 `DSH_HOME` 下。重新创建容器后，工具和插件仍然可用。安装前请审查软件包，因为它们以 Cell 用户的权限运行。

<a id="network-reachability"></a>

### 网络可达性

模板只在宿主机的 loopback 地址上发布 Web UI。Cell 只接入自己的 internal 网络，该网络没有出口路由。在这个网络上，LiteLLM 提供模型服务，出口代理转发 HTTP 和 HTTPS 请求。代理在解析域名后拒绝所有私有、loopback、link-local 和 Podman 宿主机地址，所以 Cell 能访问公网，但访问不到宿主机、局域网和其他 Cell。模板设置了 `HTTP_PROXY`、`HTTPS_PROXY` 及其小写形式、`NO_PROXY=litellm` 和 `NODE_USE_ENV_PROXY=1`，npm、pnpm、uv、mise、Git、curl 和 DSH 都会遵循。其他协议（例如通过 SSH 使用 Git）没有路由；请使用 HTTPS 远程地址。

在 Cell 网络上启动 Cell 之前，先确认该网络是 internal 的；没有 `--internal` 时，Cell 会绕过代理，直接访问宿主机。

```sh
podman network inspect net-project-a --format '{{.Internal}}'
```

该命令应输出 `true`。代理日志列出每个被转发和被拒绝的请求：

```sh
podman exec service-egress-proxy_egress-proxy_1 pebble logs squid
```

下表来自 macOS 上使用 Podman 6.2.1 的 rootless Linux 虚拟机、按这些模板运行的两个 Cell。

| 测试连接 | 结果 |
|---|---|
| macOS loopback → 各 Cell 发布的 Web UI | 到达 DSH 的认证入口 |
| Cell → npm registry、PyPI、GitHub、纯 HTTP 网站 | 经代理成功 |
| Cell → `npm install -g`、`pnpm add -g`、`uv tool install`、`uv pip install`、`mise use -g`、通过 HTTPS 的 `git clone`、Node `fetch` | 经代理成功 |
| Cell → 按名字访问 LiteLLM | 直连成功 |
| Cell → macOS loopback 或局域网服务，包括通过 `host.containers.internal` | 被代理拒绝 |
| Cell → 另一个 Cell 发布的端口或容器地址 | 被代理拒绝 |
| Cell → 局域网路由器，或解析到 loopback 地址的公网域名 | 被代理拒绝 |
| Cell → 不经代理访问公网地址 | 无路由 |

直接在源代码检出目录中运行 `pnpm dsh web` 可用于[开发](docs/development.zh.md)。

<a id="license"></a>

## 许可证

[MIT](LICENSE)

第三方依赖及其许可证见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
