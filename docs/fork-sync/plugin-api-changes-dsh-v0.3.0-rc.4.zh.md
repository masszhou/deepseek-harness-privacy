# 从 `dsh-v0.2.3-alpha.2` 到 `dsh-v0.3.0-rc.4` 的插件 API 变更

[English](plugin-api-changes-dsh-v0.3.0-rc.4.md) | 中文

本页面向更新第三方 DSH 插件的 Agent 或作者：插件按 `0.2.2-alpha.2` 到 `0.2.3-alpha.2` 编写，需要在本 fork 的 `0.3.0-rc.4` 版本上运行。本页列出会让这类插件无法加载或无法工作的变更、每项变更的替代方式，以及如何检查结果。fork 跟随上游；插件随 DSH 更新，而不是反过来。

标注“源码”的行都对照 `dsh-v0.3.0-rc.4` 的源码核对过，删除项还对照了 `dsh-v0.2.3-alpha.2`。标注“指南”的行转述上游升级指南，没有核对源码。本页没有任何一项通过加载迁移后的插件来确认。

## 上游在哪里记录每项破坏性变更

升级指南目录以读者离开的版本命名：`docs/upgrade-guide/v0.2.3-alpha.2/` 描述从 `0.2.3-alpha.2` 到 `0.2.3-alpha.3` 这一步。因此按 `0.2.3-alpha.2` 编写的插件要依次阅读这些目录：

| 目录 | 步骤 |
|---|---|
| [v0.2.3-alpha.2](../upgrade-guide/v0.2.3-alpha.2/) | `0.2.3-alpha.2` 到 `0.2.3-alpha.3`；与插件相关的条目最多 |
| [v0.2.3-alpha.3](../upgrade-guide/v0.2.3-alpha.3/) | 到 `0.2.3-alpha.4` |
| [v0.2.3-alpha.4](../upgrade-guide/v0.2.3-alpha.4/) | 到 `0.3.0-alpha.1` |
| [v0.3.0-alpha.1](../upgrade-guide/v0.3.0-alpha.1/)、[v0.3.0-rc.1](../upgrade-guide/v0.3.0-rc.1/)、[v0.3.0-rc.2](../upgrade-guide/v0.3.0-rc.2/) | 到 `0.3.0-rc.3` |

没有目录覆盖 `0.3.0-rc.3` 到 `0.3.0-rc.4`；这一步的破坏性变更只能从源码 diff 中发现。按 `0.2.2-alpha.2` 编写的插件还要阅读 `v0.2.2-alpha.2` 到 `v0.2.3-alpha.1`，本页不汇总这些目录。

## 第 1 步：声明 `0.3.0-rc.4` 能满足的版本范围

Profile 启动时，`packages/boot/app-boot/src/plugin-compatibility.ts` 把每个插件的 manifest 与正在运行的 DSH 版本比较。这项检查在本次发布之前就存在，逻辑没有变化；变化的只是运行版本。

- `package.json` 中有 `engines.dsh` 时，启动只按该范围判断，包含预发布版本，并忽略 `peerDependencies`。
- 没有 `engines.dsh` 时，每个名为 `@deepseek-ai/dsh` 或 `@deepseek-ai/dsh-*` 的 peer 依赖都必须接受运行版本。
- 两者都没有时，插件通过检查。

未通过的插件不会被导入。对 bundle，启动输出 `dsh: skipping profile bundle "<package>": <reason>`；对行，输出 `dsh: disabling profile plugin row "<id>": <reason>`；然后在没有它的情况下继续启动。

| `engines.dsh` | 是否接受 `0.3.0-rc.4` |
|---|---|
| `0.2.2-alpha.2`、`=0.2.3-alpha.2` | 否：精确版本 |
| `^0.2.3-alpha.2` | 否：`0.x` 上的 caret 范围不超出 `0.2` |
| `>=0.2.2-alpha.2` | 是 |
| `^0.3.0-rc.4`、`>=0.3.0-rc.4 <0.4.0` | 是 |

完成下文的代码修改之后再设置范围，并让范围指明插件实际测试过的版本，例如 `>=0.3.0-rc.4 <0.4.0`。`dsh plugin --profile <profile> allow-version <name>@<version> --dsh-version 0.3.0-rc.4 --accept-risk` 为一对精确版本记录豁免；它只跳过检查，不修复任何问题，所以只用它来观察后续的失败。在自身代码里把上游包版本与常量比较的插件，豁免之后同样会失败，需要更新该常量。

## 第 2 步：改名和退役的包与行

`cordis.patch.yml` 中的行或 import 如果引用旧包名，会在加载时失败，因为该包已不存在。

| 之前 | 现在 | 核对方式 | 上游指南 |
|---|---|---|---|
| `@deepseek-ai/dsh-tool-executor-native`，行 `tool-executor-native` | `@deepseek-ai/dsh-tool-registry-native`，行 `tool-registry-native` | 源码 | [tool-registry-roots](../upgrade-guide/v0.2.3-alpha.2/tool-registry-roots/guide.zh.md) |
| `@deepseek-ai/dsh-tool-executor-ptc`，行 `tool-executor-ptc` | `@deepseek-ai/dsh-tool-registry-ptc`，行 `tool-registry-ptc` | 源码 | 同上 |
| `@deepseek-ai/dsh-tool-office`，行 `tool-office`，工具 `office_*` | `@deepseek-ai/dsh-tool-document`，行 `tool-document`，工具 `document_render`、`document_convert`、`document_recalculate` | 包和行为源码；工具名为指南 | [office-tools-renamed-document](../upgrade-guide/v0.2.3-alpha.2/office-tools-renamed-document/guide.zh.md) |
| 行 `session` 加载 `@deepseek-ai/dsh-session` | 行 `session` 加载 `@deepseek-ai/dsh-session-store`。`@deepseek-ai/dsh-session` 仍作为库存在，但没有默认导出，把它当插件行加载会失败 | 源码 | [session-store-package](../upgrade-guide/v0.2.3-alpha.3/session-store-package/guide.zh.md) |
| `@deepseek-ai/dsh-environment*`、`dsh-tool-environment`、`dsh-client-ui-environment`、`dsh-fs-env` | `dsh-exec-host*`、`dsh-tool-exec-host`、`dsh-client-ui-exec-host`、`dsh-fs-exec-host` | 指南 | [exec-host-rename](../upgrade-guide/v0.2.3-alpha.4/exec-host-rename/guide.zh.md) |
| `@deepseek-ai/dsh-client-ui-rewind`、`ctx.rewind` | 已删除 | 指南 | [client-ui-rewind-removed](../upgrade-guide/v0.3.0-alpha.1/client-ui-rewind-removed/guide.zh.md) |
| `@deepseek-ai/dsh-cua-bundle` | 已退役；本 fork 还保持自动电脑操作不加载 | 指南 | [cua-bundle-retired](../upgrade-guide/v0.3.0-rc.1/cua-bundle-retired/guide.zh.md) |

插件现在可以依赖的新行：`session-data-persisted`（服务 `sessionData`）、`working-directory-context`、`ui-react` 和 `ui-responsive`（服务 `uiResponsive`）。

## 第 3 步：删除和变更的 Host API

| 之前 | 现在 | 核对方式 | 上游指南 |
|---|---|---|---|
| `ctx.tools.schemas()`、`definitions()`、`resolve()`、`executable()`、`setExecutor()`、`register(tool, { when })` | `ctx.tools.getAll(scope?)` 列出已注册的定义；来自 `@deepseek-ai/dsh-tools/pipeline` 的 `ToolStep.capture(ctx.tools, agent)` 给出 Agent 下一步可用的工具；`setRoot(registry)` 取代 `setExecutor`。`schemas()` 和 `definitions()` 没有直接替代。在 PTC 注册表下 `getAll()` 只返回 `run_code` | 源码 | [tool-registry-roots](../upgrade-guide/v0.2.3-alpha.2/tool-registry-roots/guide.zh.md) |
| `sessionProjectionCache.cachedSnapshot(header, keys, options)` | `ctx.sessionProjections.getProjectionsFromCache(header, keys?, { acceptLowerFormatVersion? })`，缓存未命中时返回 `undefined` | 源码 | [session-state-map](../upgrade-guide/v0.2.3-alpha.4/session-state-map/guide.zh.md) |
| `sessionProjectionCache.coldSnapshot(header, cut, events)`、`hydratePrepared()` | 先 `ctx.sessionData.open(id, { mode: 'read' })`，再 `ctx.sessionProjections.getProjections(data)` | 删除和 `getProjections` 为源码；`open` 调用为指南 | 同上 |
| 投影注册表的 `checkpoint`、`restore`、`restoreFloor`、`viewCheckpoint`、`hydrate` | 已删除。`stateOf`、`snapshot` 和 `snapshotData` 仍在但已弃用；`register()` 返回句柄的 Promise | 源码 | 同上 |
| `ctx.sessions.prepare(id?, options?)`、`SessionStore.create(id, options)`、`Session.create`、`Session.fromRestore`、`SessionStore.fork` | 先 `ctx.sessionData.create(...)` 或 `open(...)`，再 `ctx.sessions.prepare(data, { mode: 'create' \| 'restore' })` 或 `Session.fromData(data, options)` | `prepare` 和 `fromData` 为源码；其余为指南 | [session-construction-data](../upgrade-guide/v0.2.3-alpha.3/session-construction-data/guide.zh.md) |
| 从 `@deepseek-ai/dsh-session` 导入的 `Session`、`SessionStore` 值，以及 `appendPluginRecord`、`pluginRecordOf`、`foldSurface`、`canonicalHeader`、`headerEquals`、`validateSessionLog` | 改从 `@deepseek-ai/dsh-session-store` 导入；类型仍在 `@deepseek-ai/dsh-session` | 源码 | [session-store-package](../upgrade-guide/v0.2.3-alpha.3/session-store-package/guide.zh.md) |
| Remote `session/canOpenWorkspacePath`、`session/openWorkspacePath`、`session/workspacePathApplications` | Remote `desktopFiles/canOpen`、`desktopFiles/open`、`desktopFiles/applications`；Host 方法 `ctx.desktopFiles.hostDesktop()` | 源码 | [desktop-files-remote](../upgrade-guide/v0.2.3-alpha.3/desktop-files-remote/guide.zh.md) |
| `remote.session.modelCatalog()` 及相关模型方法 | `remote.models.catalog()` 及相关方法 | 指南 | [models-remote](../upgrade-guide/v0.2.3-alpha.3/models-remote/guide.zh.md) |
| `ctx.agentLoop.createAgent`、`resume`、`createFromData` | `ctx.agents.create`、`resume`、`createFromData` | 指南 | [agent-creation-registry](../upgrade-guide/v0.2.3-alpha.4/agent-creation-registry/guide.zh.md) |
| `ToolDefinition.environment`、`exec.environment`、`ctx.tools.setEnvironments`、错误码 `ENVIRONMENT_*` | `host`、`exec.host`、`ctx.tools.setHosts`、错误码 `HOST_*` | 指南；`setHosts` 为源码 | [exec-host-rename](../upgrade-guide/v0.2.3-alpha.4/exec-host-rename/guide.zh.md) |
| `exec.parent` 是一个 token | `exec.parent` 是 `{ token, environment }` | 指南 | [tool-call-parent](../upgrade-guide/v0.2.3-alpha.3/tool-call-parent/guide.zh.md) |
| `ctx.sessionActivities.registerSource` | `ctx.sessionPanelActivities.register` | 指南 | [session-panel-activities-api](../upgrade-guide/v0.2.3-alpha.4/session-panel-activities-api/guide.zh.md) |
| Subagent provider 的 `prepareContinuable()` | `readonly continuable = true` 和 `inheritsParentContext` | 指南 | [subagent-continuable-provider](../upgrade-guide/v0.2.3-alpha.4/subagent-continuable-provider/guide.zh.md) |
| `ctx.emit` 在第一个监听器出错时停止 | 所有监听器都会运行，然后 `ctx.emit` 抛出 `AggregateError` | 指南 | [cordis-emit-error-isolation](../upgrade-guide/v0.2.3-alpha.3/cordis-emit-error-isolation/guide.zh.md) |

版本检查发现不了对现存服务上已删除方法的调用：插件能加载，然后在调用处失败。插件只读取而不调用已删除的方法时，例如 `cache.cachedSnapshot.bind(cache)`，会在该行执行处抛出 `TypeError`。先判断旧方法是否存在、不存在就提前返回的插件会继续加载，并悄悄停止那部分工作，所以除了调用，也要搜索这类判断。

## 第 4 步：client 插件

| 变更 | 处理 | 核对方式 | 上游指南 |
|---|---|---|---|
| React 从 `18.3` 升到 `19.3`。行 `ui-react`（`@deepseek-ai/dsh-client-ui-react`）向 client 模块提供 `react`、`react/jsx-runtime`、`react-dom` 和 `react-dom/client` | 保持 `react` 为 external 并照常导入；把 `react` 和 `react-dom` 设为 `^19.3.1`，`@types/react`、`@types/react-dom` 设为 `~19.3`；重新构建预编译的 client 文件；移除 React 19 已删除的 API。`inert` 这类属性在 React 19 中取布尔值 | 版本和行为源码；其余为指南 | [react-19-client-runtime](../upgrade-guide/v0.2.3-alpha.2/react-19-client-runtime/guide.zh.md) |
| `ui-slots`、`ui-primitives` 和 `ui-dockkit` 作为动态 client 插件加载 | 从 `<package>/client` 导入 | 指南 | [client-packages-dynamic-plugins](../upgrade-guide/v0.2.3-alpha.2/client-packages-dynamic-plugins/guide.zh.md) |
| Slot 渲染增加包裹元素 `[data-slot-factory]`、`[data-slot-children]`、`[data-slot-item]` | 改写跨 slot 依赖 `>` 子选择器的 CSS | 指南 | [factory-content-roots](../upgrade-guide/v0.2.3-alpha.2/factory-content-roots/guide.zh.md)、[hoc-slot-children-outlet](../upgrade-guide/v0.2.3-alpha.2/hoc-slot-children-outlet/guide.zh.md)、[list-item-roots](../upgrade-guide/v0.2.3-alpha.2/list-item-roots/guide.zh.md) |
| 标准 props 增加 `useMediaQuery`、`useMobile` 和 `useTheme` | 在用到它们的组件处注入 `uiResponsive` | 指南 | [responsive-standard-props](../upgrade-guide/v0.2.3-alpha.2/responsive-standard-props/guide.zh.md)、[theme-standard-prop](../upgrade-guide/v0.2.3-alpha.2/theme-standard-prop/guide.zh.md) |
| 通用设置行移到 `settings.general.group.{display,interaction,data,updates}.item` | 按新的 slot 名注册 | 指南 | [general-settings-group-slots](../upgrade-guide/v0.2.3-alpha.2/general-settings-group-slots/guide.zh.md) |
| Slot `conversation.session.panel.indicator` 已删除；`toolCallFocus` 由 `accepts: ['tool-call']` 取代 | 按指南处理 | 指南 | [session-panel-indicator-removed](../upgrade-guide/v0.2.3-alpha.3/session-panel-indicator-removed/guide.zh.md)、[conversation-focus-kinds](../upgrade-guide/v0.2.3-alpha.2/conversation-focus-kinds/guide.zh.md) |

## 第 5 步：插件可能依赖的行为

这些变更不会让任何 import 失败，但会改变插件观察到的行为。

- 只要 `edit` 开启，`tool-fs` 就启用 `apply_patch`，所以 preset 会多出一个工具。把工具名与固定列表比较的插件必须加入它，或设置 `applyPatch: false`（[apply-patch-default-on](../upgrade-guide/v0.2.3-alpha.2/apply-patch-default-on/guide.zh.md)）。
- 日期和时间以 reminder 的形式到达模型，不再是系统提示词文本（[time-context-reminder](../upgrade-guide/v0.2.3-alpha.2/time-context-reminder/guide.zh.md)）。工作目录通过 `working-directory-context` 行进入系统提示词（[working-directory-context-plugin](../upgrade-guide/v0.2.3-alpha.4/working-directory-context-plugin/guide.zh.md)）。
- chat preset 只提供 `web_search` 和 `web_fetch`（[chat-tools](../upgrade-guide/v0.3.0-rc.2/chat-tools/guide.zh.md)）。
- Session 在第一个轮次之前记录 `agent-preset/selected`（[unrecorded-session-preset](../upgrade-guide/v0.2.3-alpha.4/unrecorded-session-preset/guide.zh.md)）。
- 工具参数错误使用错误码 `INVALID_TOOL_ARGUMENTS`（[invalid-tool-arguments-code](../upgrade-guide/v0.2.3-alpha.2/invalid-tool-arguments-code/guide.zh.md)）。

## 新增：`ctx.schedule.submit`

`ctx.schedule.submit(id: ScheduleId, candidate: { text: string }): Promise<void>` 向已有的定时任务投递一条观测，不消耗它的定时触发。Promise 在 Session inbox 条目和任务回执都已存储时 resolve，而不是在模型作出回应时。超过 10 MiB UTF-8 JSON 的输入会在投递前以 `SOURCE_INPUT_TOO_LARGE` reject。[schedule README](../../packages/schedule/schedule/README.zh.md) 提供示例和失败错误码。

插件声明 `inject: ['schedule']`。`schedule` 行只在 `web`、`sdk` 和 `sdk-preset` profile 中加载；在 `headless`、`acp`、`sdk-minimal` 和 `cua-mcp` 下该服务不存在，所以依赖它的插件在这些 profile 中不会激活。

## 本 fork 让插件用不到的部分

[PRIVACY-FORK.md](../../PRIVACY-FORK.md#what-this-fork-changes) 禁用的行在本 fork 中不提供任何服务。注入反馈相关行、Session 日志上传相关行或自动电脑操作（`cuaEnabled`）服务的插件会保持未激活，并且不报错。

## 查找插件用到了什么

在插件目录中、`node_modules` 之外运行：

```sh
grep -rnE "tool-executor-(native|ptc)|tool-office|dsh-environment|dsh-tool-environment|dsh-fs-env|dsh-client-ui-rewind|dsh-cua-bundle" .
grep -rnE "tools\.(schemas|definitions|resolve|executable|setExecutor|setEnvironments)\(" .
grep -rnE "cachedSnapshot|coldSnapshot|hydratePrepared|restoreFloor|viewCheckpoint|registry\.(restore|hydrate|checkpoint)" .
grep -rnE "sessions\.prepare\(|Session\.(create|fromRestore)\(|SessionStore\.(create|fork)\(" .
grep -rnE "openWorkspacePath|canOpenWorkspacePath|workspacePathApplications|modelCatalog|agentLoop\.(createAgent|resume|createFromData)" .
grep -rnE "\"dsh\"[[:space:]]*:|\"react(-dom)?\"[[:space:]]*:" package.json
```

## 检查迁移后的插件

1. 用一个临时 home 启动 profile，并把插件作为 overlay 传入：`DSH_HOME=<empty directory> pnpm dsh --profile web --patch <plugin patch file>`。启动输出中不能出现点名该插件的 `skipping profile bundle` 或 `disabling profile plugin row`，也不能出现它的行 `did not activate`。
2. 把第 3 步中 API 有变化的每条 Host 路径各执行一次；加载时没有报错，并不覆盖之后才调用的已删除方法。
3. 对 client 插件，打开 Web UI 并查看浏览器控制台。提示 `react/jsx-runtime` missed the module table 表示 profile 中缺少 `ui-react` 行。
4. 最后设置 `engines.dsh`，范围取插件实际运行过的版本。

## 未覆盖的内容

除上述条目外，本页不覆盖 `0.3.0-rc.3` 到 `0.3.0-rc.4` 这一步，也不覆盖连接器和 IM 包、仅 Desktop 使用的 API，以及只影响自动电脑操作、forge provider、SQLite 持久化或 PTC 内部实现的指南；第一节中的目录列出了它们。
