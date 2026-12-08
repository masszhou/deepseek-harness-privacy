# 速查：日常运维

[English](operations.md) | 中文

按[启动 Cell](cell.zh.md) 完成配置后，运行 Cell 常用的命令：启动和停止、打开 Cell 的 Web UI、日志、升级、key、备份和常见故障。

<a id="start-everything-after-a-restart"></a>

## 重启后全部启动

Podman 虚拟机启动时不会启动任何容器。先启动服务，再启动 Cell：

```sh
podman machine start
(cd ~/runtime-services/litellm && podman-compose up -d)
(cd ~/runtime-services/egress-proxy && podman-compose up -d)
for c in ~/runtime-cells/*/; do [ -f "$c/compose.yaml" ] && (cd "$c" && podman-compose up -d); done
podman ps --format '{{.Names}}  {{.Status}}'
```

然后确认每个 Cell 网络仍然是 internal 的，每一行都必须以 `true` 结尾。单个 Cell 的完整检查见[手动安全检查](security-check.zh.md)。

```sh
for n in $(podman network ls --format '{{.Name}}' | grep '^net-'); do echo "$n $(podman network inspect "$n" --format '{{.Internal}}')"; done
```

<a id="open-a-cells-web-ui"></a>

## 打开某个 Cell 的 Web UI

每个 Cell 在 `127.0.0.1` 上用自己的 `DSH_PORT` 提供 Web UI。列出所有 Cell 的地址：

```sh
for c in ~/runtime-cells/*/; do [ -f "$c/.env" ] && echo "$(basename "$c")  http://127.0.0.1:$(sed -n 's/^DSH_PORT=//p' "$c/.env")/"; done
```

在浏览器里打开某个 Cell 的地址，或者把它加入书签。浏览器对这个 Cell 的登录保持 30 天，Cell 重启后也仍然有效。登录一个 Cell 不会让其他 Cell 退出登录，所以每个 Cell 可以各开一个标签页同时使用。

第一次打开、超过 30 天或换了浏览器时，页面会返回 `401`。这时用这个 Cell 当前进程的登录链接登录；链接里的令牌每次容器启动都会变。下面的命令在默认浏览器里打开它，不会把令牌打印出来：

```sh
CELL_NAME=project-a
open "$(podman logs "${CELL_NAME}_dsh_1" 2>&1 | grep -o 'http://127\.0\.0\.1:[0-9]*/?token=[^ ]*' | tail -1)"
```

请用 `127.0.0.1`，不要用 `localhost`：浏览器对这两个名字分别保存登录状态。

## 停止

```sh
cd ~/runtime-cells/<cell> && podman-compose down   # removes the container; data stays in the mounts
podman machine stop                                # stops every container and the VM
```

不要在 `~/runtime-services/litellm` 里运行 `podman-compose down -v`：它会删除 `pgdata` 卷，所有 virtual key 和用量记录都会丢失。

## 日志

```sh
cd ~/runtime-cells/<cell> && podman-compose logs -f
cd ~/runtime-services/litellm && podman-compose logs -f litellm
podman exec service-egress-proxy_egress-proxy_1 pebble logs squid   # every forwarded and refused request
```

<a id="upgrade-the-fork"></a>

## 升级 fork

```sh
cd ~/runtime-images/dsh-privacy
git switch master && git pull --ff-only
git describe --tags
git diff --stat ORIG_HEAD -- docs/upgrade-guide container
```

阅读这次 pull 新增的每份升级指南，并把 `container/` 里的模板和你自己的副本对比；Cell 的 `compose.yaml` 和服务文件不会自动更新。然后[构建镜像](host-setup.zh.md#build-the-image)，并重建每个 Cell：

```sh
cd ~/runtime-cells/<cell> && podman-compose down && podman-compose up -d
```

## 修改模型或 LiteLLM 密钥

编辑 `config.yaml` 或 `secrets/proxy.env` 后，重建 LiteLLM：

```sh
cd ~/runtime-services/litellm && podman-compose up -d --force-recreate litellm
```

把新模型加到允许使用它的每个 virtual key 上，并在 DSH 的 设置 → 模型 里把它的模型 ID 加到对应提供商。

<a id="replace-a-virtual-key"></a>

## 更换 virtual key

1. 在 LiteLLM 管理界面为这个 Cell 新建一个 key（[设置项](litellm.zh.md#create-a-virtual-key-for-a-cell)）。
2. 在 DSH 的 设置 → 模型 里，把两个 LiteLLM 提供商的 API 密钥都换成新 key。
3. 在 LiteLLM 管理界面删除旧 key。

key 一旦出现在聊天、日志、截图或 commit 里，立刻更换。

## 备份

```sh
B=~/runtime-backups/$(date +%F) && mkdir -p "$B" && chmod 700 "$B"
podman exec service-litellm_postgres_1 pg_dump -U litellm litellm > "$B/litellm.sql"
cp -R ~/runtime-services/litellm/config.yaml ~/runtime-services/litellm/secrets "$B/"
tar -czf "$B/cells.tgz" -C ~/runtime-cells .
```

备份里有 master key 和每个 Cell 的 virtual key，要放在所有 Cell 之外。项目本身由各自的 Git 仓库保存。ChatGPT token 不必备份，需要时[重新登录](litellm.zh.md#sign-in-to-chatgpt)即可。

## 故障排查

| 现象 | 原因和处理 |
|---|---|
| 刚启动时 `127.0.0.1:4000` 没有响应 | LiteLLM 大约需要一分钟；等 `/health/liveliness` 返回 200 |
| Cell 解析不到 `litellm` 或 `egress-proxy` | 该服务的 `compose.yaml` 里缺少这个 Cell 的网络；加上后在那个目录运行 `podman-compose up -d` |
| Cell 的 Web UI 返回 401 | 浏览器对这个地址没有有效的登录；重新[打开这个 Cell 的登录链接](#open-a-cells-web-ui) |
| 代理返回 403 | 目标是私有地址、回环地址或宿主机；这是代理有意拒绝的 |
| `git clone git@…` 失败 | Cell 里的 SSH 没有出网路由；改用 HTTPS remote |
| 某个工具不走代理 | 让它读取 `HTTPS_PROXY`；Node 需要 `NODE_USE_ENV_PROXY=1`，curl 读小写的 `http_proxy` |
| DSH 调用 Claude 模型返回 404 | Anthropic Messages 的 API 地址是 `http://litellm:4000`，不带 `/v1` |
| `key_model_access_denied` | Cell 的 virtual key 没有这个模型；在 LiteLLM 管理界面编辑该 key |
| `device-code login needs a human` | 停掉 LiteLLM，重新[登录 ChatGPT](litellm.zh.md#sign-in-to-chatgpt)，再启动 LiteLLM |
| `Failed to write ChatGPT auth file` | 卷的属主不是 UID 65532；重新运行登录步骤里的 `chown` 命令 |
| Claude 返回 401 或计费错误 | API key 所属的 Claude Console 组织没有余额 |
| Cell 无法启动，提示 `set CELL_NETWORK in .env` | `.env` 是网络模板之前的旧版本；按[网络升级指南](../upgrade-guide/v0.2.3-alpha.2/privacy-runtime-cell-network/guide.zh.md)处理 |
