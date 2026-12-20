# Privacy fork

This fork disables the built-in conversation uploads listed below. The privacy patches set nine bundle rows to `disabled: true` in three `cordis.patch.yml` files and keep the optional Voice input bundle on its local recognizer, each change marked `# privacy fork`. A fork-owned patch layer, `packages/bundle/web-app/privacy-fork.patch.yml`, keeps Computer use out of the Web profile. The [Runtime Cell](README.md#run) applies these defaults and permits agent and plugin network access.

## What upstream sends

| # | Path | Trigger | Content | Destination | Upstream default |
|---|---|---|---|---|---|
| A | `session-log-deepseek` | Every request to the official DeepSeek API | The complete canonical Session log, incrementally, as the `dsh_session_log` request field, and the headers `x-deepseek-harness-session-type` and `x-deepseek-harness-subagent-parent-session-id` | Official DeepSeek API | On; Web switch in Settings → General |
| B | `session-telemetry-otel` | Like, Dislike, the feedback dialog, or `/feedback` | The complete Session log up to the feedback event, with the anonymous user id, for every model provider | `dsh-otel-collector.deepseeksvc.com` | On (`FEEDBACK_ONLY`); `DSH_TELEMETRY_DISABLED` or `DSH_TELEMETRY_MODE=DISABLED` opts out |
| C | `plugin-package-inventory-deepseek` | Every request to the official DeepSeek API | Names and versions of active plugin packages, as `dsh_plugin_packages` | Official DeepSeek API | On; no switch |
| D | `product-analytics` with `desktop-product-telemetry` | Desktop UI clicks | Event names, Session ids, model names, OS and CPU facts, device and account ids; no message content | `dsh-otel-collector.deepseeksvc.com` | On in the Desktop profile; the row is disabled in every other profile, including Web |
| E | `llm-deepseek` identity headers | Requests through the DeepSeek providers `llm-deepseek-api-key` and `llm-deepseek-account`; other providers such as OpenAI and Anthropic send neither header | Random UUID from `$DSH_HOME/.anonymous-user-id` as `x-deepseek-harness-user-id`, and the Session id as `x-deepseek-harness-session-id`; a request that uses a DeepSeek account credential also carries `x-client-platform` (`web` outside Desktop) and `x-client-version` | The configured DeepSeek endpoint | On; no switch |
| F | `speech-to-text-deepseek` in the optional Voice input bundle | Each dictation, after a person enables the bundle and signs in with a DeepSeek account | The audio recording | `/v1/tools/asr` on the DeepSeek account deployment | Off until the bundle is enabled; then automatic selection prefers this cloud recognizer over the local one |
| G | `text-to-speech-deepseek` in the optional Read aloud bundle | Each read-aloud request, after a person enables the bundle and signs in with a DeepSeek account | The text of the message being read | `/v1/tools/tts` on the DeepSeek account deployment | Off until the bundle is enabled; the bundle has no local synthesizer |
| H | `deepseek-chat-import` | A person starts an import from their DeepSeek account in the Web UI | The account credential; no local Session content. The export archive is downloaded to this machine | `/api/v0/chat_history/export` and `/api/v0/chat_history/download` on the DeepSeek Platform, then the signed download link | Loaded; runs only on that action |

## What this fork changes

| Row | Bundle | Effect |
|---|---|---|
| `session-telemetry-otel` | base | B closed: the uploader never loads, so no feedback event can release a Session log, and `DSH_TELEMETRY_MODE` cannot turn it back on |
| `command-feedback` | base | The `/feedback` command and the `sessionFeedback` Remote are absent |
| `message-feedback` | web-app | The per-message rating service is absent |
| `ui-message-feedback` | web-app | Like and Dislike buttons and the feedback dialog are absent from the Web UI |
| `session-log-deepseek` | base, sdk-minimal | A closed: official DeepSeek API requests carry no `dsh_session_log` |
| `ui-settings-session-log` | web-app | The Settings → General upload switch is absent, so A cannot be re-enabled from the UI |
| `plugin-package-inventory-deepseek` | base, sdk-minimal | C closed: requests carry no `dsh_plugin_packages` |
| `speech-to-text-deepseek` | voice-input-bundle (optional) | F closed: the cloud recognizer never registers, so no recording leaves the machine through dictation |
| `speech-to-text` option `defaultProvider` | voice-input-bundle (optional) | Set to `sensevoice-local` in place of `auto`, so the selection names the local recognizer even if the cloud row is re-enabled. The local recognizer downloads its model from `huggingface.co` or `hf-mirror.com` on first use and uploads nothing |
| `ui-cua`, `cua-runtime` | web-app, in `privacy-fork.patch.yml` | Computer use is absent from the Web profile on every platform: no `cua` tools, no settings entry, and no native helper build or start. Upstream loads it by default on macOS and Windows |

D, E, G, and H stay as upstream. D runs only in the Desktop profile. E carries no conversation content and lives inside the provider adapter and the account service, so removing it would change their source code. G is a cloud feature with no local alternative; its Read aloud bundle, like the Voice input bundle, is one of the optional bundles that no shipped profile selects, so it stays unloaded until a person turns it on in the plugin manager. H sends no local content.

Computer use is unloaded in the Web profile because this fork serves the Linux Runtime Cell, where upstream never loads it either; a later fork release decides whether to adopt it. Upstream's `cua.patch.yml` is unchanged, and `privacy-fork.patch.yml` follows it in the Web bundle's `dsh.bundle.patch` list. Where it loads, its screenshots become Session attachments and reach the configured model provider as tool results, and its native helpers talk to the Host over local sockets and pipes only. The `cua-mcp` profile stays as upstream: it runs only when a person launches that profile. The optional Office frame forwarding bundle reconfigures a member of the `cua-runtime` group, so it has no effect while that group is disabled.

Re-enabling any path requires a deliberate patch that sets `disabled: false` on the row, in `$DSH_HOME` or through `--patch`. No Settings control does it. Computer use needs `disabled: false` on both `ui-cua` and `cua-runtime`, on macOS or Windows only. Cloud dictation needs that patch for `speech-to-text-deepseek` before the recognizer selection in the Voice input settings can offer it.

## Deployment this fork serves

The fork is for its maintainer's own use. It runs only as the Runtime Cell image that the maintainer builds from this checkout, with the `web` profile; it is never published to npm or as a prebuilt image. Models are OpenAI and Anthropic models behind the maintainer's own LiteLLM, configured in a Cell as the providers `litellm-openai` and `litellm-anthropic` ([Cell setup](docs/runtime-cell/cell.md)). No DeepSeek API key and no DeepSeek account is in use.

In that deployment, paths A, C, and E never run, because they belong to requests to the DeepSeek API, and F, G, and H are out of reach, because each needs a DeepSeek account sign-in. Path B applies to every model provider and is the closure that matters day to day. The other closures keep the same guarantee if a DeepSeek key is configured later.

## Standing decisions

The maintainer decided the questions below. A later upstream merge applies each decision without asking again and asks only about a case that none of them covers.

| Question | Decision |
|---|---|
| A new or changed row, or an optional bundle default, sends Session content, recordings, or files to a remote service | Disable the row, or pin the local alternative, in configuration; list it on this page |
| A new or changed path needs a DeepSeek API key or DeepSeek account and sends no local Session content, such as account request headers or DeepSeek chat import | Keep upstream; list it under [What upstream sends](#what-upstream-sends) |
| A cloud feature arrives as an optional bundle with no local alternative, such as Read aloud | Keep upstream; an optional bundle stays unloaded until a person turns it on, so it needs no fork line |
| Computer use | Unloaded in the Web profile on every platform; the `cua-mcp` profile stays as upstream. Keep both rows disabled when upstream renames or moves them |
| Voice input | The bundle stays on the local recognizer; its browser scenarios stay out of the Web lane |
| How to turn a feature off | Prefer a fork-owned file, such as `privacy-fork.patch.yml`, a test-side overlay, or an exclude in a test configuration, over editing an upstream row or test, so that the difference from upstream stays small |
| Which upstream release to merge | The newest upstream `dsh-v*` tag when the sync starts; a step from an alpha to a release candidate, or across skipped releases, is ordinary |
| The `-privacy.<n>` suffix inside `DSH_CLIENT_VERSION` | Keep it. Three accepted consequences: the Connectors tab asks the npm registry for a connector version that upstream never published, so installing a connector from that tab fails; a DeepSeek account request would carry the suffix in `x-client-version`; the six Web cases under [Known check results](#known-check-results) fail |
| Third-party plugins break after a merge | Plugins follow DSH. Breakage does not block the merge; write `docs/fork-sync/plugin-api-changes-<tag>.md` for it |
| Publishing | Never publish the fork to npm or as an image |
| GitHub Actions on the fork repository | Disabled in the repository settings. The workflow files stay as upstream; nothing runs them, so a pull request shows no checks, and every check runs locally. Do not enable Actions or add repository secrets |

These still need the maintainer each time: pushing, opening or merging a pull request, and tagging; a path that sends Session content and has no configuration switch; a conflict in fork-owned code (the Runtime Cell, `container/`, the privacy tests) that keeping both sides does not resolve; and any choice between following upstream and the guarantees on this page.

## Known check results

These results are expected in this fork at `dsh-v0.3.0-rc.4-privacy.1`. Compare a new failure with this list before treating it as a regression, and update the list in the merge that changes it.

- `pnpm run test:web:ci`: `settings-chrome.e2e.ts` (four cases), `desktop-locale.e2e.ts`, and `connectors-tab.e2e.ts` fail because they expect the upstream version without the `-privacy.<n>` suffix.
- The same lane on macOS: `question-composer.e2e.ts` (`cua-app-access`), `composer-focus.e2e.ts` (mobile submission), and `user-text-secret-mask.e2e.ts` also fail on an unmodified upstream `dsh-v0.3.0-rc.4` checkout. The cases that launch WebKit need Playwright's WebKit as well as its Chromium.
- `pnpm run verify-product-use` reports the packages whose only rows this fork disables.
- `pnpm run test:snapshot`: `browser-use-playwright-mcp` and `browser-use-chrome-devtools-mcp` also fail on an unmodified upstream `dsh-v0.3.0-rc.4` checkout on macOS.

## Verify

```sh
pnpm dsh web --dump-config | grep -B2 'disabled: true'
pnpm exec vitest run packages/bundle/base packages/bundle/sdk-minimal packages/bundle/web-app/tests/privacy-fork.spec.ts apps/cli/tests/privacy-fork
```

The dump lists the seven upload rows of the Web profile and the two Computer use rows as disabled. The three bundle tests fail when a row loses its `disabled: true`.

`apps/cli/tests/privacy-fork/enabled-rows.spec.ts` composes every shipped profile (`acp`, `web`, `headless`, `sdk`, `sdk-preset`, `sdk-minimal`, `cua-mcp`) from its bundle patch files, the same way profile boot does, and compares the rows that can load, including group members and the plugins of each agent preset, with the reviewed list in `apps/cli/tests/privacy-fork/allowlist/<profile>.txt`. Each line is `<path> <package>`, followed by `disabled-when <expression>` for a row with a `!!js` condition; a nested row's path joins its ancestors' ids with `/`, such as `preset-standard/tool-bash`. A plugin entry inside any other row option fails the test until the test traverses it. The test fails when a row is added, removed, re-enabled, moved to another package, or given a different condition, and when a shipped profile has no list. It does not see new requests inside a package whose row is already listed, and it does not list the rows of optional bundles that a person turns on in the plugin manager. For the Voice input bundle it asserts the two settings above.

## After merging upstream

The [standing decisions](#standing-decisions) answer the questions that earlier merges raised; apply them in every step below without asking again.

1. Resolve conflicts in the three `cordis.patch.yml` files by keeping every `# privacy fork` line, keep `./privacy-fork.patch.yml` after `./cua.patch.yml` in the `dsh.bundle.patch` list of `packages/bundle/web-app/package.json`, then run the commands above.
2. For each line that `enabled-rows.spec.ts` reports, read the row's package source for outbound requests. Disable a row that sends Session content in its bundle patch with a `# privacy fork` comment, and add its id to this page and to the bundle test of its bundle; otherwise add the line to the allowlist. Remove lines for rows that no longer load.
3. Search for new outbound paths inside already listed packages: new `ctx.deepseekLlmApiExtensions.register(` and `registerHeader(` callers, new `ctx.otel.create` callers, new hardcoded hosts under `packages/**/src`, and new request paths such as `/api/` or `/v1/` under hosts that are already listed.
4. Read the bundle patch of every optional bundle that is new or changed in `OPTIONAL_BUNDLES`. Where its default sends Session content or recordings to a cloud service although a local alternative exists, pin the local default in that patch with a `# privacy fork` comment, list it on this page, and assert it in `enabled-rows.spec.ts`.

## Releases

This fork runs as a container image that users build from a source checkout, as [README.md](README.md#run) describes; it publishes no npm package or prebuilt image, and `@deepseek-ai/dsh` on npm is the upstream build. A fork release is an annotated tag on `master` named `<upstream tag>-privacy.<n>`, for example `dsh-v0.2.3-alpha.2-privacy.1`. Upstream tags are never moved.

Client builds derive their displayed and copied version from the nearest reachable privacy tag. A tagged release shows `0.2.3-alpha.2-privacy.3`; commits after it show `0.2.3-alpha.2-privacy.3-dev.<distance>`. The sidebar appends the source commit and, in a Git checkout with local changes, `-dirty`. Container builds exclude `.git` and require `DSH_PRIVACY_GIT_DESCRIBE` alongside `DSH_CLIENT_COMMIT_HASH`, as shown in [image build](docs/runtime-cell/host-setup.md#build-the-image); rebuild the image and recreate the Cell to update its Web UI. Checkouts without privacy tags or an explicit description retain the upstream package version.

The upstream part of the version always comes from root `package.json`. After an upstream release is merged and before its first privacy tag exists, the nearest privacy tag names the previous upstream version; such builds show `<package version>-privacy.0-dev.<distance>`, for example `0.3.0-rc.4-privacy.0-dev.2836`, which sorts before that release's `privacy.1`. A privacy tag placed on a commit whose `package.json` names another version is rejected.

For a new upstream release, merge the upstream tag, not upstream `master`, into this fork's `master`, complete the steps under [After merging upstream](#after-merging-upstream), then tag the result. The first tag for an upstream release is `privacy.1`; increase `<n>` for a later fork change on the same upstream release.

The fork follows every feature of a merged release unless its bundle configuration turns that feature off; it never cherry-picks upstream commits or deletes upstream code. Before merging, record the release in a [sync report](docs/fork-sync/README.md) with the [dsh-fork-upstream-sync](.agents/skills/dsh-fork-upstream-sync/SKILL.md) skill, which classifies each new feature as not shipped, optional, or loaded by default and records the fork's decision for it.

## Tests that cover upstream features

The recorded-session expected outputs under `snapshots/sdk/` and the Web suite under `apps/web/tests/` cover the upstream feedback and Session-log features. They re-enable the disabled rows for the test process only: `snapshots/sdk/recorded-uploads.patch.yml` and `recorded-feedback.patch.yml` for SDK replay, and the overlay list in `apps/web/tests/scaffold.ts` for the Web suite. The same overlay list restores the two Computer use rows to their upstream platform condition. The Voice input browser scenarios (`apps/web/tests/voice-*.e2e.ts`) are excluded from the Web lane in `vitest.web.config.ts` until a fork release adopts Voice input; they expect upstream's automatic recognizer selection, so re-including them needs a test-side overlay that restores it. These runs talk to a local replay provider or a local collector, never to a production endpoint. The three bundle tests and the allowlist test under [Verify](#verify) are the checks of the shipped defaults.

Upstream package READMEs and `docs/` pages describe the upstream defaults and are unchanged; this page is the authority for what this fork loads.
