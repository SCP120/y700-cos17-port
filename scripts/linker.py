"""Offline TB-9707F vendor ELF dependency screen against ColorOS 17."""

import argparse
import io
import json
import re
import shutil
import subprocess
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

from scripts.linker_images import Erofs, open_image, u16


@dataclass(frozen=True)
class Elf:
    path: str
    abi: str
    needed: tuple[str, ...]
    imports: frozenset[str]
    exports: frozenset[str]
    plain: frozenset[str] = frozenset()


def abi_of(data: bytes) -> str:
    if (
        len(data) < 20
        or data[:4] != b"\x7fELF"
        or data[5:7] != b"\x01\x01"
        or u16(data, 16) != 3
    ):
        raise ValueError("Expected little-endian ET_DYN")
    # ELFCLASS32/EM_ARM and ELFCLASS64/EM_AARCH64.
    abi = {(1, 40): "lib", (2, 183): "lib64"}.get((data[4], u16(data, 18)))
    if not abi:
        raise ValueError("Invalid ARM ELF class or machine")
    return abi


def inspect(path: str, data: bytes) -> Elf:
    abi = abi_of(data)
    reader = shutil.which("aarch64-elf-readelf") or "readelf"
    with tempfile.NamedTemporaryFile(dir="scratchpad/linker") as file:
        file.write(data)
        file.flush()
        output = subprocess.run(
            [reader, "-W", "-d", "--dyn-syms", file.name],
            check=True,
            capture_output=True,
            text=True,
        )
    if output.stderr or ".dynsym" not in output.stdout:
        raise ValueError(f"Cannot inspect {path}: {output.stderr}")
    return parse_dynamic(path, abi, output.stdout)


def parse_dynamic(path: str, abi: str, text: str) -> Elf:
    needed = tuple(re.findall(r"\(NEEDED\).*?\[(.*?)\]", text))
    soname = re.search(r"\(SONAME\).*?\[(.*?)\]", text)
    if soname and soname[1] != Path(path).name:
        raise ValueError(f"Unexpected SONAME {soname[1]} in {path}")
    imports = set()
    exports = set()
    plain = set()
    for line in text.splitlines():
        fields = line.replace("<OS specific>: 10", "IFUNC").split()
        if len(fields) < 8 or fields[4] not in ("GLOBAL", "WEAK"):
            continue
        name = fields[7]
        if fields[6] == "UND":
            if fields[4] != "WEAK":
                imports.add(name)
        elif fields[5] in ("DEFAULT", "PROTECTED"):
            if "@" not in name:
                plain.add(name)
            exports.add(name.replace("@@", "@"))
            if "@@" in name:
                exports.add(name.partition("@")[0])
    return Elf(
        path, abi, needed, frozenset(imports), frozenset(exports), frozenset(plain)
    )


Key = tuple[str, str]


def vendor_graph(
    vendor: Path = Path("out/control/vendor.img"),
    *,
    include_arm32_services: bool = False,
) -> tuple[dict[str, int], dict[str, Elf], dict[Key, str]]:
    image = open_image(vendor)
    root = image.directory(image.root)
    services = image.directory(image.directory(root["bin"])["hw"])
    roots = {}
    libraries = {}
    for folder in ("lib", "lib64"):
        libs = image.directory(root[folder])
        for name, nid in libs.items():
            if name.endswith(".so"):
                libraries[folder, name] = (f"vendor/{folder}/{name}", nid)
                if name.startswith(("libcamx", "libsdm", "libcamera", "libaudio")):
                    roots[f"vendor/{folder}/{name}"] = nid
        modules = {
            sub: image.directory(libs[sub])
            for sub in ("hw", "egl", "soundfx", "camera")
            if sub in libs
        }
        if "camera" in modules:
            modules["camera/components"] = image.directory(
                modules["camera"]["components"]
            )
        for sub, entries in modules.items():
            for name, nid in entries.items():
                if not name.endswith(".so"):
                    continue
                if sub == "hw" and not re.search(
                    r"audio|camera|graphics|gralloc|vulkan|chi\.override|sound_?trigger",
                    name,
                ):
                    continue
                path = f"vendor/{folder}/{sub}/{name}"
                roots[path] = nid
                if (folder, name) in libraries:
                    alias = image.read(libs[name])
                    if alias != f"/{path}".encode():
                        raise ValueError(f"Conflicting vendor provider for {path}")
                if sub == "hw" or (folder, name) in libraries:
                    libraries[folder, name] = (path, nid)
    for name, nid in services.items():
        if re.search(r"audio|camera|display|dolby", name) or (
            include_arm32_services and image.read(nid).startswith(b"\x7fELF\x01")
        ):
            roots[f"vendor/bin/hw/{name}"] = nid
    pending = roots.copy()
    graph = {}
    edges = {}
    while pending:
        path, nid = pending.popitem()
        if path in graph:
            continue
        elf = inspect(path, image.read(nid))
        if "/bin/" not in path and path.split("/")[1] != elf.abi:
            raise ValueError(f"Unexpected ABI in {path}")
        graph[path] = elf
        for name in elf.needed:
            key = elf.abi, name
            if key in libraries:
                target, child = libraries[key]
                edges[key] = target
                pending[target] = child
    return roots, graph, edges


def framework(
    keys: set[Key],
    donor: Path = Path("out/OPD2515-C09.RTjf1td9"),
) -> dict[Key, Elf]:
    system = open_image(donor / "system.img")
    tree = system.directory(system.directory(system.root)["system"])
    names = system.read(system.directory(tree["etc"])["llndk.libraries.txt"])
    apex = system.directory(tree["apex"])
    archive = system.read(apex["com.android.runtime.apex"])
    with zipfile.ZipFile(io.BytesIO(archive)) as package:
        runtime = Erofs(package.read("apex_payload.img"))
    files = {}
    runtime_root = runtime.directory(runtime.root)
    for folder in ("lib", "lib64"):
        if folder not in tree or folder not in runtime_root:
            continue
        libs = system.directory(tree[folder])
        rt = runtime.directory(runtime_root[folder])
        bionic = runtime.directory(rt["bionic"])
        for name in names.decode().splitlines():
            if name not in libs or (folder, name) not in keys:
                continue
            path = f"system/{folder}/{name}"
            data = system.read(libs[name])
            if data.startswith(b"/apex/"):
                path = data.decode().lstrip("/")
                if path != f"apex/com.android.runtime/{folder}/bionic/{name}":
                    continue
                data = runtime.read(bionic[name])
            files[folder, name] = inspect(path, data)
    return files


@dataclass(frozen=True)
class Findings:
    missing_libraries: list[str]
    missing_symbols: list[str]
    version_differences: dict[str, list[str]]


def check(consumer: Elf, providers: dict[Key, Elf]) -> Findings:
    """Stop at framework boundaries and tolerate cycles in vendor libraries."""
    pending = list(consumer.needed)
    seen = set()
    missing = []
    unresolved = set(consumer.imports)
    closure = []
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        provider = providers.get((consumer.abi, name))
        if not provider or provider.abi != consumer.abi:
            missing.append(name)
            continue
        closure.append(provider)
        unresolved.difference_update(provider.exports)
        if provider.path.startswith("vendor/"):
            pending.extend(provider.needed)
    differences = {}
    for symbol in sorted(unresolved):
        base = symbol.partition("@")[0]
        candidates = [p.path for p in closure if base in p.plain]
        if candidates:
            differences[symbol] = candidates
    return Findings(
        sorted(missing), sorted(unresolved - differences.keys()), differences
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ex01",
        type=Path,
        metavar="DIRECTORY",
        help="Scan staged C.01 against K44, including ARM32 media services",
    )
    args = parser.parse_args()
    Path("scratchpad/linker").mkdir(parents=True, exist_ok=True)
    if args.ex01:
        roots, graph, edges = vendor_graph(
            Path("out/coloros17-tb9707f-c09-k44/vendor.img"),
            include_arm32_services=True,
        )
    else:
        roots, graph, edges = vendor_graph()
    required = {(e.abi, n) for e in graph.values() for n in e.needed}
    external = required - edges.keys()
    anchors = {
        "vendor/bin/hw/android.hardware.audio.service",
        "vendor/lib/hw/audio.primary.kona.so",
        "vendor/lib64/hw/camera.qcom.so",
        "vendor/bin/hw/vendor.qti.hardware.display.composer-service",
    }
    if not anchors.issubset(roots) or not external:
        raise ValueError("Incomplete vendor or framework sample")
    donor = framework(external, args.ex01) if args.ex01 else framework(external)
    providers = {key: graph[path] for key, path in edges.items()}
    providers.update(donor)
    results = {}
    differences = {}
    gaps = {}
    for path, elf in sorted(graph.items()):
        findings = check(elf, providers)
        results[path] = {
            "abi": elf.abi,
            "root": path in roots,
            "needed": elf.needed,
            "strong_imports": len(elf.imports),
            "providers": {
                n: providers[elf.abi, n].path
                for n in elf.needed
                if (elf.abi, n) in providers and providers[elf.abi, n].abi == elf.abi
            },
        }
        if findings.missing_libraries or findings.missing_symbols:
            gaps[path] = {
                "libraries": findings.missing_libraries,
                "symbols": findings.missing_symbols,
            }
        if findings.version_differences:
            differences[path] = findings.version_differences

    # Compare the same symbol spellings on the control before attributing a
    # version difference to ColorOS.
    control = open_image(Path("out/control/system.img"))
    tree = control.directory(control.directory(control.root)["system"])
    baseline = {}
    for symbols in differences.values():
        for symbol, paths in symbols.items():
            for path in paths:
                baseline.setdefault(path, set()).add(symbol)
    comparison = {}
    for path, symbols in baseline.items():
        partition, folder, name = path.split("/")
        if partition != "system":
            raise ValueError(f"Unsupported baseline path {path}")
        data = control.read(control.directory(tree[folder])[name])
        reference = inspect(path, data)
        comparison[path] = sorted(
            s
            for s in symbols
            if s in reference.exports or s.partition("@")[0] not in reference.plain
        )
    report = {
        "vendor": results,
        "gaps": gaps,
        "version_differences": differences,
        "version_differences_not_reproduced_on_control": comparison,
        "framework": {p.path: p.abi for p in donor.values()},
    }
    output = Path("out/linker") / ("ex01.json" if args.ex01 else "report.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(
        f"{len(roots)} roots, {len(graph)} vendor ELFs, {len(donor)}/{len(external)} "
        f"framework candidates, {len(gaps)} consumers with gaps, "
        f"{len(differences)} with version differences"
    )
    return int(bool(gaps or any(comparison.values())))


if __name__ == "__main__":
    raise SystemExit(main())
