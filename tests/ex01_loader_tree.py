"""Stage packed C.01 network, media and ART loader inputs without launching Android services."""

import argparse
from pathlib import Path

from scripts.linker_images import open_image


def stage(part: str, source: Path, destination: Path, media: bool) -> None:
    fs = open_image(source)
    with fs.data:
        root = fs.directory(fs.root)
        if part == "system":
            root = fs.directory(root["system"])
        for directory in ("etc", "bin", "lib", "lib64", "framework"):
            if directory not in root:
                continue
            folder = destination / part / directory
            folder.mkdir(parents=True)
            entries = fs.directory(root[directory])
            if media and part == "vendor" and directory in ("bin", "lib64"):
                for sub in ("hw",) if directory == "bin" else ("hw", "egl"):
                    (folder / sub).mkdir()
                    for member, node in fs.directory(entries[sub]).items():
                        if "/" in member:
                            raise ValueError(f"Invalid vendor member {member!r}")
                        if (
                            directory == "bin"
                            and member
                            in (
                                "android.hardware.camera.provider@2.4-service_64",
                                "vendor.qti.hardware.display.composer-service",
                            )
                            or directory == "lib64"
                            and member.endswith(".so")
                        ):
                            copy_member(folder / sub / member, fs.read(node))
            for name, inode in entries.items():
                if name in (".", ".."):
                    continue
                if "/" in name:
                    raise ValueError(f"Invalid entry in {part}/{directory}")
                path = folder / name
                if directory == "etc":
                    if name == "linker.config.pb" or (
                        "libraries" in name and name.endswith(".txt")
                    ):
                        path.write_bytes(fs.read(inode))
                elif (
                    directory == "bin"
                    and part == "system"
                    and name
                    in (
                        "netd",
                        "bpfloader",
                        "linker64",
                        "app_process64",
                    )
                    or media
                    and part == "system"
                    and directory == "bin"
                    and name
                    in (
                        "audioserver",
                        "cameraserver",
                        "mediaserver64",
                    )
                    or directory == "lib64"
                    and name.endswith(".so")
                    and (
                        part in ("system", "system_ext", "product")
                        or (media and part == "vendor")
                    )
                ):
                    copy_member(path, fs.read(inode))


def copy_member(path: Path, data: bytes) -> None:
    if data.startswith(b"\x7fELF\x02"):
        path.write_bytes(data)
        if path.parent.name == "bin":
            path.chmod(0o755)
        return
    # Bionic links are absolute Android paths, resolved only in the container.
    if data.startswith((b"/apex/", b"/vendor/lib64/egl/")) and b".." not in data.split(
        b"/"
    ):
        path.symlink_to(data.decode())
        return
    raise ValueError(f"Expected ELF64 or Android link for {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packed", type=Path)
    parser.add_argument("vendor", type=Path)
    parser.add_argument("odm", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--media", action="store_true")
    args = parser.parse_args()
    args.destination.mkdir()
    for partition in ("system", "system_ext", "product"):
        stage(
            partition, args.packed / f"{partition}.erofs", args.destination, args.media
        )
    stage("vendor", args.vendor, args.destination, args.media)
    stage("odm", args.odm, args.destination, args.media)
