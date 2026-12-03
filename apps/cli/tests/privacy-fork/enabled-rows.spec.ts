/**
 * Privacy fork: every row that a shipped profile can load appears in that profile's reviewed allowlist.
 * An upstream merge that adds, renames, re-enables, or re-conditions a row fails here until someone
 * reviews the row and either disables it in a bundle patch or adds it to the allowlist.
 */

import { readdirSync, readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import type { PatchOptions } from '@deepseek-ai/cordis-plugin-include'
import { bundlePatchPaths, composeEntries, loadOverlayPatches, readProfileManifest } from '@deepseek-ai/dsh-app-boot'
import { PROFILE_TEMPLATES } from '@deepseek-ai/dsh-official-bundles'

const BIN = 'privacy-fork allowlist test'
const ALLOWLIST_DIR = fileURLToPath(new URL('./allowlist/', import.meta.url))
const requireFromCli = createRequire(import.meta.url)

type Entry = ReturnType<typeof composeEntries>[number]

/** Load every patch file a bundle package declares in `dsh.bundle.patch`, in application order. */
function bundleLayer(packageName: string): PatchOptions[] {
  const packageDir = dirname(requireFromCli.resolve(`${packageName}/package.json`))
  const bundle = readProfileManifest(BIN, packageDir).dsh?.bundle
  if (bundle === undefined) throw new Error(`${packageName} declares no dsh.bundle`)
  return bundlePatchPaths(packageDir, bundle).flatMap(file => loadOverlayPatches(BIN, file))
}

/** Render each row that can load as `<id> <name>`, plus `disabled-when <expr>` for a `!!js` condition. */
function loadableRows(entries: readonly Entry[], out: string[] = []): string[] {
  for (const row of entries) {
    // YAML `!!js` values reach the entry as `{ __jsExpr }`, outside the declared boolean type.
    const disabled: unknown = row.disabled
    if (disabled === true) continue
    if (typeof disabled === 'object' && disabled !== null && '__jsExpr' in disabled && typeof disabled.__jsExpr === 'string') {
      out.push(`${row.id} ${row.name} disabled-when ${disabled.__jsExpr}`)
    } else if (disabled === undefined || disabled === null || disabled === false) {
      out.push(`${row.id} ${row.name}`)
    } else {
      throw new Error(`row ${row.id} has an unrecognized disabled value ${JSON.stringify(disabled)}`)
    }
    // A group keeps its rows in its configuration.
    if ((row.group === true || row.name === 'cordis:group') && Array.isArray(row.config)) {
      loadableRows(row.config as Entry[], out)
    }
  }
  return out
}

/** Read an allowlist file, ignoring blank lines and `#` comments. */
function readAllowlist(profile: string): string[] {
  return readFileSync(`${ALLOWLIST_DIR}${profile}.txt`, 'utf8')
    .split('\n')
    .map(line => line.trim())
    .filter(line => line !== '' && !line.startsWith('#'))
    .sort()
}

describe('privacy fork enabled-row allowlist', () => {
  it.each(Object.entries(PROFILE_TEMPLATES))('profile %s loads only reviewed rows', (profile, template) => {
    const rows = loadableRows(composeEntries(template.bundles.map(bundleLayer))).sort()
    expect(rows, `review the difference, then update apps/cli/tests/privacy-fork/allowlist/${profile}.txt`)
      .toEqual(readAllowlist(profile))
  })

  it('keeps exactly one allowlist per shipped profile', () => {
    const files = readdirSync(ALLOWLIST_DIR).map(file => file.replace(/\.txt$/, '')).sort()
    expect(files).toEqual(Object.keys(PROFILE_TEMPLATES).sort())
  })
})
