/** Privacy fork: the Web bundle keeps feedback capture, the Session-log upload switch, and Computer use unloaded. */

import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import { parseEntryYaml } from '@deepseek-ai/cordis-plugin-include'

describe('dsh-web-app privacy fork', () => {
  it('disables the feedback and Session-log upload rows', () => {
    const path = fileURLToPath(new URL('../cordis.patch.yml', import.meta.url))
    const patches = parseEntryYaml(readFileSync(path, 'utf8')) as { insert?: { id?: string; disabled?: unknown }[] }[]
    const rows = patches.flatMap(patch => patch.insert ?? [])
    for (const id of ['message-feedback', 'ui-message-feedback', 'ui-settings-session-log']) {
      expect(rows.find(row => row.id === id)?.disabled, id).toBe(true)
    }
  })

  it('disables the Computer use rows on every platform after the patch file that inserts them', () => {
    const manifest = JSON.parse(readFileSync(fileURLToPath(new URL('../package.json', import.meta.url)), 'utf8')) as
      { dsh: { bundle: { patch: string[] } } }
    const layers = manifest.dsh.bundle.patch
    expect(layers.indexOf('./privacy-fork.patch.yml')).toBeGreaterThan(layers.indexOf('./cua.patch.yml'))
    const path = fileURLToPath(new URL('../privacy-fork.patch.yml', import.meta.url))
    const overrides = parseEntryYaml(readFileSync(path, 'utf8')) as { id?: string; disabled?: unknown }[]
    for (const id of ['ui-cua', 'cua-runtime']) {
      expect(overrides.find(row => row.id === id)?.disabled, id).toBe(true)
    }
  })
})
