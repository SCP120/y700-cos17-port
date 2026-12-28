"""Compare packed EX01 vendor dependency findings with the K44 control."""

import argparse
import tempfile
from collections import Counter
from pathlib import Path

from scripts import linker


def check_vendor_config(text: str, external: set[linker.Key]) -> None:
    """Check the observed linkerconfig output format, without emulating bionic."""
    header, _, sections = text.partition("\n[")
    if "dir.vendor = /vendor/bin/" not in header.splitlines():
        raise ValueError("Missing vendor executable mapping")
    blocks = [block for block in sections.split("\n[") if block.startswith("vendor]\n")]
    if len(blocks) != 1:
        raise ValueError("Expected one vendor section")
    values = {}
    for line in blocks[0].splitlines()[1:]:
        key, separator, value = line.partition(" = ")
        if separator:
            if key in values:
                raise ValueError(f"Duplicate vendor assignment for {key}")
            values[key] = value
    if "system" not in values.get("additional.namespaces", "").split(
        ","
    ) or "system" not in values.get("namespace.default.links", "").split(","):
        raise ValueError("No vendor default link to system")
    if values.get("namespace.system.search.paths") != "/system/${LIB}":
        raise ValueError("Unexpected system library search path")
    allowed = values.get("namespace.default.link.system.shared_libs", "").split(":")
    missing = sorted({name for _, name in external} - set(allowed))
    if missing:
        raise ValueError(f"Missing vendor link declarations: {missing}")


def screen(
    vendor: Path, system: Path
) -> tuple[
    set[str], dict[linker.Key, str], set[linker.Key], dict[str, linker.Findings]
]:
    roots, graph, edges = linker.vendor_graph(vendor, include_arm32_services=True)
    # Frozen TB-9707F K44 expanded service sample, including CAS, OMX and C2.
    counts = Counter(elf.abi for elf in graph.values())
    if len(roots) != 196 or counts != {"lib": 209, "lib64": 346}:
        raise ValueError(f"Changed vendor sample: {len(roots)} roots, {counts}")
    required = {(elf.abi, name) for elf in graph.values() for name in elf.needed}
    external = required - edges.keys()
    # The existing reader expects system.img. Keep both archives read-only.
    with tempfile.TemporaryDirectory(dir="scratchpad/linker") as folder:
        (Path(folder) / "system.img").symlink_to(system.resolve(strict=True))
        framework = linker.framework(external, Path(folder))
    if framework.keys() != external:
        raise ValueError(
            f"Missing framework providers: {sorted(external - framework.keys())}"
        )
    # Observed LLNDK boundary on the K44 service sample, counted per ABI.
    if Counter(abi for abi, _ in external) != {"lib": 13, "lib64": 14}:
        raise ValueError("Changed framework boundary, review provider inventory")
    providers = {key: graph[path] for key, path in edges.items()} | framework
    findings = {}
    differences = Counter()
    for path, elf in graph.items():
        result = linker.check(elf, providers)
        if result.missing_libraries or result.missing_symbols:
            raise ValueError(f"Unresolved dependency for {path}: {result}")
        if result.version_differences:
            differences[elf.abi] += 1
        findings[path] = result
    print(
        f"{system}: {len(framework)} providers, {len(graph)} consumers, "
        f"version differences in {dict(differences)}"
    )
    return set(roots), edges, external, findings


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control", type=Path, help="K44 archive directory")
    parser.add_argument(
        "vendor", type=Path, help="EX01 policy-adjusted Lenovo vendor.ext4"
    )
    parser.add_argument("packed", type=Path, help="Merged EX01 system.erofs")
    parser.add_argument(
        "--config", type=Path, help="Generated ld.config.txt for this build"
    )
    args = parser.parse_args()
    Path("scratchpad/linker").mkdir(parents=True, exist_ok=True)
    roots, edges, external, baseline = screen(
        args.control / "vendor.img", args.control / "system.img"
    )
    new_roots, new_edges, new_external, candidate = screen(args.vendor, args.packed)
    if (roots, edges, external) != (new_roots, new_edges, new_external):
        raise ValueError("Vendor roots or provider paths differ from K44")
    changed = sorted(
        path
        for path in baseline.keys() | candidate.keys()
        if baseline.get(path) != candidate.get(path)
    )
    if changed:
        raise ValueError(f"Review differences from K44: {changed}")
    if args.config:
        check_vendor_config(args.config.read_text(), new_external)
        print("Vendor link declarations cover all sampled library names.")
    print(
        "Packed EX01 matches K44 static findings. Runtime visibility remains unverified."
    )
