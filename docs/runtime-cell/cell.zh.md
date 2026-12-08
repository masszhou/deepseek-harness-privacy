# 速查：启动 Cell

[English](cell.md) | 中文

为一个项目启动一个 Cell，并接到 LiteLLM。前提是已完成[镜像构建](host-setup.zh.md#build-the-image)和 [LiteLLM 配置](litellm.zh.md)。每个项目换一个名字和端口，重复这些步骤。之后：[日常运维](operations.zh.md)。

## 给 Cell 起名

在终端里设置这些变量，后面的命令都会用到。

```sh
CELL_NAME=project-a              # the network becomes net-$CELL_NAME
PROJECT=~/devel/project-a        # existing directory the agent may change
PORT=3080                        # host port, unique per running Cell
CELL=~/runtime-cells/$CELL_NAME
```

## 创建网络

```sh
podman network create --internal "net-$CELL_NAME"
podman network inspect "net-$CELL_NAME" --format '{{.Internal}}'   # prints true
```

internal 网络没有出网路由，所以 Cell 只能经过出口代理访问互联网。

## 把网络加到两个服务里

LiteLLM 和出口代理都必须加入每个 Cell 的网络。第一个 Cell 直接把模板里的 `project-a` 改名：

```sh
(cd ~/runtime-services/litellm && sed -i '' "s/project-a/$CELL_NAME/g" compose.yaml)
(cd ~/runtime-services/egress-proxy && sed -i '' "s/project-a/$CELL_NAME/g" compose.yaml)
```

之后每加一个 Cell，手动编辑这两个 `compose.yaml`：在服务的 `networks:` 列表里加上这个网络，并在顶层 `networks:` 下声明它。

```yaml
services:
  litellm:                 # in egress-proxy/compose.yaml: egress-proxy
    networks:
      - project-a
      - project-b          # added
networks:
  project-b:               # added
    external: true
    name: net-project-b
```

<a id="start-the-services"></a>

## 启动服务

```sh
(cd ~/runtime-services/litellm && podman-compose up -d)
(cd ~/runtime-services/egress-proxy && podman-compose up -d)
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:4000/health/liveliness   # 200
```

对已在运行的服务，`podman-compose up -d` 也会把它接入新列出的网络。LiteLLM 大约一分钟后才响应。然后为这个 Cell [创建 virtual key](litellm.zh.md#create-a-virtual-key-for-a-cell)。

## 创建并启动 Cell

```sh
mkdir -p "$CELL"/{home,state,cache}
cp ~/runtime-images/dsh-privacy/container/runtime-cell/compose.yaml "$CELL/"
printf 'PROJECT_DIR=%s\nDSH_PORT=%s\nCELL_NETWORK=net-%s\n' "$PROJECT" "$PORT" "$CELL_NAME" > "$CELL/.env"
chmod 600 "$CELL/.env"
cd "$CELL" && podman-compose up -d
podman-compose logs | grep 'dsh web: http'       # login URL with its token
```

在 Mac 的浏览器里打开登录链接，选择 `/workspace` 作为工作区。

## 接入模型

在 DSH 里打开 设置 → 模型 → 添加模型提供商 → 自定义模型 API。每种协议加一个提供商，API 密钥都填这个 Cell 的 virtual key。

| 字段 | OpenAI 模型 | Claude 模型 |
|---|---|---|
| Provider ID | `litellm-openai` | `litellm-anthropic` |
| API 协议 | OpenAI Responses | Anthropic Messages |
| API 地址 | `http://litellm:4000/v1` | `http://litellm:4000` |
| 模型 ID | `gpt-6.2-sol` 和其他 `chatgpt/` 模型 | `claude-sonnet-5-5` 和其他 `anthropic/` 模型 |

在 Cell 里 `127.0.0.1` 指的是 Cell 自己，要用 `litellm`。每个模型的 模型选项 → 推理等级 里只保留该模型支持的等级。DSH 把 key 存在 `state/.credentials.yaml`，agent 能读到它，所以每个 Cell 要用自己的 key。

<a id="check-the-cell"></a>

## 检查 Cell

确认 Cell 只加入了自己的网络，并且这个网络是 internal 的：

```sh
C="${CELL_NAME}_dsh_1"
podman inspect "$C" --format '{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}'     # net-<CELL_NAME> only
podman network inspect "net-$CELL_NAME" --format '{{.Internal}}'                                # true
podman exec "$C" curl --noproxy '*' -s -m 5 -o /dev/null -w '%{http_code}\n' https://registry.npmjs.org/   # 000
```

最后一个请求绕过出口代理，必须以 `000` 失败。如果输出 `200`，说明 Cell 有直接出网的路由，可以绕过代理：停掉 Cell，删除这个网络，再用 `--internal` 重新创建。

然后检查 Cell 经过代理能访问到什么：

```sh
podman exec "$C" curl -s -o /dev/null -w '%{http_code}\n' https://registry.npmjs.org/                 # 200
podman exec "$C" curl -s -o /dev/null -w '%{http_code}\n' http://litellm:4000/health/liveliness       # 200
podman exec "$C" curl -s -o /dev/null -w '%{http_code}\n' http://host.containers.internal:4000/       # 403
```

最后一个请求访问的是 Mac 本机，会被出口代理拒绝。然后在 DSH 里用每个提供商的模型各发一条消息。
