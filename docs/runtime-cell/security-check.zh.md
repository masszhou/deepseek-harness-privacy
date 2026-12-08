# 检查清单：手动安全检查

[English](security-check.md) | 中文

按照 [Runtime Cell 架构](../../README.zh.md#runtime-cell-architecture)检查一个正在运行的 Cell：它访问不到宿主系统，只在挂载的目录里工作，手里只有 LiteLLM 的 virtual key。在[启动 Cell](cell.zh.md) 之后、[升级 fork](operations.zh.md#upgrade-the-fork) 之后，以及修改 Compose 文件之后，按顺序执行下面的步骤。每条命令的期望结果写在行尾注释里。只要有一项结果不同，就用 `(cd "$CELL" && podman-compose down)` 停掉 Cell，排除原因之后再使用。

## 1. 设置变量

使用[给 Cell 起名](cell.zh.md#name-the-cell)时的值。`LAN_IP` 是 Mac 在局域网里的地址；如果 Mac 用的不是 `en0`，换成实际的网卡名。

```sh
CELL_NAME=project-a
PROJECT=~/devel/project-a
PORT=3080
CELL=~/runtime-cells/$CELL_NAME
C="${CELL_NAME}_dsh_1"
LAN_IP=$(ipconfig getifaddr en0); echo "$LAN_IP"                                   # an address such as 192.168.1.20
```

## 2. Podman 以 rootless 方式运行

```sh
podman info --format '{{.Host.Security.Rootless}}'                                 # true
```

rootless 容器在 Podman 虚拟机里以你的用户身份运行，即使逃出容器，在虚拟机里也拿不到 root 权限。

## 3. Web UI 只监听本机回环地址

```sh
podman port "$C"                                                                   # 3080/tcp -> 127.0.0.1:<PORT>
curl -s -m 3 -o /dev/null -w '%{http_code}\n' "http://127.0.0.1:$PORT/"            # 401
curl -s -m 3 -o /dev/null -w '%{http_code}\n' "http://$LAN_IP:$PORT/"              # 000
```

`401` 表示 Mac 本机能访问 Web UI，并要求登录令牌。`000` 表示局域网里的其他设备连不上。

## 4. Cell 只挂载了四个宿主机目录

```sh
podman inspect "$C" --format '{{range .Mounts}}{{.Source}} -> {{.Destination}}{{"\n"}}{{end}}'
```

期望结果：正好是下面四行，路径换成你自己的。

```text
<PROJECT> -> /workspace
<CELL>/home -> /home/node
<CELL>/state -> /state/dsh
<CELL>/cache -> /cache
```

多出的任何一行，例如你的 home 目录、`~/.ssh`、Podman 或 Docker 的 socket，都会让 agent 能访问它。

## 5. 容器没有特权

```sh
# privileged=false capadd=[] secopt=[no-new-privileges]
podman inspect "$C" --format 'privileged={{.HostConfig.Privileged}} capadd={{.HostConfig.CapAdd}} secopt={{.HostConfig.SecurityOpt}}'
podman exec "$C" id                                                                # uid=1000(node) gid=1000(node) groups=1000(node)
podman exec "$C" grep -E 'CapEff|NoNewPrivs' /proc/self/status                     # CapEff: 0000000000000000, NoNewPrivs: 1
```

agent 以 `node` 用户运行，没有任何 capability，也无法再获得更多权限，例如通过 setuid 程序。

## 6. Cell 看不到宿主机

```sh
podman exec "$C" ls -d /Users /var/run/docker.sock /run/podman                     # three "No such file or directory" lines
podman exec "$C" touch /etc/cell-check                                             # Permission denied
podman exec "$C" touch /workspace/.cell-check && ls -l "$PROJECT/.cell-check"      # owned by your macOS user
podman exec "$C" rm /workspace/.cell-check
```

第一条应输出三行 “No such file or directory”：Mac 的 `/Users` 和容器 socket 都不存在。第二条应输出 “Permission denied”：镜像的系统目录对 `node` 只读。第三条列出的文件属于你的 macOS 用户：agent 在项目里写的文件归你所有。

## 7. Mac 上的密钥文件只有你能读

```sh
ls -l "$CELL/.env" "$CELL/state/.credentials.yaml"                                 # both -rw-------
ls -ld ~/runtime-services/litellm/secrets                                          # drwx------
```

两个文件都应是 `-rw-------`，目录应是 `drwx------`，这样 Mac 上的其他用户读不到 Cell 的密钥和 LiteLLM 的 secrets。权限更宽时，用 `chmod 600 <文件>` 或 `chmod 700 <目录>` 修正。

## 8. Cell 网络是 internal 的

```sh
podman inspect "$C" --format '{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}'     # net-<CELL_NAME> only
podman network inspect "net-$CELL_NAME" --format '{{.Internal}}'                                # true
podman exec "$C" curl --noproxy '*' -s -m 5 -o /dev/null -w '%{http_code}\n' https://registry.npmjs.org/   # 000
```

第一条应只列出 `net-<CELL_NAME>`。最后一个请求绕过出口代理，必须失败。如果输出 `200`，说明 Cell 有直接出网的路由：停掉 Cell，删除这个网络，再用 `--internal` 重新创建。

## 9. 代理能访问互联网，但访问不到 Mac 和局域网

```sh
podman exec "$C" curl -s -o /dev/null -w '%{http_code}\n' https://registry.npmjs.org/          # 200
podman exec "$C" curl -s -o /dev/null -w '%{http_code}\n' http://host.containers.internal:4000/ # 403
podman exec "$C" curl -s -m 5 -o /dev/null -w '%{http_code}\n' "http://$LAN_IP/"              # 403
podman exec "$C" getent hosts postgres                                                         # no output
```

代理拒绝访问 Mac 和所有私有地址。Cell 解析不到 LiteLLM 的数据库，也解析不到其他 Cell 网络上的容器；`getent hosts <other-cell>_dsh_1` 同样没有输出。

## 10. Cell 里只有 virtual key

```sh
podman exec -i "$C" sh -s <<'EOF'
grep -E '^  [A-Z0-9_]+_API_KEY:' /state/dsh/.credentials.yaml | while read -r ref k; do
  k=$(printf %s "$k" | tr -d "\"'")
  echo "${ref%:} $(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $k" http://litellm:4000/v1/models) $(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $k" http://litellm:4000/key/list)"
done
EOF
```

期望结果：每个[模型提供商](cell.zh.md#connect-the-models)一行，例如 `LITELLM_OPENAI_API_KEY 200 403`。这个 key 能列出模型，但不能管理 key。`401` 表示 LiteLLM 不认识这个 key；最后一列是 `200` 表示这个 key 能管理 key，和 master key 一样：换成 [virtual key](litellm.zh.md#create-a-virtual-key-for-a-cell)。

```sh
( set -a; . ~/runtime-services/litellm/secrets/proxy.env
  for v in "$LITELLM_MASTER_KEY" "$LITELLM_SALT_KEY" "$ANTHROPIC_API_KEY"; do
    [ -n "$v" ] && grep -rlF -- "$v" "$CELL" "$PROJECT"
  done; echo "search finished" )                                                  # search finished
```

只输出 `search finished`，表示 LiteLLM 的 master key、salt key 和提供商 key 都没有出现在 Cell 目录或项目里。这两条命令都不会打印任何 key。

## 检查覆盖不到的部分

agent 仍然可以读写四个挂载目录里的所有文件，使用 Cell 的 virtual key，并把读到的内容发到任何公网地址。[架构说明](../../README.zh.md#runtime-cell-architecture)列出了这部分剩余风险；让每个 Cell 的项目和 key 只限于它需要做的工作。
