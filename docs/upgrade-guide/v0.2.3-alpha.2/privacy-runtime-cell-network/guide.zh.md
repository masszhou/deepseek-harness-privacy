---
kind: upgrade-guide
description: "Runtime Cell 模板要求 `CELL_NETWORK`、一个 internal Podman 网络，以及共享的出口代理和 LiteLLM 服务；用旧 `.env` 启动的 Cell 会启动失败，Cell 只能通过代理访问公网。"
---
# Runtime Cell 改用 internal 网络、出口代理和 LiteLLM

[English](guide.md) | 中文

## 变更

此前的 [Cell 模板](../../../../container/runtime-cell/compose.yaml) 使用 `network_mode: pasta`：Cell 直接访问公网，同时也能通过 `host.containers.internal` 访问 macOS 的 loopback 服务，以及其他 Cell 发布的端口。现在模板只接入 Cell 的 `.env` 中 `CELL_NETWORK` 指定的网络，该网络必须用 `podman network create --internal` 创建。在这个网络上，[出口代理](../../../../container/services/egress-proxy/compose.yaml) 只把 HTTP 和 HTTPS 转发到公网地址，[LiteLLM](../../../../container/services/litellm/compose.yaml) 以 `http://litellm:4000` 提供模型服务。模板设置了 `HTTP_PROXY`、`HTTPS_PROXY` 及其小写形式、`NO_PROXY` 和 `NODE_USE_ENV_PROXY`。

此变更影响所有由模板创建的 Cell。在设置该变量之前，`podman-compose up` 会以 `set CELL_NETWORK in .env` 停止。Cell 原先直接访问、经由宿主机访问或通过 HTTP 和 HTTPS 以外的协议访问的模型 provider 都无法访问；通过 SSH 使用 Git 也不再可用。

## 迁移

1. 按[准备服务](../../../../README.zh.md#prepare-the-services)一节准备两个服务。
2. 为每个 Cell 创建网络，例如 `podman network create --internal net-project-a`，并在 Cell 的 `.env` 中加入 `CELL_NETWORK=net-project-a`。
3. 把该网络加到 `~/runtime-services/litellm/compose.yaml` 和 `~/runtime-services/egress-proxy/compose.yaml` 的 `networks:` 下，然后在这两个目录中运行 `podman-compose up -d`。
4. 把新的 `container/runtime-cell/compose.yaml` 复制到 Cell 目录，并在其中运行 `podman-compose up -d`。数据仍在 `./state/dsh` 中的 Cell，先按[挂载升级指南](../privacy-runtime-cell-mounts/guide.zh.md)第 2 步移动数据。
5. 在 Web UI 中，用该 Cell 的 virtual key 把每个模型 provider 指向 LiteLLM：OpenAI Responses 模型用 `http://litellm:4000/v1`，Anthropic Messages 模型用 `http://litellm:4000`。把使用 SSH 的 Git 远程地址改为 HTTPS。
6. 确认配置：`podman network inspect net-project-a --format '{{.Internal}}'` 输出 `true`；在 Cell 内，`curl -sI https://registry.npmjs.org/` 成功，而 `curl -sI http://host.containers.internal:4000/` 被代理拒绝。
