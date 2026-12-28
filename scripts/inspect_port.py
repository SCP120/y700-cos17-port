"""Measure a TB-9707F stock capture and compare declared HAL names offline."""

import argparse
import pathlib
import re
import xml.etree.ElementTree as et

# Android liblp metadata_format.h defines LP_SECTOR_SIZE as 512 bytes.
SECTOR_BYTES = 512


def system_budget(layout: str) -> int:
    """Return the active group's upper bound with Lenovo vendor and ODM retained."""
    group = re.search(
        r"Name: qti_dynamic_partitions_a\s+Maximum size: (\d+) bytes", layout
    )
    if not group:
        raise ValueError("Missing slot A group ceiling")
    remaining = int(group[1])
    for partition in ("vendor_a", "odm_a"):
        counts = re.findall(
            rf"^super: .*: {partition} \((\d+) sectors\)$", layout, re.MULTILINE
        )
        if len(counts) != 1 or int(counts[0]) <= 0:
            raise ValueError(f"Expected one allocated extent for {partition}")
        remaining -= int(counts[0]) * SECTOR_BYTES
    if remaining <= 0:
        raise ValueError("No space left for system partitions")
    return remaining


def hal_names(directory: pathlib.Path) -> set[str]:
    """Collect device HAL names from the primary VINTF manifest and fragments."""
    names = set()
    for path in [
        directory / "manifest.xml",
        *sorted((directory / "manifest").glob("*.xml")),
    ]:
        root = et.parse(path).getroot()
        if root.tag != "manifest" or root.get("type") != "device":
            raise ValueError(f"Unexpected manifest in {path}")
        names.update(node.text for node in root.findall("hal/name") if node.text)
    if not names:
        raise ValueError("No device HAL declarations")
    return names


def main() -> None:
    """Report screening evidence without certifying compatibility."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=pathlib.Path)
    parser.add_argument("matrix", type=pathlib.Path)
    args = parser.parse_args()
    properties = (args.capture / "properties").read_text().splitlines()
    if "ro.boot.slot_suffix=_a" not in properties or not any(
        line.startswith("ro.build.fingerprint=Lenovo/TB-9707F_PRC/TB-9707F:")
        for line in properties
    ):
        parser.error("Expected TB-9707F PRC stock on slot A")
    directory = args.capture / "vendor/etc/vintf"
    vendor = et.parse(directory / "manifest.xml").getroot()
    matrix = et.parse(args.matrix).getroot()
    if matrix.tag != "compatibility-matrix" or matrix.get("type") != "framework":
        parser.error("Expected a framework compatibility matrix")
    declared = hal_names(directory)
    expected = {node.text for node in matrix.findall("hal/name") if node.text}
    if not expected or not matrix.get("level") or not vendor.get("target-level"):
        parser.error("Missing HAL declarations or FCM levels")
    print(
        "Logical system budget in bytes",
        system_budget((args.capture / "lpdump").read_text()),
    )
    print("Vendor target FCM", vendor.get("target-level"))
    print("Framework matrix level", matrix.get("level"))
    print("Distinct vendor HAL names", len(declared))
    print("Names shared with matrix", len(expected & declared))
    print("Matrix names absent from vendor (inventory only, not a failure list)")
    print(*sorted(expected - declared), sep="\n")


if __name__ == "__main__":
    main()
