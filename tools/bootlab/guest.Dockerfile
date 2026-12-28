FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends qemu-system-arm qemu-utils fdisk e2fsprogs device-tree-compiler && rm -rf /var/lib/apt/lists/*
