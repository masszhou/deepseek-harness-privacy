# Container build of the DeepSeek Harness privacy fork; the supported way to run this repository.
# Works with `docker build` and `podman build`. README.md#run lists the run commands.

ARG NODE_IMAGE=docker.io/library/node:24-bookworm

# Build stage: package downloads, the musl toolchain, and the build cache stay here.
FROM ${NODE_IMAGE} AS build
RUN apt-get update \
 && apt-get install -y --no-install-recommends musl-tools \
 && rm -rf /var/lib/apt/lists/*
RUN npm install --global --no-fund --no-audit pnpm@11.28.5
WORKDIR /opt/dsh
COPY . .
# The build context excludes .git, so the Web build metadata takes the commit from
# `--build-arg DSH_CLIENT_COMMIT_HASH=$(git rev-parse HEAD)` and rejects a missing value.
ARG DSH_CLIENT_COMMIT_HASH=
ENV DSH_CLIENT_COMMIT_HASH=${DSH_CLIENT_COMMIT_HASH}
# CI=true keeps pnpm non-interactive and skips the git-hook installer.
# The final native build adds the static Landlock launcher, so the shell sandbox works inside the container.
RUN CI=true pnpm install --frozen-lockfile \
 && pnpm run build:artifacts \
 && node --import tsx/esm native/system/scripts/build.ts

# Runtime stage: the built checkout, read-only to the unprivileged `node` user.
# The base image keeps git, curl, and python3 for the agent's shell commands.
FROM ${NODE_IMAGE}
COPY --from=build /opt/dsh /opt/dsh
RUN mkdir -p /home/node/.dsh /workspace && chown node:node /home/node/.dsh /workspace
USER node
# The source launch runs from /workspace, so tsx takes the repository tsconfig explicitly.
ENV DSH_HOME=/home/node/.dsh \
    DSH_PUBLIC_URL=http://127.0.0.1:3080/ \
    TSX_TSCONFIG_PATH=/opt/dsh/tsconfig.json
VOLUME ["/home/node/.dsh"]
WORKDIR /workspace
EXPOSE 3080
# `dsh web` rejects wildcard bind addresses, so it binds the container's own address, or
# DSH_BIND_HOST when set (Podman's pasta network forwards to 127.0.0.1).
# DSH_PUBLIC_URL is the URL the host browser opens and must name the published host port.
ENTRYPOINT ["/bin/sh", "-c", "exec node --import /opt/dsh/node_modules/tsx/dist/esm/index.mjs /opt/dsh/apps/cli/src/bin.ts web --no-open --host \"${DSH_BIND_HOST:-$(hostname -i | cut -d ' ' -f 1)}\" --port 3080 --public-url \"$DSH_PUBLIC_URL\" \"$@\"", "dsh"]
