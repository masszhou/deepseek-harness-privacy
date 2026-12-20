---
name: dsh-fork-upstream-sync
description: Use in the deepseek-harness privacy fork whenever upstream DeepSeek Harness is involved — checking for a new upstream release, summarizing or evaluating it, deciding whether or which features to follow, or merging an upstream tag — to collect the release facts, classify every new feature into A (not shipped), B (optional, off by default), or C (loaded by default) with a privacy decision, and archive a bilingual interactive HTML report under docs/fork-sync/.
---

# Privacy fork upstream sync

The privacy fork follows upstream by merging whole release tags and choosing features only in bundle configuration. Cherry-picking commits or deleting upstream code makes every later merge conflict, so this skill never selects features at the Git level. Each evaluated release gets a report in [docs/fork-sync/](../../../docs/fork-sync/README.md): a JSON file that holds the facts and the fork's decisions, and a self-contained HTML page that renders it in English or Chinese and lets the maintainer plan choices.

[PRIVACY-FORK.md](../../../PRIVACY-FORK.md) owns the merge procedure, the disabled-row inventory, and the allowlist test. This skill adds the report and the classification; it does not restate the merge steps.

PRIVACY-FORK.md also records the [deployment the fork serves](../../../PRIVACY-FORK.md#deployment-this-fork-serves), the maintainer's [standing decisions](../../../PRIVACY-FORK.md#standing-decisions), and the [known check results](../../../PRIVACY-FORK.md#known-check-results). Read all three before classifying or merging. A question that a standing decision answers is closed: apply the decision and do not ask it again.

## Workflow

1. **Fetch.** Add the upstream remote once, then fetch tags and the fork:

   ```sh
   git remote add upstream https://github.com/deepseek-ai/deepseek-harness.git
   git fetch upstream --tags && git fetch origin
   ```

2. **Collect.** Run the collector from the repository root:

   ```sh
   python3 -I .agents/skills/dsh-fork-upstream-sync/scripts/collect.py
   ```

   By default it reports on the newest upstream `dsh-v*` tag against the newest one that `origin/master` already contains, and writes `docs/fork-sync/<target>.json`; `--target`, `--base`, and `--fork-ref` override those choices. A rerun refreshes `facts` and keeps `curated`. The facts are the commit and diff statistics, a trial merge (`git merge-tree`) with conflicted files and fork-marked lines, upstream upgrade guides, bundle catalog changes, row changes in every shipped profile, new and removed workspace packages with a category hint, and an outbound request audit.

3. **Classify.** Write the `curated` object in the JSON (fields below). Group packages into features a maintainer would recognize, one item per feature. Every new package, every shipped-profile row change, and every upgrade guide that affects a shipped profile or an optional bundle belongs to an item. The collector's `hint` is a starting point; confirm each item by reading its bundle patch, package README, and, for anything that can send data, its `src`.

   | Category | Test | Default decision |
   |---|---|---|
   | A | The package is outside the dependency closure of `apps/cli/package.json` and outside `OPTIONAL_BUNDLES`, or it is a connector or on-demand bundle that a person installs separately. | `not-shipped` |
   | B | The package belongs to a bundle in `OPTIONAL_BUNDLES`, or a shipped package that runs only after a person configures it. | `adopt`; `pin-config` when its default sends content to a cloud service without the person having chosen a cloud feature |
   | C | A shipped profile loads the row after the merge (`facts.profileRows`). | `adopt`; `disable` when the row sends Session content, following PRIVACY-FORK.md |

   Set `privacy` from what the feature sends once loaded: `none`, `metadata` (identifiers, names, versions), or `content-cloud` (messages, recordings, files, or Session logs to a remote service). Record the review in `privacyFindings`: `ok` for a checked path that sends nothing new, `watch` for a path that needs a person's action to send, `action` for something the fork must change. Include one `ok` finding for each outbound registration pattern the collector checks.

4. **Render and check.** Render, then open the page in a browser and read it in both languages:

   ```sh
   python3 -I .agents/skills/dsh-fork-upstream-sync/scripts/render.py docs/fork-sync/<target>.json
   ```

   The renderer rejects missing translations, unknown categories or decisions, `disable` or `pin-config` without `config`, package names and evidence paths that do not exist at the target tag, and commit identifiers. `--draft` renders an incomplete report for a preview. A full render also rewrites the generated index in the README pair; re-record the pair and run the documentation checks:

   ```sh
   pnpm run verify-translation-pairing --write docs/fork-sync/README.md
   pnpm run verify-md-links && pnpm run verify-md-wrap && pnpm run verify-repository-references && pnpm run verify-concrete-terms
   ```

5. **Let the maintainer pick.** Give every item that a standing decision covers that decision, and name the decision in the item's `detail`. Send the HTML page, and list separately only the items that no standing decision covers. The maintainer changes “My pick” on any item and copies the picks as text; apply each changed pick to that item's `decision` and `config`, then render again.

6. **Merge.** Follow [After merging upstream](../../../PRIVACY-FORK.md#after-merging-upstream) and [Releases](../../../PRIVACY-FORK.md#releases): merge the tag, apply every `disable` and `pin-config` item as `# privacy fork` lines, and update the allowlists and bundle tests. Add each new `pin-config` or `disable` row to the PRIVACY-FORK.md inventory.

7. **Record the outcome.** Set `outcome.status` to `merged` (or `skipped` with `notes`), the fork tag, and the pull request number; render again and commit the report in the merge pull request.

## Report fields

`curated` is the only hand-written part of the JSON. Every text field is `{"en": "...", "zh": "..."}` with the same facts in both languages; wrap identifiers in backticks, which the page renders as code.

| Field | Content |
|---|---|
| `summary` | What the release changes and the trial merge result, in three or four sentences. |
| `recommendation` | Follow or skip, and the configuration changes the fork makes. |
| `outcome` | `status` (`proposed`, `merged`, `skipped`), `forkTag`, `pr` (number or `null`), and optional `notes`. |
| `privacyFindings[]` | `severity` (`ok`, `watch`, `action`), `title`, `detail`. |
| `items[]` | `id` (kebab-case), `category`, `decision` (`adopt`, `disable`, `pin-config`, `not-shipped`, `undecided`), `privacy`, `title`, `detail`, `packages` (package names at the target tag), optional `config` (the fork YAML lines, with the file path in a comment), and `evidence` (repository paths at the target tag). |

## Rules

- When the maintainer answers a question that no standing decision covers, add the answer to the [standing decisions](../../../PRIVACY-FORK.md#standing-decisions) table in the merge pull request, worded so that it also settles the next occurrence.
- Before reporting a failed check, compare it with the [known check results](../../../PRIVACY-FORK.md#known-check-results); report only a difference from that list, and update the list in the same pull request.
- Pushing, opening or merging a pull request, and tagging need the maintainer's consent each time.
- Report files are archives: never move or rewrite an earlier release's report except to record its outcome.
- Name tags and pull request numbers, never commit identifiers; the repository reference check rejects them in maintained files.
- Keep fork changes in fork-owned files (PRIVACY-FORK.md, `docs/fork-sync/`, this skill, the allowlist tests) and in `# privacy fork` bundle lines. Each additional upstream file the fork edits is a conflict candidate in every later merge; say so in the item that adds one.
- The page loads nothing from the network. Keep [the template](assets/report-template.html) free of external scripts, styles, fonts, and images.
