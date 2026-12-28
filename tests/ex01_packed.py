"""Check the merged TB-9707F EX01-C01 userspace without extracting it."""

import argparse
import hashlib
from pathlib import Path

from ex01_runtime import metadata

from scripts.linker_images import Erofs, open_image


def read_file(fs: Erofs, path: str, expected_label: str) -> bytes:
    nid = fs.root
    for name in path.split("/"):
        nid = fs.directory(nid)[name]
    expected_mode = 0o120777 if path == "system/system_ext" else 0o100644
    expected = (expected_mode, 0, 0, f"u:object_r:{expected_label}:s0".encode())
    if metadata(fs, path) != expected:
        raise ValueError(f"Incorrect mode, owner or label for {path}")
    return fs.read(nid)


def check_image(image: Path) -> None:
    fs = open_image(image)
    with fs.data:
        if not isinstance(fs, Erofs):
            raise TypeError(f"Expected EROFS in {image}")
        # Frozen C.01 SDK and AndroidX hashes, normalized XML, K38 overlay,
        # display XML without corner flags and NDK-checked VideoBoost library.
        if image.stem == "product":
            checks = [
                (
                    "framework/com.oplus.camera.unit.sdk.jar",
                    "system_file",
                    "4834066c0cb3454e7949a0ceff3de529291396be9bd6bcf61e6f939dbc0637c2",
                ),
                (
                    "framework/com.oplus.camera.unit.sdk.adapter.jar",
                    "system_file",
                    "c33f3a63a868ef632b4a403a669b2b00f2bf7c711c00293edd1f33f6e430ddd3",
                ),
                (
                    "etc/permissions/com.oplus.camera.unit.sdk_product.xml",
                    "system_file",
                    "5b7cee06d77b79773619a787599304b36431acd179e9ea12d3af721c7dd02cad",
                ),
            ]
        elif image.stem == "system_ext":
            # The C.01 my_stock donor contains the same MP3 under both names.
            cue = "94803e894156a6134d075599630851a03071d75db9caa98fab16afc6e8723283"
            checks = [
                ("media/audio/ui/cover.mp3", "system_file", cue),
                ("media/audio/ui/uncover.mp3", "system_file", cue),
                (
                    "framework/androidx.camera.extensions.impl.jar",
                    "system_file",
                    "68e124565aa36e4dfb86b4345d02ec38bf5455dcd36cd278223ccad5d8dc2fc6",
                ),
                (
                    "lib64/liboplusextproperty.so",
                    "system_lib_file",
                    "58a449acc7fddb8ce12e0f0491643ca179db30d1ffebdc5e55acd51775d11d07",
                ),
            ]
        else:
            checks = [
                (
                    "my_product/overlay/TB9707FPanel.apk",
                    "vendor_overlay_file",
                    "3522582e59d05b6949c7c77fdc498eb2cf671e3a5b8fc3fca61d923c6d4e5c50",
                ),
                (
                    "my_product/etc/permissions/oplus.product.display_features.xml",
                    "system_file",
                    "56b2c288dfbca2758aa91fa38811935d7cee7e15b8af4f38f08d9d7d3e86b663",
                ),
                (
                    "system/lib64/liboplusvideoboostservice.so",
                    "system_lib_file",
                    "2a0756f78d10b00ecce9fc7996f8875f503a0677e063befa32cf2bfac21f67cb",
                ),
                (
                    "system/etc/init/hw/init.zygote64.rc",
                    "system_file",
                    "f87b7f19215b26aaae28b624d43ad4416cc2cc33a1b72ee2a5ad539172ba8b4e",
                ),
            ]
            # C.01 selects a 64-bit app process independently of vendor ELF32 services.
            system = fs.directory(fs.directory(fs.root)["system"])
            binaries = fs.directory(system["bin"])
            if fs.read(binaries["app_process"]) != b"app_process64":
                raise ValueError("Unexpected app_process target")
            for name, digest in (
                (
                    "init",
                    "61ac86a67ff6c008aa3cd72dacf1042b73caeb80a98067be05b5893c8ff75abc",
                ),
                (
                    "app_process64",
                    "78d3bf52333a151a6f4859f5144de5578adf009503b792a91db307435a0f21dc",
                ),
            ):
                if hashlib.sha256(fs.read(binaries[name])).hexdigest() != digest:
                    raise ValueError(f"Changed C.01 binary: {name}")
            if read_file(fs, "system/system_ext", "system_file") != b"/system_ext":
                raise ValueError("AndroidX path alias lost")
            product = fs.directory(fs.root)["my_product"]
            overlays = fs.directory(fs.directory(product)["overlay"])
            if any(
                name.startswith("oplus_framework_res_overlay.display.product.")
                for name in overlays
            ):
                raise ValueError("Donor corner overlay retained")
            for path, label, expected in (
                (
                    "my_product/build.prop",
                    "system_file",
                    ("ro.sf.lcd_density=400", "ro.product.oplus.cpuinfo=SM8250"),
                ),
                (
                    "my_manifest/build.prop",
                    "vendor_file",
                    (
                        "ro.product.model=TB-9707F",
                        "ro.product.device=tb9707f",
                        "ro.product.first_api_level=30",
                        "ro.zygote=zygote64",
                    ),
                ),
            ):
                lines = read_file(fs, path, label).decode().splitlines()
                for prop in expected:
                    prefix = prop.split("=")[0] + "="
                    if [line for line in lines if line.startswith(prefix)] != [prop]:
                        raise ValueError(f"Expected exactly one {prop} in {path}")
        for path, label, expected_hash in checks:
            if hashlib.sha256(read_file(fs, path, label)).hexdigest() != expected_hash:
                raise ValueError(f"Incorrect content in {path}")
        print(f"{image.name} readback passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    for part in ("product", "system_ext", "system"):
        check_image(args.directory / f"{part}.erofs")
