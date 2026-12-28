"""Build or inspect the private TB-9707F Media22 archive without extracting files."""

import argparse
import hashlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

MANIFEST = Path(__file__).with_name("Media22.sha256")
PARTS = (
    "boot",
    "dtbo",
    "odm",
    "product",
    "recovery",
    "system",
    "system_ext",
    "vbmeta",
    "vbmeta_system",
    "vendor",
)
NOTICE = b"Private TB-9707F Media22 engineering snapshot. Do not flash or distribute.\n"


def pins() -> dict[str, str]:
    result = {}
    for row in MANIFEST.read_text(encoding="ascii").splitlines():
        digest, name = row.split(" *./")
        if len(bytes.fromhex(digest)) != hashlib.sha256().digest_size or name in result:
            raise ValueError("Invalid image manifest")
        result[name] = digest
    if set(result) != {part + ".img" for part in PARTS}:
        raise ValueError("Unexpected partition set")
    return result


def pack(folder: Path, output: Path) -> None:
    expected = pins()
    with zipfile.ZipFile(output, "x") as archive:
        archive.writestr(zipfile.ZipInfo("READ-FIRST.txt"), NOTICE)
        archive.writestr(zipfile.ZipInfo("SHA256SUMS"), MANIFEST.read_bytes())
        for name in expected:
            path = folder / name
            if path.is_symlink() or not path.is_file():
                raise ValueError(f"Missing or unsafe input {name}")
            with (
                path.open("rb") as source,
                archive.open(zipfile.ZipInfo(name), "w", force_zip64=True) as target,
            ):
                shutil.copyfileobj(source, target)


def verify(path: Path) -> None:
    with zipfile.ZipFile(path) as archive:
        expected = pins()
        if sorted(archive.namelist()) != sorted(
            [*expected, "READ-FIRST.txt", "SHA256SUMS"]
        ):
            raise ValueError("Unexpected or duplicate archive members")
        for name, data in (
            ("READ-FIRST.txt", NOTICE),
            ("SHA256SUMS", MANIFEST.read_bytes()),
        ):
            if (
                archive.getinfo(name).file_size != len(data)
                or archive.read(name) != data
            ):
                raise ValueError(f"Modified {name}")
        for name, digest in expected.items():
            with archive.open(name) as source:
                if hashlib.file_digest(source, "sha256").hexdigest() != digest:
                    raise ValueError(f"Image mismatch for {name}")
            print(f"OK  {name}")


def preflight() -> None:
    devices = subprocess.check_output(["adb", "devices"], text=True).splitlines()
    rows = [line.split() for line in devices[1:] if line.strip()]
    if len(rows) != 1 or len(rows[0]) != 2 or rows[0][1] != "device":
        raise ValueError("Connect exactly one authorized tablet")
    # Slot and firmware come from the recorded ZUI 15.0.418 stock baseline.
    required = {
        "ro.product.model": "TB-9707F",
        "ro.boot.slot_suffix": "_a",
        "ro.boot.flash.locked": "0",
        "ro.build.display.id": "TB-9707F_CN_OPEN_USER_Q00024.0_T_ZUI_15.0.418_ST_240116",
    }
    for prop, value in required.items():
        actual = subprocess.check_output(
            ["adb", "-s", rows[0][0], "shell", "getprop", prop], text=True
        )
        if actual.strip() != value:
            raise ValueError(f"Unsupported or unknown {prop}")
    print("Stock properties match. Installation remains disabled.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--pack", type=Path, metavar="IMAGE_DIRECTORY")
    mode.add_argument(
        "--preflight", action="store_true", help="Read stock properties via ADB"
    )
    args = parser.parse_args()
    try:
        if args.pack:
            pack(args.pack, args.archive)
        verify(args.archive)
        if args.preflight:
            preflight()
    except subprocess.CalledProcessError:
        sys.exit("ADB query failed. Stop.")
    except (ValueError, OSError, zipfile.BadZipFile) as error:
        sys.exit(f"Stop. {error}")
