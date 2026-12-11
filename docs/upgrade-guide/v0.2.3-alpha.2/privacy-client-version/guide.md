---
kind: upgrade-guide
description: "Privacy container builds require the host's privacy Git description to display the fork version."
---
# Privacy container builds require fork version metadata

English | [中文](guide.zh.md)

## Change

The Dockerfile requires `DSH_PRIVACY_GIT_DESCRIBE` in addition to `DSH_CLIENT_COMMIT_HASH`. Existing image build commands without the new argument fail. The Web UI displays and copies the privacy release, development distance, and source commit instead of only the upstream package version and commit. The [release reference](../../../../PRIVACY-FORK.md#releases) defines the version format.

## Migration

1. In the fork checkout, run `git fetch origin --tags` so privacy release tags are available.
2. Add `--build-arg DSH_PRIVACY_GIT_DESCRIBE="$(git describe --tags --match 'dsh-v*-privacy.*' --long)"` to your image build command, keeping the commit argument. The [host setup guide](../../../runtime-cell/host-setup.md#build-the-image) has the complete command.
3. Rebuild the image, then run `podman-compose down` and `podman-compose up -d` in each Cell directory.
4. Reload the Web UI and click its top-left brand. The copied version must contain `-privacy.<n>` and the built source commit.
