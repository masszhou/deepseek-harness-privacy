/**
 * Privacy fork: every row that a shipped profile can load, including group members and agent preset
 * plugins, appears in that profile's reviewed allowlist. An upstream merge that adds, renames,
 * re-enables, or re-conditions a row fails here until someone reviews the row and either disables it
 * in a bundle patch or adds it to the allowlist. An optional bundle whose upstream default sends recordings to a
 * cloud service keeps the local default that the fork pins.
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

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

/**
 * Split a row's `config` into the plugin entries the row mounts and the remaining plugin options.
 * A group mounts its `config` array; an agent preset mounts `config.plugins` when a session activates it.
 */
function childEntries(row: Entry): { entries: readonly Entry[]; options: unknown } {
  const config: unknown = row.config
  if ((row.group === true || row.name === 'cordis:group') && Array.isArray(config)) {
    return { entries: config as Entry[], options: undefined }
  }
  if (row.name === '@deepseek-ai/dsh-agent-preset' && isRecord(config) && Array.isArray(config.plugins)) {
    const { plugins, ...options } = config
    return { entries: plugins as Entry[], options }
  }
  return { entries: [], options: config }
}

/** Reject a plugin entry inside options that {@link childEntries} does not traverse, so it cannot bypass review. */
function assertNoUntraversedEntries(value: unknown, where: string): void {
  if (Array.isArray(value)) {
    for (const [index, item] of value.entries()) assertNoUntraversedEntries(item, `${where}[${String(index)}]`)
    return
  }
  if (!isRecord(value)) return
  if (typeof value.id === 'string' && typeof value.name === 'string' && /^(?:@|cordis:|\.{1,2}\/)/.test(value.name)) {
    throw new Error(`${where} holds plugin entry ${value.id} (${value.name}); extend childEntries() to traverse it`)
  }
  for (const [key, item] of Object.entries(value)) assertNoUntraversedEntries(item, `${where}.${key}`)
}

/**
 * Render each row that can load as `<path> <name>`, plus `disabled-when <expr>` for a `!!js` condition.
 * A nested row's path joins its ancestors' ids with `/`, such as `preset-standard/tool-bash`.
 */
function loadableRows(entries: readonly Entry[], prefix = '', out: string[] = []): string[] {
  for (const row of entries) {
    const path = `${prefix}${row.id}`
    // YAML `!!js` values reach the entry as `{ __jsExpr }`, outside the declared boolean type.
    const disabled: unknown = row.disabled
    if (disabled === true) continue
    if (isRecord(disabled) && typeof disabled.__jsExpr === 'string') {
      out.push(`${path} ${row.name} disabled-when ${disabled.__jsExpr}`)
    } else if (disabled === undefined || disabled === null || disabled === false) {
      out.push(`${path} ${row.name}`)
    } else {
      throw new Error(`row ${path} has an unrecognized disabled value ${JSON.stringify(disabled)}`)
    }
    const { entries: children, options } = childEntries(row)
    assertNoUntraversedEntries(options, `${path}.config`)
    loadableRows(children, `${path}/`, out)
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

describe('privacy fork optional bundle defaults', () => {
  it('keeps voice input recordings on the machine running DSH', () => {
    const rows = composeEntries([bundleLayer('@deepseek-ai/dsh-experimental-voice-input-bundle')])
    expect(rows.find(row => row.id === 'speech-to-text')?.config).toMatchObject({ defaultProvider: 'sensevoice-local' })
    expect(rows.find(row => row.id === 'speech-to-text-deepseek')?.disabled).toBe(true)
  })
})
