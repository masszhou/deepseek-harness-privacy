# 速查：LiteLLM 网关

[English](litellm.md) | 中文

一次性配置 LiteLLM：密钥、ChatGPT 登录和模型列表，之后给每个 Cell 发一个 virtual key。所有真实的模型服务凭证都只在 LiteLLM 里，Cell 只拿到自己的 virtual key。上一步：[宿主机准备](host-setup.zh.md)。LiteLLM 第一次启动是在[启动 Cell](cell.zh.md) 时和第一个 Cell 一起进行。

## 复制服务文件

```sh
cd ~/runtime-images/dsh-privacy
cp -R container/services/litellm container/services/egress-proxy ~/runtime-services/
cd ~/runtime-services/litellm
cp config.example.yaml config.yaml
cp secrets/proxy.env.example secrets/proxy.env
cp secrets/db.env.example secrets/db.env
chmod 700 secrets && chmod 600 secrets/*.env
```

## 填写密钥

```sh
openssl rand -hex 32   # 1: master key, written as sk-<value>
openssl rand -hex 32   # 2: salt key
openssl rand -hex 32   # 3: database password
```

| 文件 | 变量 | 值 |
|---|---|---|
| `secrets/proxy.env` | `LITELLM_MASTER_KEY` | `sk-` 加第 1 个值；也是管理界面的登录密码 |
| `secrets/proxy.env` | `LITELLM_SALT_KEY` | 第 2 个值 |
| `secrets/proxy.env` | `DATABASE_URL` | `postgresql://litellm:<第 3 个值>@postgres:5432/litellm` |
| `secrets/proxy.env` | `ANTHROPIC_API_KEY` | Claude Console 的 API key，供 `anthropic/` 模型使用 |
| `secrets/proxy.env` | `CHATGPT_DEFAULT_INSTRUCTIONS` | 一段简短、中性的系统提示词，见下文 |
| `secrets/db.env` | `POSTGRES_PASSWORD` | 第 3 个值 |

LiteLLM 用 salt key 加密它保存的凭证，所以第一次启动后不要再改 salt key。PostgreSQL 只在创建空数据卷时使用 `POSTGRES_PASSWORD`，之后再改这个值不会修改数据库密码。

发给 `chatgpt/` 模型的请求如果没有 `instructions`，LiteLLM 会补上它内置的 Codex CLI 系统提示词。把 `CHATGPT_DEFAULT_INSTRUCTIONS` 设成非空值，就会替换掉这段提示词。

<a id="sign-in-to-chatgpt"></a>

## 登录 ChatGPT

在 LiteLLM 第一次启动前运行一次。`litellm-chatgpt-auth` 卷保存 OAuth token，永远不会挂载进 Cell。

```sh
podman volume create litellm-chatgpt-auth
podman run --rm --user 0:0 -v litellm-chatgpt-auth:/tokens/chatgpt \
  --entrypoint /bin/sh ghcr.io/berriai/litellm:v1.112.2 \
  -c 'chown 65532:65532 /tokens/chatgpt && chmod 700 /tokens/chatgpt'
podman run --rm -it --user 65532:65532 -e CHATGPT_TOKEN_DIR=/tokens/chatgpt \
  -v litellm-chatgpt-auth:/tokens/chatgpt --entrypoint python ghcr.io/berriai/litellm:v1.112.2 \
  -c 'from litellm.llms.chatgpt.authenticator import Authenticator; Authenticator().get_access_token()'
```

打开输出的链接，输入设备码。如果 ChatGPT 拒绝这个码，在 ChatGPT 设置 → 安全中打开设备码授权。token 由 LiteLLM 自动刷新。只有当 LiteLLM 日志出现 `device-code login needs a human` 时，才在停掉 LiteLLM 后重新运行最后一条命令；不要让两个 LiteLLM 实例共用同一个卷。

所有 Cell 共用这一个 ChatGPT 订阅及其用量限制。请确认 OpenAI 的条款允许你的账号这样使用。

## 选择模型

`config.yaml` 里每个 `model_list` 条目把 DSH 发送的模型 ID 映射到一个服务商模型。`chatgpt/` 条目需要 `mode: responses`；`anthropic/` 条目从环境变量读取 key。

```yaml
model_list:
  - model_name: gpt-6.2-sol
    litellm_params:
      model: chatgpt/gpt-6.2-sol
    model_info:
      mode: responses
  - model_name: claude-sonnet-5-5
    litellm_params:
      model: anthropic/claude-sonnet-5-5
      api_key: os.environ/ANTHROPIC_API_KEY
```

key 只能写成 `os.environ/<NAME>`，不要直接写值。`/v1/models` 会列出所有配置的模型，但服务商仍可能拒绝其中某个；每个模型都实际测一次。

<a id="create-a-virtual-key-for-a-cell"></a>

## 为 Cell 创建 virtual key

LiteLLM 需要已经在运行（[启动 Cell](cell.zh.md#start-the-services)）。打开 `http://127.0.0.1:4000/ui`，用户名 `admin`、密码是 master key，然后选择 Virtual Keys → Create New Key。

| 设置项 | 值 |
|---|---|
| Key Name | `cell-<cell>` |
| Models | 这个 Cell 可以使用的模型 ID |
| Key Type | AI APIs，不选 Full Access |
| Max Budget 和重置周期 | 需要时设每月限额 |

key 只在创建时显示一次。创建后确认 Allowed routes 显示 `llm_api_routes`。预算只限制 LiteLLM 自己记的花费，不影响 ChatGPT 订阅的用量限制，也不影响 Claude Console 的账单。

## 在 Mac 上测试

```sh
read -rs 'LITELLM_API_KEY?Virtual key: '; export LITELLM_API_KEY; echo
curl -sS http://127.0.0.1:4000/v1/models -H "Authorization: Bearer $LITELLM_API_KEY"
curl -sS http://127.0.0.1:4000/v1/responses -H "Authorization: Bearer $LITELLM_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"gpt-6.2-sol","input":[{"role":"user","content":"Reply with Hello"}]}'
curl -sS http://127.0.0.1:4000/v1/messages -H "Authorization: Bearer $LITELLM_API_KEY" \
  -H 'anthropic-version: 2023-06-01' -H 'Content-Type: application/json' \
  -d '{"model":"claude-sonnet-5-5","max_tokens":64,"messages":[{"role":"user","content":"Reply with Hello"}]}'
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:4000/key/list \
  -H "Authorization: Bearer $LITELLM_API_KEY"      # 403: the key has no admin access
```

`read -rs` 是 zsh 语法，key 不会显示在终端里，也不会进 shell 历史。不要把 key 贴进聊天、文档或截图；已经出现过的 key 要[更换](operations.zh.md#replace-a-virtual-key)。
