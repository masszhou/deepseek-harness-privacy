# Privacy fork upstream sync reports

English | [中文](README.zh.md)

This directory keeps one report for each upstream DeepSeek Harness release that the privacy fork evaluates. A report records what the release changes, how the fork's privacy review classifies each new or changed feature, and what the fork decides, so the fork's sync history stays readable after the conversation that produced it ends.

[PRIVACY-FORK.md](../../PRIVACY-FORK.md) owns the merge procedure and the inventory of disabled rows. The [dsh-fork-upstream-sync](../../.agents/skills/dsh-fork-upstream-sync/SKILL.md) skill produces the reports.

## Reports

<!-- BEGIN GENERATED fork-sync-index -->
| Upstream / 上游 | Fork tag | Released / 发布 | Status / 状态 | Report / 报告 |
|---|---|---|---|---|
| `dsh-v0.4.0-rc.1` | `-` | 2026-12-26 | skipped | [HTML](dsh-v0.4.0-rc.1.html) · [JSON](dsh-v0.4.0-rc.1.json) |
| `dsh-v0.3.0-rc.4` | `dsh-v0.3.0-rc.4-privacy.1` | 2026-12-17 | merged | [HTML](dsh-v0.3.0-rc.4.html) · [JSON](dsh-v0.3.0-rc.4.json) |
| `dsh-v0.2.3-alpha.4` | `-` | 2026-12-05 | skipped | [HTML](dsh-v0.2.3-alpha.4.html) · [JSON](dsh-v0.2.3-alpha.4.json) |
| `dsh-v0.2.3-alpha.3` | `-` | 2026-11-28 | skipped | [HTML](dsh-v0.2.3-alpha.3.html) · [JSON](dsh-v0.2.3-alpha.3.json) |
<!-- END GENERATED fork-sync-index -->

## Files

Each upstream release tag `<tag>` has two files here:

- `<tag>.json` holds the report data. The collector script recomputes its `facts` object from Git; the agent writes its `curated` object, and the maintainer reviews it in the pull request that adds the report.
- `<tag>.html` is the rendered page. It loads nothing from the network, switches between English and Chinese, and keeps a reader's planned choices in that browser's local storage only.

## Plugin migration guides

A merged release that breaks third-party plugins gets a `plugin-api-changes-<tag>.md` page here. It lists the removed and renamed packages, rows, and APIs between the previous merged release and `<tag>`, the replacement for each, and how to check a migrated plugin. It names no particular plugin.

- [dsh-v0.3.0-rc.4](plugin-api-changes-dsh-v0.3.0-rc.4.md), from `dsh-v0.2.3-alpha.2`

## Feature categories

| Category | Meaning | Fork action |
|---|---|---|
| A | Not shipped: the code arrives with the merge, but no shipped profile or the plugin manager loads it. | None. |
| B | Optional and off by default: a shipped bundle that a person switches on in the plugin manager. | Read what it sends once enabled; pin a local default in the fork's bundle configuration when the upstream default sends content to a cloud service. |
| C | Loaded by default: a row that a shipped profile loads after the merge. | Review it for the allowlist; disable a row that sends Session content, with a `# privacy fork` comment. |
