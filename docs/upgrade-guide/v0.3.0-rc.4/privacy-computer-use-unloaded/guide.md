---
kind: upgrade-guide
description: "The privacy fork's Web profile no longer loads Computer use on macOS and Windows."
---
# The privacy fork's Web profile leaves Computer use unloaded

English | [中文](guide.zh.md)

## Change

Upstream retired the Computer use bundle and loads Computer use by default in the Web profile on macOS and Windows. The privacy fork sets the `ui-cua` row and the `cua-runtime` group to `disabled: true` on every platform in `packages/bundle/web-app/privacy-fork.patch.yml`. A profile that had the retired bundle switched on loses the `cua` tools and the Computer use settings entry after the upgrade; the `ui-cua.enabled` setting that startup migration writes has no effect while the row is disabled. The Linux Runtime Cell is unaffected, because upstream does not load Computer use on Linux. [PRIVACY-FORK.md](../../../../PRIVACY-FORK.md#what-this-fork-changes) lists the rows.

## Migration

1. To keep Computer use on macOS or Windows, add these rows to the profile's `cordis.patch.yml` under `$DSH_HOME/profiles/<profile>/`, or to a file passed with `dsh --patch`:

   ```yaml
   - id: ui-cua
     disabled: false
   - id: cua-runtime
     disabled: false
   ```

2. Run `dsh web --dump-config` and confirm that neither row shows `disabled: true`.
3. Without that patch no action is needed: Computer use stays unloaded.
