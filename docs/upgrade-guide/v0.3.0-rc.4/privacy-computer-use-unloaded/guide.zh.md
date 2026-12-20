---
kind: upgrade-guide
description: "Privacy 分支的 Web profile 在 macOS 和 Windows 上不再加载自动电脑操作。"
---
# Privacy 分支的 Web profile 不加载自动电脑操作

[English](guide.md) | 中文

## 变更

上游已退役自动电脑操作（Computer use）bundle，并在 macOS 和 Windows 的 Web profile 中默认加载自动电脑操作。Privacy 分支在 `packages/bundle/web-app/privacy-fork.patch.yml` 中把 `ui-cua` 行和 `cua-runtime` 组在所有平台上设为 `disabled: true`。此前开启了已退役 bundle 的 profile，升级后会失去 `cua` 工具和自动电脑操作的设置入口；启动迁移写入的 `ui-cua.enabled` 设置在该行被禁用期间不起作用。Linux Runtime Cell 不受影响，因为上游在 Linux 上不加载自动电脑操作。[PRIVACY-FORK.md](../../../../PRIVACY-FORK.md#what-this-fork-changes) 列出了这些行。

## 迁移

1. 如需在 macOS 或 Windows 上继续使用自动电脑操作，把下面的行加入 `$DSH_HOME/profiles/<profile>/` 下该 profile 的 `cordis.patch.yml`，或加入通过 `dsh --patch` 传入的文件：

   ```yaml
   - id: ui-cua
     disabled: false
   - id: cua-runtime
     disabled: false
   ```

2. 运行 `dsh web --dump-config`，确认这两行都不再显示 `disabled: true`。
3. 不添加该补丁则无需任何操作：自动电脑操作保持不加载。
