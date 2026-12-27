# 隐私 fork 上游同步报告

[English](README.md) | 中文

本目录为隐私 fork 评估过的每个上游 DeepSeek Harness 版本保存一份报告。报告记录该版本改了什么、fork 的隐私审查如何对每个新增或变化的特性分类，以及 fork 的决定，使 fork 的同步历史在产生它的对话结束后依然可读。

合并流程和被禁用行的清单以 [PRIVACY-FORK.md](../../PRIVACY-FORK.md) 为准。报告由 [dsh-fork-upstream-sync](../../.agents/skills/dsh-fork-upstream-sync/SKILL.md) skill 生成。

## 报告

<!-- BEGIN GENERATED fork-sync-index -->
| Upstream / 上游 | Fork tag | Released / 发布 | Status / 状态 | Report / 报告 |
|---|---|---|---|---|
| `dsh-v0.4.0-rc.1` | `-` | 2026-12-26 | skipped | [HTML](dsh-v0.4.0-rc.1.html) · [JSON](dsh-v0.4.0-rc.1.json) |
| `dsh-v0.3.0-rc.4` | `dsh-v0.3.0-rc.4-privacy.1` | 2026-12-17 | merged | [HTML](dsh-v0.3.0-rc.4.html) · [JSON](dsh-v0.3.0-rc.4.json) |
| `dsh-v0.2.3-alpha.4` | `-` | 2026-12-05 | skipped | [HTML](dsh-v0.2.3-alpha.4.html) · [JSON](dsh-v0.2.3-alpha.4.json) |
| `dsh-v0.2.3-alpha.3` | `-` | 2026-11-28 | skipped | [HTML](dsh-v0.2.3-alpha.3.html) · [JSON](dsh-v0.2.3-alpha.3.json) |
<!-- END GENERATED fork-sync-index -->

## 文件

每个上游版本 tag `<tag>` 在这里有两个文件：

- `<tag>.json` 保存报告数据。采集脚本从 Git 重新计算其中的 `facts` 对象；`curated` 对象由 agent 撰写，维护者在添加该报告的 pull request 中审阅。
- `<tag>.html` 是渲染后的页面。它不从网络加载任何内容，可在英文与中文之间切换，读者规划的选择只保存在该浏览器的本地存储中。

## 插件迁移指南

合并的版本如果会破坏第三方插件，这里会有一份 `plugin-api-changes-<tag>.md`。它列出上一个已合并版本到 `<tag>` 之间被删除和改名的包、行和 API，各自的替代方式，以及如何检查迁移后的插件。它不点名任何具体插件。

- [dsh-v0.3.0-rc.4](plugin-api-changes-dsh-v0.3.0-rc.4.zh.md)，起点为 `dsh-v0.2.3-alpha.2`

## 特性分类

| 类别 | 含义 | Fork 的处理 |
|---|---|---|
| A | 未随包发布：代码随合并进入仓库，但任何 shipped profile 和插件管理器都不会加载。 | 无。 |
| B | 可选且默认关闭：随包提供、需要在插件管理器中手动开启的 bundle。 | 阅读开启后会发送什么；如果上游默认值会把内容发往云服务，就在 fork 的 bundle 配置中固定一个本地默认值。 |
| C | 默认加载：合并后 shipped profile 会加载的行。 | 为 allowlist 审查它；发送 Session 内容的行用带 `# privacy fork` 注释的配置禁用。 |
