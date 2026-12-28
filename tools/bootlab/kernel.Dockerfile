FROM debian:bookworm-slim
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends clang-14 lld-14 llvm-14 make bison flex bc libssl-dev libelf-dev libc6-dev gcc kmod binutils python3 perl cpio gzip git xz-utils file libncurses-dev zstd rsync device-tree-compiler && rm -rf /var/lib/apt/lists/*
ENV PATH="/usr/lib/llvm-14/bin:${PATH}"
