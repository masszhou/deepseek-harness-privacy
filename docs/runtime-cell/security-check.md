# Checklist: manual security check

English | [中文](security-check.zh.md)

Checks one running Cell against the [Runtime Cell architecture](../../README.md#runtime-cell-architecture): it cannot reach the host system, it works only in its mounted directories, and it holds only LiteLLM virtual keys. Run the steps in order after you [start a Cell](cell.md), after you [upgrade the fork](operations.md#upgrade-the-fork), and after you change a Compose file. Every command prints its expected result in a comment. If a result differs, stop the Cell with `(cd "$CELL" && podman-compose down)` and fix the cause before you use it again.

## 1. Set the variables

Use the values from [Name the Cell](cell.md#name-the-cell). `LAN_IP` is the Mac's address on the local network; replace `en0` if the Mac uses another interface.

```sh
CELL_NAME=project-a
PROJECT=~/devel/project-a
PORT=3080
CELL=~/runtime-cells/$CELL_NAME
C="${CELL_NAME}_dsh_1"
LAN_IP=$(ipconfig getifaddr en0); echo "$LAN_IP"                                   # an address such as 192.168.1.20
```

## 2. Podman runs rootless

```sh
podman info --format '{{.Host.Security.Rootless}}'                                 # true
```

A rootless container runs as your user inside the Podman VM, so escaping the container gives no root access in the VM.

## 3. The Web UI listens on loopback only

```sh
podman port "$C"                                                                   # 3080/tcp -> 127.0.0.1:<PORT>
curl -s -m 3 -o /dev/null -w '%{http_code}\n' "http://127.0.0.1:$PORT/"            # 401
curl -s -m 3 -o /dev/null -w '%{http_code}\n' "http://$LAN_IP:$PORT/"              # 000
```

`401` means the Web UI answers on the Mac and asks for the login token. `000` means another device on the network cannot connect.

## 4. The Cell mounts only four host directories

```sh
podman inspect "$C" --format '{{range .Mounts}}{{.Source}} -> {{.Destination}}{{"\n"}}{{end}}'
```

Expected: exactly these four lines, with your paths.

```text
<PROJECT> -> /workspace
<CELL>/home -> /home/node
<CELL>/state -> /state/dsh
<CELL>/cache -> /cache
```

Any other line, such as your home directory, `~/.ssh`, or a Podman or Docker socket, gives the agent access to it.

## 5. The container has no privileges

```sh
# privileged=false capadd=[] secopt=[no-new-privileges]
podman inspect "$C" --format 'privileged={{.HostConfig.Privileged}} capadd={{.HostConfig.CapAdd}} secopt={{.HostConfig.SecurityOpt}}'
podman exec "$C" id                                                                # uid=1000(node) gid=1000(node) groups=1000(node)
podman exec "$C" grep -E 'CapEff|NoNewPrivs' /proc/self/status                     # CapEff: 0000000000000000, NoNewPrivs: 1
```

The agent runs as `node` with no capabilities and cannot gain more, for example through a setuid program.

## 6. The Cell cannot see the host

```sh
podman exec "$C" ls -d /Users /var/run/docker.sock /run/podman                     # three "No such file or directory" lines
podman exec "$C" touch /etc/cell-check                                             # Permission denied
podman exec "$C" touch /workspace/.cell-check && ls -l "$PROJECT/.cell-check"      # owned by your macOS user
podman exec "$C" rm /workspace/.cell-check
```

The Mac's `/Users` and the container sockets are absent, the image's system directories are read-only for `node`, and files the agent writes in the project belong to you.

## 7. Secret files on the Mac are private

```sh
ls -l "$CELL/.env" "$CELL/state/.credentials.yaml"                                 # both -rw-------
ls -ld ~/runtime-services/litellm/secrets                                          # drwx------
```

Other macOS users cannot read the Cell's keys or the LiteLLM secrets. Fix a wider mode with `chmod 600 <file>` or `chmod 700 <directory>`.

## 8. The Cell network is internal

```sh
podman inspect "$C" --format '{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}'     # net-<CELL_NAME> only
podman network inspect "net-$CELL_NAME" --format '{{.Internal}}'                                # true
podman exec "$C" curl --noproxy '*' -s -m 5 -o /dev/null -w '%{http_code}\n' https://registry.npmjs.org/   # 000
```

The last request skips the egress proxy and must fail. If it prints `200`, the Cell has a direct route out: stop the Cell, remove the network, and create it again with `--internal`.

## 9. The proxy reaches the internet but not the Mac or the LAN

```sh
podman exec "$C" curl -s -o /dev/null -w '%{http_code}\n' https://registry.npmjs.org/          # 200
podman exec "$C" curl -s -o /dev/null -w '%{http_code}\n' http://host.containers.internal:4000/ # 403
podman exec "$C" curl -s -m 5 -o /dev/null -w '%{http_code}\n' "http://$LAN_IP/"              # 403
podman exec "$C" getent hosts postgres                                                         # no output
```

The proxy refuses the Mac and every private address. The Cell cannot resolve LiteLLM's database or a container on another Cell's network; `getent hosts <other-cell>_dsh_1` also prints nothing.

## 10. The Cell holds only virtual keys

```sh
podman exec -i "$C" sh -s <<'EOF'
grep -E '^  [A-Z0-9_]+_API_KEY:' /state/dsh/.credentials.yaml | while read -r ref k; do
  k=$(printf %s "$k" | tr -d "\"'")
  echo "${ref%:} $(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $k" http://litellm:4000/v1/models) $(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $k" http://litellm:4000/key/list)"
done
EOF
```

Expected: one line per [model provider](cell.md#connect-the-models), such as `LITELLM_OPENAI_API_KEY 200 403`. The key may list models but not manage keys. `401` means LiteLLM does not know the key, and `200` in the last column means the key can manage keys, as the master key can: replace it with a [virtual key](litellm.md#create-a-virtual-key-for-a-cell).

```sh
( set -a; . ~/runtime-services/litellm/secrets/proxy.env
  for v in "$LITELLM_MASTER_KEY" "$LITELLM_SALT_KEY" "$ANTHROPIC_API_KEY"; do
    [ -n "$v" ] && grep -rlF -- "$v" "$CELL" "$PROJECT"
  done; echo "search finished" )                                                  # search finished
```

The LiteLLM master key, the salt key, and the provider key appear nowhere in the Cell directory or the project. Neither command prints a key.

## What the check does not cover

The agent can still read and change every file in the four mounts, use the Cell's virtual keys, and send what it reads to any public address. [The architecture](../../README.md#runtime-cell-architecture) lists this remaining risk; limit each Cell's project and keys to the work it needs.
