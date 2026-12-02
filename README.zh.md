# DeepSeek Harness

[English](README.md) | 中文

DeepSeek Harness（`dsh`）是由 [DeepSeek AI](https://deepseek.com) 开发的开源 agent harness（智能体框架）。

它构建于**一切皆插件**的架构之上，由 [Cordis](https://github.com/cordiverse/cordis) 驱动，其设计参见论文 [_A Programming Paradigm for Spatiotemporal Composability_](https://arxiv.org/abs/2608.25512)。

文档：[https://deepseek-harness.github.io/deepseek-harness/](https://deepseek-harness.github.io/deepseek-harness/)

社区、参与贡献和引用信息见[上游仓库](https://github.com/deepseek-ai/deepseek-harness)。

## 隐私分支

本仓库是 DeepSeek Harness 的隐私分支。它与上游的差异仅在 bundle 配置：九行 `disabled: true`，`packages/` 下没有源码改动。完整清单、验证命令和合并上游后的检查步骤见 [PRIVACY-FORK.md](PRIVACY-FORK.md)。

- **反馈后不上传对话。** 上游在用户点击 Like、Dislike 或发送 `/feedback` 时，会把完整 Session log 上传到 DeepSeek 的收集端，且与模型 provider 无关。本分支不加载这个上传器。
- **没有反馈入口。** Web UI 中没有 Like 和 Dislike 按钮、反馈对话框以及 `/feedback` 命令。
- **官方 API 请求不携带 Session log。** 发往官方 DeepSeek API 的请求既不携带 Session log，也不携带 plugin 包清单；设置页中也没有可以打开上传的开关。
- **保持不变。** Desktop 产品埋点（不含消息内容）以及 DeepSeek provider 请求中的匿名 id 请求头与上游一致。

## 开发者预览

DeepSeek Harness 处于 _开发者预览_ 阶段，正在快速迭代。**未来将出现破坏兼容性的变更。**

运行本项目前，请阅读[安全说明](SAFETY.zh.md)。

<a id="run"></a>

## 运行

出于安全考虑，本分支只支持一种运行方式：在由本仓库构建的 Docker 或 Podman 容器（container）中运行 Web UI。agent 只在容器内读写和执行命令，只能看到你挂载到 `/workspace` 的项目目录，并把设置、凭据和 Session 保存在一个命名卷（named volume）中。npm 上的 `@deepseek-ai/dsh` 包是上游构建，不包含隐私改动，因此 `npx @deepseek-ai/dsh` 不是运行本分支的方式。

<a id="build-the-image"></a>

### 构建镜像

检出本分支的发布 tag。每个 tag 以其所基于的上游版本命名，并带有 `-privacy.<n>` 后缀：

```sh
git clone https://github.com/masszhou/deepseek-harness-privacy.git
cd deepseek-harness-privacy
git checkout dsh-v0.2.3-alpha.2-privacy.2
docker build --build-arg DSH_CLIENT_COMMIT_HASH=$(git rev-parse HEAD) -t dsh-privacy .
```

使用 Podman 时，把同一命令中的 `docker build` 换成 `podman build`。依赖安装和编译都在构建阶段（build stage）内完成，宿主机不需要 Node.js 或 `pnpm`。

<a id="start-the-container"></a>

### 启动容器

把 `/path/to/project` 替换为允许 agent 操作的目录。

Docker：

```sh
docker run --rm -it --init --cap-drop ALL --security-opt no-new-privileges \
  -p 127.0.0.1:3080:3080 \
  -v dsh-home:/home/node/.dsh \
  -v /path/to/project:/workspace \
  dsh-privacy
```

Podman：

```sh
podman run --rm -it --init --cap-drop ALL --security-opt no-new-privileges \
  --userns keep-id:uid=1000,gid=1000 \
  --network pasta -e DSH_BIND_HOST=127.0.0.1 \
  -p 127.0.0.1:3080:3080 \
  -v dsh-home:/home/node/.dsh \
  -v /path/to/project:/workspace:Z \
  dsh-privacy
```

打开容器打印的带 token 的登录 URL，它以 `http://127.0.0.1:3080/` 开头。在 Web UI 中添加 DeepSeek API key，或用 `-e DEEPSEEK_API_KEY` 从宿主机环境变量传入。按 Ctrl+C 停止服务器。

- `-p 127.0.0.1:3080:3080` 只在宿主机 loopback 地址上发布 Web UI。要使用其他宿主机端口，修改左侧端口号，并让打印的 URL 使用同一端口，例如 `-p 127.0.0.1:8080:3080 -e DSH_PUBLIC_URL=http://127.0.0.1:8080/`。
- 服务器以无特权的 `node` 用户（uid 1000）运行；使用 Docker 时，挂载的项目目录必须对该 uid 可写。Podman 的 `--userns keep-id:uid=1000,gid=1000` 把宿主机用户映射到该用户，因此 agent 在项目中写入的文件仍归你所有。
- Podman 的 `pasta` 网络把发布的端口转发到容器内的 loopback 地址，因此 Podman 命令用 `DSH_BIND_HOST=127.0.0.1` 让服务器绑定该地址；Docker 转发到容器自身地址，服务器默认绑定的正是该地址。Podman 4 需要安装 `passt` 包才能使用 `pasta`。
- 使用 Docker 时，启动时关于明文 HTTP 的警告指的是容器内的地址；`-p 127.0.0.1:...` 保证该端口只能从宿主机访问。
- 镜像名之后的参数会传给 `dsh web`，例如 `dsh-privacy --help`。详见 [Web UI 指南](docs/user/guide/index.zh.md)。

通过 `pnpm dsh web` 从源码检出运行仅用于开发；见[开发指南](docs/development.zh.md)。

## 许可证

[MIT](LICENSE)

第三方依赖及其许可证见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
