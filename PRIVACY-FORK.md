# Privacy fork

This fork disables the built-in conversation uploads listed below. The privacy patches set nine bundle rows to `disabled: true` in three `cordis.patch.yml` files and keep the optional Voice input bundle on its local recognizer, each change marked `# privacy fork`. The [Runtime Cell](README.md#run) applies these defaults and permits agent and plugin network access.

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

D, E, G, and H stay as upstream. D runs only in the Desktop profile. E carries no conversation content and lives inside the provider adapter and the account service, so removing it would change their source code. G is a cloud feature with no local alternative that a person turns on in the plugin manager. H sends no local content.

Computer use (`ui-cua` and the `cua-runtime` group in the Web profile, and the `cua-mcp` profile) also stays as upstream. Its providers load only on macOS and Windows, so no Computer use tool exists in the Linux Runtime Cell. Its screenshots become Session attachments and reach the configured model provider as tool results, the same path as other tool output; its native helpers talk to the Host over local sockets and pipes only.

Re-enabling any path requires a deliberate patch that sets `disabled: false` on the row, in `$DSH_HOME` or through `--patch`. No Settings control does it. Cloud dictation needs that patch for `speech-to-text-deepseek` before the recognizer selection in the Voice input settings can offer it.

## Verify

```sh
pnpm dsh web --dump-config | grep -B2 'disabled: true'
pnpm exec vitest run packages/bundle/base packages/bundle/sdk-minimal packages/bundle/web-app/tests/privacy-fork.spec.ts apps/cli/tests/privacy-fork
```

The dump lists the seven Web rows above as disabled. The three bundle tests fail when a row loses its `disabled: true`.

`apps/cli/tests/privacy-fork/enabled-rows.spec.ts` composes every shipped profile (`acp`, `web`, `headless`, `sdk`, `sdk-preset`, `sdk-minimal`, `cua-mcp`) from its bundle patch files, the same way profile boot does, and compares the rows that can load, including group members and the plugins of each agent preset, with the reviewed list in `apps/cli/tests/privacy-fork/allowlist/<profile>.txt`. Each line is `<path> <package>`, followed by `disabled-when <expression>` for a row with a `!!js` condition; a nested row's path joins its ancestors' ids with `/`, such as `preset-standard/tool-bash`. A plugin entry inside any other row option fails the test until the test traverses it. The test fails when a row is added, removed, re-enabled, moved to another package, or given a different condition, and when a shipped profile has no list. It does not see new requests inside a package whose row is already listed, and it does not list the rows of optional bundles that a person turns on in the plugin manager. For the Voice input bundle it asserts the two settings above.

## After merging upstream

1. Resolve conflicts in the three `cordis.patch.yml` files by keeping every `# privacy fork` line, then run the commands above.
2. For each line that `enabled-rows.spec.ts` reports, read the row's package source for outbound requests. Disable a row that sends Session content in its bundle patch with a `# privacy fork` comment, and add its id to this page and to the bundle test of its bundle; otherwise add the line to the allowlist. Remove lines for rows that no longer load.
3. Search for new outbound paths inside already listed packages: new `ctx.deepseekLlmApiExtensions.register(` and `registerHeader(` callers, new `ctx.otel.create` callers, new hardcoded hosts under `packages/**/src`, and new request paths such as `/api/` or `/v1/` under hosts that are already listed.
4. Read the bundle patch of every optional bundle that is new or changed in `OPTIONAL_BUNDLES`. Where its default sends Session content or recordings to a cloud service although a local alternative exists, pin the local default in that patch with a `# privacy fork` comment, list it on this page, and assert it in `enabled-rows.spec.ts`.

## Releases

This fork runs as a container image that users build from a source checkout, as [README.md](README.md#run) describes; it publishes no npm package or prebuilt image, and `@deepseek-ai/dsh` on npm is the upstream build. A fork release is an annotated tag on `master` named `<upstream tag>-privacy.<n>`, for example `dsh-v0.2.3-alpha.2-privacy.1`. Upstream tags are never moved.

Client builds derive their displayed and copied version from the nearest reachable privacy tag. A tagged release shows `0.2.3-alpha.2-privacy.3`; commits after it show `0.2.3-alpha.2-privacy.3-dev.<distance>`. The sidebar appends the source commit and, in a Git checkout with local changes, `-dirty`. Container builds exclude `.git` and require `DSH_PRIVACY_GIT_DESCRIBE` alongside `DSH_CLIENT_COMMIT_HASH`, as shown in [image build](docs/runtime-cell/host-setup.md#build-the-image). The description must name the same upstream version as root `package.json`; rebuild the image and recreate the Cell to update its Web UI. Checkouts without privacy tags or an explicit description retain the upstream package version.

For a new upstream release, merge the upstream tag, not upstream `master`, into this fork's `master`, complete the steps under [After merging upstream](#after-merging-upstream), then tag the result. Until that tag exists, the nearest privacy tag names the previous upstream version and `pnpm run build` stops with a `DSH_PRIVACY_GIT_DESCRIBE` error; build the merge for verification with an explicit description such as `DSH_PRIVACY_GIT_DESCRIBE=dsh-v<upstream version>-privacy.0-1-g$(git rev-parse --short HEAD)`. Increase `<n>` for a later fork change on the same upstream release.

The fork follows every feature of a merged release unless its bundle configuration turns that feature off; it never cherry-picks upstream commits or deletes upstream code. Before merging, record the release in a [sync report](docs/fork-sync/README.md) with the [dsh-fork-upstream-sync](.agents/skills/dsh-fork-upstream-sync/SKILL.md) skill, which classifies each new feature as not shipped, optional, or loaded by default and records the fork's decision for it.

## Tests that cover upstream features

The recorded-session expected outputs under `snapshots/sdk/` and the Web suite under `apps/web/tests/` cover the upstream feedback and Session-log features. They re-enable the disabled rows for the test process only: `snapshots/sdk/recorded-uploads.patch.yml` and `recorded-feedback.patch.yml` for SDK replay, and the overlay list in `apps/web/tests/scaffold.ts` for the Web suite. `apps/web/tests/fixtures/voice-input-cloud/cordis.patch.yml` restores automatic selection and the cloud recognizer row for the cloud dictation scenario, which sends its recording to a loopback double. These runs talk to a local replay provider or a local collector, never to a production endpoint. The three bundle tests and the allowlist test under [Verify](#verify) are the checks of the shipped defaults.

Upstream package READMEs and `docs/` pages describe the upstream defaults and are unchanged; this page is the authority for what this fork loads.
