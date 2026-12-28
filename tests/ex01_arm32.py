"""Create a disposable QEMU initramfs tree for the TB-9707F ELF32 loader test."""

import argparse
import hashlib
import shutil
from pathlib import Path

from scripts.linker_images import open_image

SERVICES = (
    "android.hardware.audio.service",
    "android.hardware.cas@1.2-service",
    "android.hardware.media.omx@1.0-service",
    "vendor.qti.media.c2@1.0-service",
)


def stage(part: str, image: Path, root: Path) -> None:
    fs = open_image(image)
    with fs.data:
        base = fs.directory(fs.root)
        if part == "system":
            base = fs.directory(base["system"])
        if part == "vendor":
            services = fs.directory(fs.directory(base["bin"])["hw"])
            folder = root / "vendor/bin/hw"
            folder.mkdir(parents=True)
            for name in SERVICES:
                data = fs.read(services[name])
                if not data.startswith(b"\x7fELF\x01"):
                    raise ValueError(f"Expected ELF32 service {name}")
                (folder / name).write_bytes(data)
                (folder / name).chmod(0o755)
        libraries = fs.directory(base["lib"])
        for sub in ("", "hw", "egl", "soundfx"):
            if sub and sub not in libraries:
                continue
            entries = fs.directory(libraries[sub]) if sub else libraries
            folder = root / part / "lib" / sub
            folder.mkdir(parents=True)
            for name, nid in entries.items():
                if not name.endswith(".so") or "/" in name:
                    continue
                data = fs.read(nid)
                target = folder / name
                if data.startswith(b"\x7fELF\x01"):
                    target.write_bytes(data)
                elif data.startswith(
                    (b"/vendor/lib/", b"/apex/")
                ) and b".." not in data.split(b"/"):
                    target.symlink_to(data.decode())
                else:
                    raise ValueError(f"Unexpected library {target}")


def prepare(args: argparse.Namespace) -> None:
    root = args.root
    root.mkdir()
    for directory in (
        "bin",
        "system/bin",
        "dev",
        "proc",
        "sys",
        "linkerconfig",
        "apex/com.android.runtime/bin",
    ):
        (root / directory).mkdir(parents=True)
    for part in ("system", "system_ext"):
        stage(part, args.packed / f"{part}.erofs", root)
    stage("vendor", args.vendor, root)
    for module in ("com.android.runtime", "com.android.i18n"):
        shutil.copytree(
            args.apex / module / "lib", root / "apex" / module / "lib", symlinks=True
        )
    linker = args.apex / "com.android.runtime/bin/linker"
    # Intact K44 ARM32 linker from the reviewed 186-entry packed runtime.
    if (
        hashlib.sha256(linker.read_bytes()).hexdigest()
        != "198798b05ce07f17a0952a6cad4c24b287c1f373f753e2f8768743a6890e89d2"
    ):
        raise ValueError("Unexpected runtime linker")
    shutil.copy(linker, root / "apex/com.android.runtime/bin/linker")
    (root / "system/bin/linker").symlink_to("/apex/com.android.runtime/bin/linker")
    shutil.copy(args.config, root / "linkerconfig/ld.config.txt")
    shutil.copy(args.busybox, root / "bin/busybox")
    (root / "bin/sh").symlink_to("busybox")
    shutil.copy(Path(__file__).with_name("ex01-guest-init.sh"), root / "init")
    (root / "init").chmod(0o755)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("packed", "vendor", "apex", "config", "busybox", "root"):
        parser.add_argument(arg, type=Path)
    prepare(parser.parse_args())
