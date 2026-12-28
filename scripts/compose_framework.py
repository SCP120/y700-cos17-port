"""Combine ColorOS with the matching TB-9707F level 7 hardware requirements."""

import argparse
import pathlib
import re
import xml.etree.ElementTree as ET

from scripts import vintf, vintf_erofs


def compose(destination: pathlib.Path, *, export: pathlib.Path | None = None) -> None:
    """Keep donor requirements and import complete control clauses, never synthetic stubs."""
    matrix_dir = vintf.CONTROL / "system/etc/vintf"
    vendor_dir = vintf.CONTROL / "vendor/etc/vintf"
    vendor = ET.parse(vendor_dir / "manifest.xml").getroot()
    if vendor.get("target-level") != "7":
        raise ValueError("Expected the level 7 TB-9707F control")
    level = int(vendor.attrib["target-level"])
    manifests = [
        vendor,
        *(ET.parse(f).getroot() for f in (vendor_dir / "manifest").glob("*.xml")),
    ]
    declarations = vintf.declarations(manifests, level)
    if not declarations:
        raise ValueError("No hardware declarations")
    source = export or vintf.DONOR
    donor = vintf_erofs.framework_files(source / "system.img")
    target_name = "compatibility_matrix.7.xml"
    device_name = "compatibility_matrix.device.xml"
    target = ET.fromstring(donor[target_name])
    device = ET.fromstring(donor[device_name])
    reference = ET.parse(matrix_dir / target_name).getroot()
    if target.attrib != reference.attrib or target.get("level") != "7":
        raise ValueError("Mismatched framework matrix headers")
    config_text = (vintf.CONTROL / "kernel.config").read_text()
    config = dict(re.findall(r"^(CONFIG_\w+)=(.*)$", config_text, re.MULTILINE))
    release = re.search(r"Linux/arm64 (\d+\.\d+\.\d+) Kernel", config_text)
    if not release or release[1] != "4.19.325":
        raise ValueError("Expected the inspected LineageOS 24 kernel")
    blocks = reference.findall(f"kernel[@version='{release[1]}']")
    if (
        not blocks
        or not blocks[0].findall("config")
        or target.findall("kernel[@version='4.19.325']")
    ):
        raise ValueError("Missing or duplicate kernel baseline")
    # Retain conditional checks and the complete base from the same FCM level.
    position = list(target).index(target.find("kernel"))
    target[position:position] = blocks
    result = vintf.kernel(target, release[1], config)
    if not any(line.startswith("Base:") for line in result) or any(
        " expected " in line for line in result
    ):
        raise ValueError("Kernel configuration conflicts with control requirements")
    packages = {
        "vendor.lenovo.hardware.battery",
        "vendor.lenovo.hardware.display",
        "vendor.lenovo.hardware.factory",
        "vendor.lenovo.hardware.misc",
        "vendor.lenovo.hardware.performance",
        "vendor.lenovo.hardware.touchscreen",
        "vendor.lineage.health",
        "vendor.lineage.livedisplay",
        "vendor.qti.hardware.audiohalext",
    }
    existing = {node.text for node in device.findall("hal/name")}
    if existing & packages:
        raise ValueError("Donor already contains control-specific requirements")
    lineage = vintf.CONTROL / "product/etc/vintf/compatibility_matrix.lineage.xml"
    additions = [
        hal
        for path in (matrix_dir / device_name, lineage)
        for hal in ET.parse(path).getroot().findall("hal")
        if hal.findtext("name") in packages
    ]
    if {hal.findtext("name") for hal in additions} != packages:
        raise ValueError("Incomplete control HAL matrix")
    device.extend(additions)
    matrices = [target, device]
    for part in vintf.FRAMEWORK:
        files = (
            donor
            if part == "system"
            else vintf_erofs.framework_files(source / f"{part}.img")
        )
        for name, data in files.items():
            if part == "system" and name in (target_name, device_name):
                continue
            root = ET.fromstring(data)
            if (
                root.tag == "compatibility-matrix"
                and int(root.get("level", level)) >= level
            ):
                matrices.append(root)
    rules = vintf.requirements(matrices)
    missing = [
        item
        for item in declarations
        if not any(vintf.matches(item, rule, listed=True) for rule in rules)
    ]
    if missing:
        raise ValueError(f"Unlisted hardware declarations: {missing}")
    outputs = {}
    for name, matrix, delta in (
        (target_name, target, blocks),
        (device_name, device, additions),
    ):
        data = ET.tostring(matrix, encoding="utf-8")
        if export:
            original = donor[name]
            prefix = original[: original.index(b"<compatibility-matrix")]
            data = prefix + data + b"\n"
            inserted = b"".join(ET.tostring(node, encoding="utf-8") for node in delta)
            if data.count(inserted) != 1 or data.replace(inserted, b"", 1) != original:
                raise ValueError(f"Unexpected EX01 matrix changes in {name}")
        outputs[name] = data
    destination.mkdir()
    for name, data in outputs.items():
        (destination / name).write_bytes(data)
    print(*result, sep="\n")
    print(f"Static coverage only. {len(declarations)} declarations matched.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=pathlib.Path)
    parser.add_argument(
        "--ex01", type=pathlib.Path, help="Staged EX01 C.01 image directory"
    )
    args = parser.parse_args()
    compose(args.destination, export=args.ex01)
