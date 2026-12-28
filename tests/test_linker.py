"""TB-9707F native dependency regression checks."""

import unittest
from pathlib import Path

from scripts import linker
from scripts.linker_images import open_image


class LinkerTest(unittest.TestCase):
    @unittest.skipUnless(
        Path("scratchpad/exstage/EX01-C01/system.img").exists()
        and Path("out/coloros17-tb9707f-c09-k44/vendor.img").exists(),
        "Private EX01 and K44 images required",
    )
    def test_export_runtime_gap(self) -> None:
        Path("scratchpad/linker").mkdir(parents=True, exist_ok=True)
        roots, graph, edges = linker.vendor_graph(
            Path("out/coloros17-tb9707f-c09-k44/vendor.img"),
            include_arm32_services=True,
        )
        self.assertIn("vendor/bin/hw/vendor.qti.media.c2@1.0-service", roots)
        required = {(elf.abi, name) for elf in graph.values() for name in elf.needed}
        donor = linker.framework(
            required - edges.keys(), Path("scratchpad/exstage/EX01-C01")
        )
        self.assertIn(("lib64", "libc.so"), donor)
        self.assertNotIn(("lib", "libc.so"), donor)
        providers = {key: graph[path] for key, path in edges.items()}
        providers.update(donor)
        audio = graph["vendor/bin/hw/android.hardware.audio.service"]
        self.assertEqual(audio.abi, "lib")
        self.assertIn(
            "libbinder_ndk.so", linker.check(audio, providers).missing_libraries
        )
        camera = graph["vendor/lib64/hw/camera.qcom.so"]
        self.assertFalse(linker.check(camera, providers).missing_libraries)

    def test_header(self) -> None:
        # ELF identification, e_type and e_machine from the two control ABIs.
        arm = bytes.fromhex("7f454c46010101000000000000000000 03002800")
        arm64 = bytes.fromhex("7f454c46020101000000000000000000 0300b700")
        self.assertEqual(linker.abi_of(arm), "lib")
        self.assertEqual(linker.abi_of(arm64), "lib64")
        for data in (arm[:8], arm[:18] + arm64[18:], arm64[:18] + arm[18:]):
            with self.subTest(data=data), self.assertRaises(ValueError):
                linker.abi_of(data)

    def test_missing_or_wrong_abi(self) -> None:
        audio = linker.Elf("audio", "lib", ("libc.so",), frozenset(), frozenset())
        other = linker.Elf("libc.so", "lib64", (), frozenset(), frozenset())
        for providers in (
            {},
            {("lib64", "libc.so"): other},
            {("lib", "libc.so"): other},
        ):
            self.assertEqual(
                linker.check(audio, providers).missing_libraries, ["libc.so"]
            )

    def test_transitive_cycle_and_unrelated_export(self) -> None:
        root = linker.Elf(
            "camera", "lib64", ("a",), frozenset({"sync_wait"}), frozenset()
        )
        providers = {
            ("lib64", "a"): linker.Elf(
                "vendor/a", "lib64", ("b",), frozenset(), frozenset()
            ),
            ("lib64", "b"): linker.Elf(
                "vendor/b", "lib64", ("a", "c"), frozenset(), frozenset()
            ),
            ("lib64", "d"): linker.Elf(
                "system/d", "lib64", (), frozenset(), frozenset({"sync_wait"})
            ),
        }
        findings = linker.check(root, providers)
        self.assertEqual(findings.missing_libraries, ["c"])
        self.assertEqual(findings.missing_symbols, ["sync_wait"])
        providers["lib64", "c"] = linker.parse_dynamic(
            "system/c", "lib64", "1: 0010 4 FUNC GLOBAL DEFAULT 12 sync_wait"
        )
        self.assertEqual(linker.check(root, providers), linker.Findings([], [], {}))

    def test_dynamic_symbols(self) -> None:
        consumer = linker.parse_dynamic(
            "composer",
            "lib64",
            """
 0x01 (NEEDED) Shared library: [libEGL.so]
 1: 0000 0 FUNC GLOBAL DEFAULT UND eglBindAPI@LIBEGL (2)
 2: 0000 0 FUNC WEAK DEFAULT UND optional
 3: 0000 0 FUNC GLOBAL DEFAULT UND memcpy@LIBC (3)
 4: 0000 0 FUNC GLOBAL DEFAULT UND wrong@V1
 5: 0000 0 FUNC GLOBAL DEFAULT UND hidden
""",
        )
        provider = linker.parse_dynamic(
            "system/lib64/libEGL.so",
            "lib64",
            """
 1: 0010 4 FUNC GLOBAL DEFAULT 12 eglBindAPI
 2: 0020 4 <OS specific>: 10 GLOBAL DEFAULT 12 memcpy@@LIBC
 3: 0030 4 FUNC GLOBAL DEFAULT 12 wrong@@V2
 4: 0040 4 FUNC GLOBAL HIDDEN 12 hidden
""",
        )
        self.assertEqual(consumer.needed, ("libEGL.so",))
        result = linker.check(consumer, {("lib64", "libEGL.so"): provider})
        self.assertEqual(result.missing_symbols, ["hidden", "wrong@V1"])
        self.assertEqual(
            result.version_differences, {"eglBindAPI@LIBEGL": [provider.path]}
        )

    def test_soname(self) -> None:
        with self.assertRaises(ValueError):
            linker.parse_dynamic("liba.so", "lib", "(SONAME) Library soname: [libb.so]")

    @unittest.skipUnless(
        Path("out/control/vendor.img").exists()
        and Path("out/OPD2515-C09.RTjf1td9/system.img").exists(),
        "Private control and C.09 images required",
    )
    def test_image_samples(self) -> None:
        # Frozen observations from the C.09 and Lineage 2026-12-20 scan.
        Path("scratchpad/linker").mkdir(parents=True, exist_ok=True)
        vendor = open_image(Path("out/control/vendor.img"))
        libs = vendor.directory(vendor.directory(vendor.root)["lib64"])
        self.assertEqual(
            vendor.read(libs["libEGL_adreno.so"]), b"/vendor/lib64/egl/libEGL_adreno.so"
        )
        camera = vendor.read(vendor.directory(libs["hw"])["camera.qcom.so"])
        elf = linker.inspect("camera.qcom.so", camera)
        self.assertIn("libcamera_metadata.so", elf.needed)
        self.assertIn("sync_wait@LIBSYNC", elf.imports)
        providers = linker.framework({("lib", "libc.so"), ("lib64", "libEGL.so")})
        self.assertIn("memcpy@LIBC", providers["lib", "libc.so"].exports)
        self.assertIn("eglBindAPI", providers["lib64", "libEGL.so"].plain)
