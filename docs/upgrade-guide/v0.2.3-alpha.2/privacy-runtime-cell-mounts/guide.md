---
kind: upgrade-guide
description: "The privacy image moves `DSH_HOME` to `/state/dsh` and `HOME` to `/home/node`, the Runtime Cell template mounts `./state` as `DSH_HOME` itself, and new sessions start in `danger-full-access`."
---
# The privacy image moves its data directories and defaults to Full access

English | [中文](guide.zh.md)

## Change

| Item | Previous release | This release |
|---|---|---|
| `DSH_HOME` in the image | `/home/node/.dsh` | `/state/dsh` |
| Cell `./state` mount | `/state`, so `DSH_HOME` was `./state/dsh` on the host | `/state/dsh`, so `DSH_HOME` is `./state` on the host |
| Cell `./home` mount and `HOME` | `/home/agent` | `/home/node` |
| Default `DSH_PERMISSION_MODE` | `workspace-write` | `danger-full-access`, approval policy `never` |

This affects Runtime Cells created from the previous [compose template](../../../../container/runtime-cell/compose.yaml) and containers started with `-v dsh-home:/home/node/.dsh`. Without migration, DSH starts with an empty `DSH_HOME`: earlier Sessions, settings, and `.credentials.yaml` do not appear, but stay on disk.

## Migration

1. Rebuild the image from this checkout as [README.md](../../../../README.md#build-the-image) describes.
2. For a Runtime Cell, stop it, move its DSH data up one level, and replace its template copy. `rmdir` fails if `./state` held anything besides `dsh`; move that content before continuing. The new template also needs the Cell's internal network and the shared services: complete steps 1 to 3 of the [network upgrade guide](../privacy-runtime-cell-network/guide.md) before `podman-compose up -d`.

   ```sh
   cd ~/runtime-cells/<cell>
   podman-compose down
   mv state state-old && mv state-old/dsh state && rmdir state-old
   cp /path/to/deepseek-harness-privacy/container/runtime-cell/compose.yaml .
   podman-compose up -d
   ```

3. For a container started with the named volume, mount it at the new path: replace `-v dsh-home:/home/node/.dsh` with `-v dsh-home:/state/dsh`.
4. Reinstall tools in `./home` whose scripts or virtual environments record `/home/agent`; `grep -rl /home/agent home` lists them.
5. To keep the previous permission default, set `DSH_PERMISSION_MODE: workspace-write` under `environment` in the Cell's `compose.yaml`, or pass `-e DSH_PERMISSION_MODE=workspace-write`.
6. Confirm the migration: `ls state/sessions` lists the earlier Session logs, and the Web UI shows them and the saved API key.
