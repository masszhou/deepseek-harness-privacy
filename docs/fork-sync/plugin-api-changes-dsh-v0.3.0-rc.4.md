# Plugin API changes from `dsh-v0.2.3-alpha.2` to `dsh-v0.3.0-rc.4`

English | [中文](plugin-api-changes-dsh-v0.3.0-rc.4.zh.md)

This page is for an agent or author who updates a third-party DSH plugin that was written for `0.2.2-alpha.2` through `0.2.3-alpha.2` so that it runs on this fork's `0.3.0-rc.4` release. It lists the changes that stop such a plugin from loading or working, the replacement for each, and how to check the result. The fork follows upstream; plugins are updated to match DSH, never the reverse.

Every row marked "source" was checked against the source of `dsh-v0.3.0-rc.4` and, for removals, against `dsh-v0.2.3-alpha.2`. A row marked "guide" restates an upstream upgrade guide without a source check. Nothing on this page was confirmed by loading a migrated plugin.

## Where upstream records each break

An upgrade guide directory is named after the release that a reader leaves: `docs/upgrade-guide/v0.2.3-alpha.2/` describes the step from `0.2.3-alpha.2` to `0.2.3-alpha.3`. A plugin written for `0.2.3-alpha.2` therefore reads these directories in order:

| Directory | Step |
|---|---|
| [v0.2.3-alpha.2](../upgrade-guide/v0.2.3-alpha.2/) | `0.2.3-alpha.2` to `0.2.3-alpha.3`; the largest set for plugins |
| [v0.2.3-alpha.3](../upgrade-guide/v0.2.3-alpha.3/) | to `0.2.3-alpha.4` |
| [v0.2.3-alpha.4](../upgrade-guide/v0.2.3-alpha.4/) | to `0.3.0-alpha.1` |
| [v0.3.0-alpha.1](../upgrade-guide/v0.3.0-alpha.1/), [v0.3.0-rc.1](../upgrade-guide/v0.3.0-rc.1/), [v0.3.0-rc.2](../upgrade-guide/v0.3.0-rc.2/) | to `0.3.0-rc.3` |

No directory covers `0.3.0-rc.3` to `0.3.0-rc.4`; a break in that step shows only in a source diff. A plugin written for `0.2.2-alpha.2` also reads `v0.2.2-alpha.2` through `v0.2.3-alpha.1`, which this page does not summarize.

## Step 1: declare a version range that `0.3.0-rc.4` satisfies

Profile startup compares each plugin manifest with the running DSH version in `packages/boot/app-boot/src/plugin-compatibility.ts`. The check existed before this release and its logic is unchanged; only the running version changed.

- With `engines.dsh` in `package.json`, startup evaluates only that range, with prerelease versions included, and ignores `peerDependencies`.
- Without `engines.dsh`, every peer dependency named `@deepseek-ai/dsh` or `@deepseek-ai/dsh-*` must accept the running version.
- With neither, the plugin passes.

A plugin that fails is not imported. Startup prints `dsh: skipping profile bundle "<package>": <reason>` for a bundle or `dsh: disabling profile plugin row "<id>": <reason>` for a row, and continues without it.

| `engines.dsh` | Accepts `0.3.0-rc.4` |
|---|---|
| `0.2.2-alpha.2`, `=0.2.3-alpha.2` | No: an exact version |
| `^0.2.3-alpha.2` | No: a caret range on `0.x` stays inside `0.2` |
| `>=0.2.2-alpha.2` | Yes |
| `^0.3.0-rc.4`, `>=0.3.0-rc.4 <0.4.0` | Yes |

Set the range after the code changes below are made, to a range that names the release the plugin was tested on, such as `>=0.3.0-rc.4 <0.4.0`. `dsh plugin --profile <profile> allow-version <name>@<version> --dsh-version 0.3.0-rc.4 --accept-risk` records an exemption for one exact pair of versions; it skips the check and repairs nothing, so use it only to observe the failures that follow. A plugin that compares an upstream package version with a constant in its own code fails after the exemption as well and needs that constant updated.

## Step 2: renamed and retired packages and rows

A `cordis.patch.yml` row or an import that names an old package fails at load, because the package no longer exists.

| Before | Now | Checked | Upstream guide |
|---|---|---|---|
| `@deepseek-ai/dsh-tool-executor-native`, row `tool-executor-native` | `@deepseek-ai/dsh-tool-registry-native`, row `tool-registry-native` | source | [tool-registry-roots](../upgrade-guide/v0.2.3-alpha.2/tool-registry-roots/guide.md) |
| `@deepseek-ai/dsh-tool-executor-ptc`, row `tool-executor-ptc` | `@deepseek-ai/dsh-tool-registry-ptc`, row `tool-registry-ptc` | source | same |
| `@deepseek-ai/dsh-tool-office`, row `tool-office`, tools `office_*` | `@deepseek-ai/dsh-tool-document`, row `tool-document`, tools `document_render`, `document_convert`, `document_recalculate` | source for package and row; guide for tool names | [office-tools-renamed-document](../upgrade-guide/v0.2.3-alpha.2/office-tools-renamed-document/guide.md) |
| Row `session` loading `@deepseek-ai/dsh-session` | Row `session` loads `@deepseek-ai/dsh-session-store`. `@deepseek-ai/dsh-session` remains as a library with no default export, so loading it as a plugin row fails | source | [session-store-package](../upgrade-guide/v0.2.3-alpha.3/session-store-package/guide.md) |
| `@deepseek-ai/dsh-environment*`, `dsh-tool-environment`, `dsh-client-ui-environment`, `dsh-fs-env` | `dsh-exec-host*`, `dsh-tool-exec-host`, `dsh-client-ui-exec-host`, `dsh-fs-exec-host` | guide | [exec-host-rename](../upgrade-guide/v0.2.3-alpha.4/exec-host-rename/guide.md) |
| `@deepseek-ai/dsh-client-ui-rewind`, `ctx.rewind` | Removed | guide | [client-ui-rewind-removed](../upgrade-guide/v0.3.0-alpha.1/client-ui-rewind-removed/guide.md) |
| `@deepseek-ai/dsh-cua-bundle` | Retired; this fork also keeps Computer use unloaded | guide | [cua-bundle-retired](../upgrade-guide/v0.3.0-rc.1/cua-bundle-retired/guide.md) |

New rows that a plugin may now depend on: `session-data-persisted` (service `sessionData`), `working-directory-context`, `ui-react`, and `ui-responsive` (service `uiResponsive`).

## Step 3: removed and changed Host APIs

| Before | Now | Checked | Upstream guide |
|---|---|---|---|
| `ctx.tools.schemas()`, `definitions()`, `resolve()`, `executable()`, `setExecutor()`, `register(tool, { when })` | `ctx.tools.getAll(scope?)` lists the registered definitions; `ToolStep.capture(ctx.tools, agent)` from `@deepseek-ai/dsh-tools/pipeline` gives the tools of an Agent's next step; `setRoot(registry)` replaces `setExecutor`. `schemas()` and `definitions()` have no direct replacement. Under the PTC registry `getAll()` returns only `run_code` | source | [tool-registry-roots](../upgrade-guide/v0.2.3-alpha.2/tool-registry-roots/guide.md) |
| `sessionProjectionCache.cachedSnapshot(header, keys, options)` | `ctx.sessionProjections.getProjectionsFromCache(header, keys?, { acceptLowerFormatVersion? })`, which returns `undefined` on a cache miss | source | [session-state-map](../upgrade-guide/v0.2.3-alpha.4/session-state-map/guide.md) |
| `sessionProjectionCache.coldSnapshot(header, cut, events)`, `hydratePrepared()` | `ctx.sessionData.open(id, { mode: 'read' })`, then `ctx.sessionProjections.getProjections(data)` | source for the removal and for `getProjections`; guide for the `open` call | same |
| Projection registry `checkpoint`, `restore`, `restoreFloor`, `viewCheckpoint`, `hydrate` | Removed. `stateOf`, `snapshot`, and `snapshotData` remain and are deprecated; `register()` returns a Promise of the handle | source | same |
| `ctx.sessions.prepare(id?, options?)`, `SessionStore.create(id, options)`, `Session.create`, `Session.fromRestore`, `SessionStore.fork` | `ctx.sessionData.create(...)` or `open(...)`, then `ctx.sessions.prepare(data, { mode: 'create' \| 'restore' })` or `Session.fromData(data, options)` | source for `prepare` and `fromData`; guide for the rest | [session-construction-data](../upgrade-guide/v0.2.3-alpha.3/session-construction-data/guide.md) |
| `Session`, `SessionStore` values, `appendPluginRecord`, `pluginRecordOf`, `foldSurface`, `canonicalHeader`, `headerEquals`, `validateSessionLog` imported from `@deepseek-ai/dsh-session` | Import them from `@deepseek-ai/dsh-session-store`; types stay in `@deepseek-ai/dsh-session` | source | [session-store-package](../upgrade-guide/v0.2.3-alpha.3/session-store-package/guide.md) |
| Remote `session/canOpenWorkspacePath`, `session/openWorkspacePath`, `session/workspacePathApplications` | Remote `desktopFiles/canOpen`, `desktopFiles/open`, `desktopFiles/applications`; Host method `ctx.desktopFiles.hostDesktop()` | source | [desktop-files-remote](../upgrade-guide/v0.2.3-alpha.3/desktop-files-remote/guide.md) |
| `remote.session.modelCatalog()` and related model methods | `remote.models.catalog()` and related | guide | [models-remote](../upgrade-guide/v0.2.3-alpha.3/models-remote/guide.md) |
| `ctx.agentLoop.createAgent`, `resume`, `createFromData` | `ctx.agents.create`, `resume`, `createFromData` | guide | [agent-creation-registry](../upgrade-guide/v0.2.3-alpha.4/agent-creation-registry/guide.md) |
| `ToolDefinition.environment`, `exec.environment`, `ctx.tools.setEnvironments`, codes `ENVIRONMENT_*` | `host`, `exec.host`, `ctx.tools.setHosts`, codes `HOST_*` | guide; `setHosts` in source | [exec-host-rename](../upgrade-guide/v0.2.3-alpha.4/exec-host-rename/guide.md) |
| `exec.parent` as a token | `exec.parent` is `{ token, environment }` | guide | [tool-call-parent](../upgrade-guide/v0.2.3-alpha.3/tool-call-parent/guide.md) |
| `ctx.sessionActivities.registerSource` | `ctx.sessionPanelActivities.register` | guide | [session-panel-activities-api](../upgrade-guide/v0.2.3-alpha.4/session-panel-activities-api/guide.md) |
| Subagent provider `prepareContinuable()` | `readonly continuable = true` and `inheritsParentContext` | guide | [subagent-continuable-provider](../upgrade-guide/v0.2.3-alpha.4/subagent-continuable-provider/guide.md) |
| `ctx.emit` stopping at the first listener error | Every listener runs, then `ctx.emit` throws an `AggregateError` | guide | [cordis-emit-error-isolation](../upgrade-guide/v0.2.3-alpha.3/cordis-emit-error-isolation/guide.md) |

A call to a removed method on an existing service is not caught by the version check: the plugin loads and then fails at the call. A removed method that the plugin reads without calling, such as `cache.cachedSnapshot.bind(cache)`, throws a `TypeError` where that line runs. A plugin that tests for the old method and returns early when it is missing keeps loading and silently stops doing that work, so search for such tests as well as for calls.

## Step 4: client plugins

| Change | Action | Checked | Upstream guide |
|---|---|---|---|
| React `18.3` to `19.3`. The row `ui-react` (`@deepseek-ai/dsh-client-ui-react`) supplies `react`, `react/jsx-runtime`, `react-dom`, and `react-dom/client` to client modules | Keep `react` external and import it as before; set `react` and `react-dom` to `^19.3.1` and `@types/react`, `@types/react-dom` to `~19.3`; rebuild any prebuilt client file; remove APIs that React 19 deleted. An attribute such as `inert` takes a boolean in React 19 | source for versions and the row; guide for the rest | [react-19-client-runtime](../upgrade-guide/v0.2.3-alpha.2/react-19-client-runtime/guide.md) |
| `ui-slots`, `ui-primitives`, and `ui-dockkit` load as dynamic client plugins | Import from `<package>/client` | guide | [client-packages-dynamic-plugins](../upgrade-guide/v0.2.3-alpha.2/client-packages-dynamic-plugins/guide.md) |
| Slot rendering adds wrapper elements `[data-slot-factory]`, `[data-slot-children]`, `[data-slot-item]` | Rewrite CSS that relies on the `>` child combinator across a slot | guide | [factory-content-roots](../upgrade-guide/v0.2.3-alpha.2/factory-content-roots/guide.md), [hoc-slot-children-outlet](../upgrade-guide/v0.2.3-alpha.2/hoc-slot-children-outlet/guide.md), [list-item-roots](../upgrade-guide/v0.2.3-alpha.2/list-item-roots/guide.md) |
| Standard props gain `useMediaQuery`, `useMobile`, and `useTheme` | Inject `uiResponsive` where a component uses them | guide | [responsive-standard-props](../upgrade-guide/v0.2.3-alpha.2/responsive-standard-props/guide.md), [theme-standard-prop](../upgrade-guide/v0.2.3-alpha.2/theme-standard-prop/guide.md) |
| General settings rows moved to `settings.general.group.{display,interaction,data,updates}.item` | Register under the new slot names | guide | [general-settings-group-slots](../upgrade-guide/v0.2.3-alpha.2/general-settings-group-slots/guide.md) |
| Slot `conversation.session.panel.indicator` removed; `toolCallFocus` replaced by `accepts: ['tool-call']` | Follow the guides | guide | [session-panel-indicator-removed](../upgrade-guide/v0.2.3-alpha.3/session-panel-indicator-removed/guide.md), [conversation-focus-kinds](../upgrade-guide/v0.2.3-alpha.2/conversation-focus-kinds/guide.md) |

## Step 5: behavior that a plugin may assume

These changes break no import. They change what a plugin observes.

- `tool-fs` enables `apply_patch` whenever `edit` is on, so a preset gains one tool. A plugin that compares tool names with a fixed list must add it or set `applyPatch: false` ([apply-patch-default-on](../upgrade-guide/v0.2.3-alpha.2/apply-patch-default-on/guide.md)).
- The date and time reach the model as a reminder, not as system prompt text ([time-context-reminder](../upgrade-guide/v0.2.3-alpha.2/time-context-reminder/guide.md)). The working directory reaches the system prompt through the `working-directory-context` row ([working-directory-context-plugin](../upgrade-guide/v0.2.3-alpha.4/working-directory-context-plugin/guide.md)).
- The chat preset offers only `web_search` and `web_fetch` ([chat-tools](../upgrade-guide/v0.3.0-rc.2/chat-tools/guide.md)).
- A Session records `agent-preset/selected` before its first turn ([unrecorded-session-preset](../upgrade-guide/v0.2.3-alpha.4/unrecorded-session-preset/guide.md)).
- Tool argument failures carry the code `INVALID_TOOL_ARGUMENTS` ([invalid-tool-arguments-code](../upgrade-guide/v0.2.3-alpha.2/invalid-tool-arguments-code/guide.md)).

## New: `ctx.schedule.submit`

`ctx.schedule.submit(id: ScheduleId, candidate: { text: string }): Promise<void>` delivers one observation to an existing scheduled task without using up its timed trigger. The Promise resolves when the Session inbox entry and the task receipt are stored, not when a model has answered. Input above 10 MiB of UTF-8 JSON rejects with `SOURCE_INPUT_TOO_LARGE` before delivery. The [schedule README](../../packages/schedule/schedule/README.md) has the example and the failure codes.

A plugin declares `inject: ['schedule']`. The `schedule` row loads in the `web`, `sdk`, and `sdk-preset` profiles only; under `headless`, `acp`, `sdk-minimal`, and `cua-mcp` the service is absent, so a plugin that requires it never activates there.

## What this fork removes from a plugin's reach

The rows that [PRIVACY-FORK.md](../../PRIVACY-FORK.md#what-this-fork-changes) disables provide no service in this fork. A plugin that injects a service of the feedback rows, the Session-log upload rows, or Computer use (`cuaEnabled`) stays inactive without an error.

## Find what a plugin uses

Run these in the plugin's directory, outside `node_modules`:

```sh
grep -rnE "tool-executor-(native|ptc)|tool-office|dsh-environment|dsh-tool-environment|dsh-fs-env|dsh-client-ui-rewind|dsh-cua-bundle" .
grep -rnE "tools\.(schemas|definitions|resolve|executable|setExecutor|setEnvironments)\(" .
grep -rnE "cachedSnapshot|coldSnapshot|hydratePrepared|restoreFloor|viewCheckpoint|registry\.(restore|hydrate|checkpoint)" .
grep -rnE "sessions\.prepare\(|Session\.(create|fromRestore)\(|SessionStore\.(create|fork)\(" .
grep -rnE "openWorkspacePath|canOpenWorkspacePath|workspacePathApplications|modelCatalog|agentLoop\.(createAgent|resume|createFromData)" .
grep -rnE "\"dsh\"[[:space:]]*:|\"react(-dom)?\"[[:space:]]*:" package.json
```

## Check a migrated plugin

1. Start the profile from a scratch home with the plugin as an overlay: `DSH_HOME=<empty directory> pnpm dsh --profile web --patch <plugin patch file>`. Startup must print no `skipping profile bundle` or `disabling profile plugin row` line that names the plugin, and no `did not activate` line for its rows.
2. Exercise each Host path whose API changed in Step 3 once; a load without errors does not cover a removed method that is called later.
3. For a client plugin, open the Web UI and read the browser console. A message that `react/jsx-runtime` missed the module table means the `ui-react` row is absent from the profile.
4. Set `engines.dsh` last, to the range that the plugin was run against.

## Not covered

This page does not cover the `0.3.0-rc.3` to `0.3.0-rc.4` step beyond the items above, connector and IM packages, Desktop-only APIs, or guides that affect only Computer use, forge providers, SQLite persistence, or PTC internals; the directories in the first section list them.
