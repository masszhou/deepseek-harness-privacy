---
kind: upgrade-guide
description: "Privacy 容器构建需要宿主机的 privacy Git 描述，以显示分支版本。"
---
# Privacy 容器构建需要分支版本元数据

[English](guide.md) | 中文

## 变更

Dockerfile 除 `DSH_CLIENT_COMMIT_HASH` 外，还要求 `DSH_PRIVACY_GIT_DESCRIBE`。缺少新参数的旧镜像构建命令会失败。Web UI 显示和复制 privacy 发布版本、开发提交距离及源码 commit，不再只有上游包版本和 commit。[发布参考](../../../../PRIVACY-FORK.md#releases)定义了版本格式。

## 迁移

1. 在 fork 检出目录中运行 `git fetch origin --tags`，确保 privacy 发布 tag 可用。
2. 在镜像构建命令中添加 `--build-arg DSH_PRIVACY_GIT_DESCRIBE="$(git describe --tags --match 'dsh-v*-privacy.*' --long)"`，保留 commit 参数。[宿主机准备指南](../../../runtime-cell/host-setup.zh.md#build-the-image)提供完整命令。
3. 重建镜像，然后在每个 Cell 目录中运行 `podman-compose down` 和 `podman-compose up -d`。
4. 刷新 Web UI 并点击左上角品牌。复制出的版本必须包含 `-privacy.<n>` 和构建源码的 commit。
