# DeepSeek Harness

[English](README.md) | 中文

DeepSeek Harness（`dsh`）是由 [DeepSeek AI](https://deepseek.com) 开发的开源 agent harness（智能体框架）。

它构建于**一切皆插件**的架构之上，由 [Cordis](https://github.com/cordiverse/cordis) 驱动，其设计参见论文 [_A Programming Paradigm for Spatiotemporal Composability_](https://arxiv.org/abs/2608.25512)。

文档：[https://deepseek-harness.github.io/deepseek-harness/](https://deepseek-harness.github.io/deepseek-harness/)

社区、参与贡献和引用信息见[上游仓库](https://github.com/deepseek-ai/deepseek-harness)。

## 隐私分支

本仓库是 DeepSeek Harness 的隐私分支。隐私补丁禁用了九个 bundle 条目。完整清单、验证命令和合并上游后的检查步骤见 [PRIVACY-FORK.md](PRIVACY-FORK.md)。

- **反馈后不上传对话。** 上游在用户点击 Like、Dislike 或发送 `/feedback` 时，会把完整 Session log 上传到 DeepSeek 的收集端，且与模型 provider 无关。本分支不加载这个上传器。
- **没有反馈入口。** Web UI 中没有 Like 和 Dislike 按钮、反馈对话框以及 `/feedback` 命令。
- **官方 API 请求不携带 Session log。** 发往官方 DeepSeek API 的请求既不携带 Session log，也不携带 plugin 包清单；设置页中也没有可以打开上传的开关。
- **保持不变。** Desktop 产品埋点（不含消息内容）以及 DeepSeek provider 请求中的匿名 id 请求头与上游一致。

## 开发者预览

DeepSeek Harness 处于 _开发者预览_ 阶段，正在快速迭代。**未来将出现破坏兼容性的变更。**

运行本项目前，请阅读[安全说明](SAFETY.zh.md)。

<a id="run"></a>

## 运行

DSH Runtime Cell 通过 rootless Podman 运行此分支的 Web UI。每个 Cell 给 agent 提供一个项目目录，以及独立的主目录、DSH 状态和缓存。使用 [Compose 模板](container/runtime-cell/compose.yaml) 创建 Cell。

<a id="build-the-image"></a>

### 构建镜像

安装支持 `pasta` 网络的 rootless Podman 和 `podman-compose`。在 macOS 上，先启动 Podman machine，再构建或启动 Cell。在分支的检出目录中执行以下命令。

```sh
podman info --format '{{.Host.Security.Rootless}}'
podman build --build-arg DSH_CLIENT_COMMIT_HASH="$(git rev-parse HEAD)" -t localhost/dsh-privacy .
```

第一条命令应输出 `true`。镜像从检出的源代码构建 DSH 并运行构建产物。宿主机只需安装容器工具。

<a id="start-a-cell"></a>

### 启动 Cell

选择一个允许 agent 修改的现有项目目录。为每个 Cell 分配单独的目录和 `DSH_PORT`。在分支的检出目录中执行以下命令。

```sh
PROJECT=~/devel/project-a
CELL=~/runtime-cells/project-a
mkdir -p "$CELL/home" "$CELL/state" "$CELL/cache"
cp container/runtime-cell/compose.yaml "$CELL/"
printf 'PROJECT_DIR=%s\nDSH_PORT=3080\n' "$PROJECT" > "$CELL/.env"
cd "$CELL" && podman-compose up -d && podman-compose logs
```

在宿主机浏览器中打开日志里的登录链接。在 Web UI 中选择 `/workspace` 作为工作区，并添加此 Cell 专用的 API key。`podman-compose down` 停止并移除容器。再次运行 `podman-compose up -d` 会用原有的绑定挂载重新创建容器。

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

### 安装工具和插件

镜像提供 Git、Node.js、npm、pnpm、Python、编译工具、uv、uvx 和 mise。Dockerfile 为各工具管理器设置用户级路径，并将其可执行文件或 shim 所在的目录加入 `PATH`，供非交互命令使用。例如，agent 可在 DSH 会话中安装并运行以下工具。

```sh
npm install -g cowsay@1.6.0 && cowsay hello
pnpm add -g semver@7.7.2 && semver 1.2.3
uv tool install ruff==0.14.6 && ruff --version
mise use -g jq@1.8.1 && jq --version
```

在 Web UI 的插件面板中添加 DSH bundle。插件管理器调用 pnpm，并将安装内容保存在 `DSH_HOME` 下。重新创建容器后，工具和插件仍然可用。安装前请审查软件包，因为它们以 Cell 用户的权限运行。

### 网络可达性

模板只在宿主机的 loopback 地址上发布 Web UI。Cell 使用自己的 `pasta` 网络命名空间，可通过宿主机网络访问公网。宿主服务和其他 Cell 是否可达，还取决于 Podman 平台和宿主机网络配置。

下表来自 macOS 上使用 Podman 6.2.1 的 rootless Linux 虚拟机运行的两个 Cell。宿主机别名或路由允许时，Cell 可以访问宿主服务和其他已发布的端口。

| 测试连接 | 结果 |
|---|---|
| macOS loopback → 各 Cell 发布的 Web UI | 到达 DSH 的认证入口 |
| macOS 局域网地址 → 发布的 Web UI | 连接失败 |
| Cell → 公网 npm registry 和 PyPI | HTTPS 成功 |
| Cell → 通过 `host.containers.internal` 访问 macOS loopback 测试服务 | HTTP 成功 |
| Cell → 通过别名或虚拟机地址访问 Linux 虚拟机 loopback 测试服务 | 连接失败 |
| Cell → 通过对端报告的地址访问另一个 Cell 的未发布监听端口 | 连接失败 |
| Cell → 通过 `host.containers.internal` 访问另一个 Cell 发布的 Web 端口 | 到达 HTTP 监听服务 |

直接在源代码检出目录中运行 `pnpm dsh web` 可用于[开发](docs/development.zh.md)。

<a id="license"></a>

## 许可证

[MIT](LICENSE)

第三方依赖及其许可证见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
