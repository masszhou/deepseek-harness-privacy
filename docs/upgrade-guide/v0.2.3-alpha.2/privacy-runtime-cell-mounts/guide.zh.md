---
kind: upgrade-guide
description: "隐私分支镜像把 `DSH_HOME` 移到 `/state/dsh`、`HOME` 移到 `/home/node`，Runtime Cell 模板把 `./state` 本身挂载为 `DSH_HOME`，新会话默认使用 `danger-full-access`。"
---
# 隐私分支镜像移动数据目录并默认使用完全权限

[English](guide.md) | 中文

## 变更

| 项目 | 上一版本 | 本版本 |
|---|---|---|
| 镜像中的 `DSH_HOME` | `/home/node/.dsh` | `/state/dsh` |
| Cell 的 `./state` 挂载点 | `/state`，因此宿主机上的 `DSH_HOME` 是 `./state/dsh` | `/state/dsh`，因此宿主机上的 `DSH_HOME` 是 `./state` |
| Cell 的 `./home` 挂载点和 `HOME` | `/home/agent` | `/home/node` |
| 默认 `DSH_PERMISSION_MODE` | `workspace-write` | `danger-full-access`，审批策略为 `never` |

此变更影响用上一版 [Compose 模板](../../../../container/runtime-cell/compose.yaml) 创建的 Runtime Cell，以及用 `-v dsh-home:/home/node/.dsh` 启动的容器。不迁移时，DSH 以空的 `DSH_HOME` 启动：之前的 Session、设置和 `.credentials.yaml` 不会显示，但仍保留在磁盘上。

## 迁移

1. 按 [README.zh.md](../../../../README.zh.md#build-the-image) 的说明，从当前检出目录重新构建镜像。
2. 对于 Runtime Cell，先停止它，把 DSH 数据上移一层，再替换模板副本。如果 `./state` 中除了 `dsh` 还有其他内容，`rmdir` 会失败；先移走这些内容再继续。新模板还需要该 Cell 的 internal 网络和共享服务：在运行 `podman-compose up -d` 之前，先完成[网络升级指南](../privacy-runtime-cell-network/guide.zh.md)的第 1 到 3 步。

   ```sh
   cd ~/runtime-cells/<cell>
   podman-compose down
   mv state state-old && mv state-old/dsh state && rmdir state-old
   cp /path/to/deepseek-harness-privacy/container/runtime-cell/compose.yaml .
   podman-compose up -d
   ```

3. 对于使用命名卷启动的容器，把它挂载到新路径：把 `-v dsh-home:/home/node/.dsh` 换成 `-v dsh-home:/state/dsh`。
4. 重新安装 `./home` 中脚本或虚拟环境记录了 `/home/agent` 的工具；`grep -rl /home/agent home` 会列出它们。
5. 如需保留之前的权限默认值，在 Cell 的 `compose.yaml` 的 `environment` 下设置 `DSH_PERMISSION_MODE: workspace-write`，或传入 `-e DSH_PERMISSION_MODE=workspace-write`。
6. 确认迁移结果：`ls state/sessions` 列出之前的 Session log，Web UI 中也能看到这些 Session 和已保存的 API key。
