"""Offline TB-9707F declaration screen. Never issues a compatibility verdict."""

import hashlib
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import NamedTuple

from scripts import vintf_erofs

CONTROL = Path("out/control")
DONOR = Path("out/OPD2515-C09.RTjf1td9")
FRAMEWORK = ("system", "system_ext", "product")


class Instance(NamedTuple):
    kind: str
    name: str
    version: str
    interface: str
    instance: str


def declarations(roots: list[ET.Element], level: int) -> list[Instance]:
    result = []
    for root in roots:
        for hal in root.findall("hal"):
            if hal.get("override") or hal.get("min-level"):
                raise ValueError(ET.tostring(hal))
            if int(hal.get("max-level", level)) < level:
                continue
            kind = hal.attrib["format"]
            if kind == "native":
                continue
            name = hal.findtext("name")
            versions = [v.text for v in hal.findall("version")]
            if not versions and kind == "aidl":
                versions = ["1"]
            for fq in hal.findall("fqname"):
                prefix, _, body = fq.text.rpartition("::")
                version = prefix.removeprefix("@") if prefix else versions[0]
                result.append(Instance(kind, name, version, *body.split("/", 1)))
            for iface in hal.findall("interface"):
                for inst in iface.findall("instance"):
                    for version in versions:
                        result.append(
                            Instance(
                                kind, name, version, iface.findtext("name"), inst.text
                            )
                        )
    return sorted(set(result))


def matches(actual: Instance, requirement: Instance, *, listed: bool = False) -> bool:
    if (actual.kind, actual.name, actual.interface) != (
        requirement.kind,
        requirement.name,
        requirement.interface,
    ):
        return False
    if not re.fullmatch(requirement.instance, actual.instance):
        return False
    # Separate literal matrix coverage from backward-compatible provider floors.
    major, _, minor = actual.version.rpartition(".")
    for version in requirement.version.split("|"):
        start, _, ceiling = version.partition("-")
        family, _, floor = start.rpartition(".")
        if listed and int(minor) > int(ceiling or floor):
            continue
        if major == family and int(minor) >= int(floor):
            return True
    return False


def requirements(roots: list[ET.Element]) -> list[Instance]:
    result = []
    for root in roots:
        for hal in root.findall("hal"):
            versions = "|".join(v.text for v in hal.findall("version"))
            kind = hal.attrib["format"]
            if not versions and kind == "aidl":
                versions = "1"
            for iface in hal.findall("interface"):
                for item in iface:
                    if item.tag == "name":
                        continue
                    if item.tag not in ("instance", "regex-instance"):
                        raise ValueError(item.tag)
                    pattern = (
                        re.escape(item.text) if item.tag == "instance" else item.text
                    )
                    result.append(
                        Instance(
                            kind,
                            hal.findtext("name"),
                            versions,
                            iface.findtext("name"),
                            pattern,
                        )
                    )
    return sorted(set(result))


def mismatch(node: ET.Element, config: dict[str, str]) -> str:
    key = node.findtext("key")
    value = node.find("value")
    kind = value.attrib["type"]
    if kind not in ("string", "tristate"):
        raise ValueError(f"Unsupported config type {kind}")
    wanted = f'"{value.text}"' if kind == "string" else value.text
    actual = config.get(key, "n" if kind == "tristate" else None)
    return "" if actual == wanted else f"{key} expected {wanted}, observed {actual}"


def kernel(matrix: ET.Element, release: str, config: dict[str, str]) -> list[str]:
    versions = sorted({k.attrib["version"] for k in matrix.findall("kernel")})
    result = [f"FCM {matrix.attrib['level']} kernel floors {', '.join(versions)}"]
    branch, patch = release.rsplit(".", 1)
    selected = []
    for entry in matrix.findall("kernel"):
        if entry.get("level") != matrix.get("level"):
            raise ValueError("Unexpected kernel level")
        family, floor = entry.attrib["version"].rsplit(".", 1)
        if family == branch and int(patch) >= int(floor):
            selected.append(entry)
    if not selected or selected[0].find("conditions") is not None:
        return result + [f"NO BASE KERNEL ENTRY for {release}"]
    for entry in selected:
        conditions = entry.findall("conditions/config")
        label = " AND ".join(
            c.findtext("key") + "=" + c.findtext("value") for c in conditions
        )
        if any(mismatch(c, config) for c in conditions):
            result.append(f"Inactive {label}")
            continue
        checks = entry.findall("config")
        errors = [err for c in checks if (err := mismatch(c, config))]
        result.append(
            f"{label or 'Base'}: {len(checks)} checks, {len(errors)} mismatches"
        )
        result.extend(errors)
    return result


def main() -> None:
    files = {
        str(p): p.read_bytes()
        for part in (*FRAMEWORK, "vendor", "odm")
        for p in sorted((CONTROL / part / "etc/vintf").rglob("*.xml"))
    }
    for part in FRAMEWORK:
        image = DONOR / f"{part}.img"
        for name, data in vintf_erofs.framework_files(image).items():
            files[
                f"{image}/{'system/' if part == 'system' else ''}etc/vintf/{name}"
            ] = data
    system = f"{DONOR}/system.img/system/etc/vintf"
    for suffix in ("7", "device", "6.android17"):
        path = Path(f"scratchpad/lead/donor-{suffix}.xml")
        if files[f"{system}/compatibility_matrix.{suffix}.xml"] != path.read_bytes():
            raise ValueError(f"Image differs from {path}")
    roots = {path: ET.fromstring(data) for path, data in files.items()}
    config_path = CONTROL / "kernel.config"
    files[str(config_path)] = config_path.read_bytes()
    config_text = files[str(config_path)].decode()
    config = dict(re.findall(r"^(CONFIG_\w+)=(.*)$", config_text, re.MULTILINE))
    release = re.search(r"Linux/arm64 (\d+\.\d+\.\d+) Kernel", config_text)[1]
    odm = CONTROL / "odm.img"
    files[str(odm)] = odm.read_bytes()
    for marker in (b"vintf", b"manifest.xml", b"compatibility_matrix.xml"):
        if marker in files[str(odm)]:
            raise ValueError("ODM needs direct filesystem inspection")
    vendor = roots["out/control/vendor/etc/vintf/manifest.xml"]
    level = int(vendor.attrib["target-level"])
    device_matrix = roots["out/control/vendor/etc/vintf/compatibility_matrix.xml"]
    device = declarations(
        [
            r
            for r in roots.values()
            if r.tag == "manifest" and r.get("type") == "device"
        ],
        level,
    )
    print("TB-9707F static subset only. No libvintf verdict.")
    entry = vendor.find("kernel")
    explicit = entry.get("target-level") if entry is not None else "unspecified"
    print(f"Target {level}, explicit kernel level {explicit}, kernel {release}")
    print(f"{len(device)} device instances. No VINTF filename markers in ODM image.")
    for title, prefix in (("Lineage", CONTROL), ("C.09", DONOR)):
        print(f"\n{title}")
        framework = [
            r
            for p, r in roots.items()
            if p.startswith(str(prefix))
            and r.tag == "manifest"
            and r.get("type") == "framework"
        ]
        offered = declarations(framework, level)
        print(f"{len(framework)} framework manifests, {len(offered)} instances")
        for req in requirements([device_matrix]):
            found = sorted({a.version for a in offered if matches(a, req)})
            print("Vendor matrix", *req, "observed", found or "ABSENT")
        sdk = {v.text for r in framework for v in r.findall("system-sdk/version")}
        for version in device_matrix.findall("system-sdk/version"):
            print("System SDK", version.text, "present", version.text in sdk)
        matrices = [
            r
            for p, r in roots.items()
            if p.startswith(str(prefix))
            and r.get("type") == "framework"
            and r.tag == "compatibility-matrix"
            and int(r.get("level", level)) >= level
        ]
        (target,) = [m for m in matrices if m.get("level") == str(level)]
        print(*kernel(target, release, config), sep="\n")
        for matrix in matrices:
            if matrix != target and matrix.findall("kernel"):
                floors = sorted({k.attrib["version"] for k in matrix.findall("kernel")})
                print("Additional kernel floors", matrix.get("level"), *floors)
        policy = vendor.findtext("sepolicy/version")
        policies = [
            v.text for m in matrices for v in m.findall("sepolicy/sepolicy-version")
        ]
        print("Vendor sepolicy", policy, "listed", policy in policies)
        rules = requirements(matrices)
        print(
            f"{len(matrices)} target, newer or unlevelled matrices, {len(rules)} instance patterns"
        )
        for actual in device:
            if any(matches(actual, req, listed=True) for req in rules):
                continue
            label = (
                "Unlisted version or instance"
                if any(req.name == actual.name for req in rules)
                else "Unlisted package"
            )
            print(label, *actual)
    print("\nC.09 lower level for comparison only, excluded from target check")
    print(
        *kernel(
            roots[f"{system}/compatibility_matrix.6.android17.xml"], release, config
        ),
        sep="\n",
    )
    print("\nInput SHA-256 (image subpaths identify extracted XML bytes)")
    for name, data in sorted(files.items()):
        print(hashlib.sha256(data).hexdigest(), name)


if __name__ == "__main__":
    main()
