"""TB-9707F checks against the layout emitted by EX01 linkerconfig."""

import unittest

from ex01_linker import check_vendor_config

# Selected lines from the offline C.01 configuration with reduced name lists.
SAMPLE = """dir.vendor = /vendor/bin/
[system]
namespace.default.link.system.shared_libs = libEGL.so:libGLESv2.so
[vendor]
additional.namespaces = rs,system
namespace.default.links = rs,system
namespace.system.search.paths = /system/${LIB}
namespace.system.search.paths += /system_ext/${LIB}
namespace.default.link.system.shared_libs = libEGL.so:libGLESv2.so
[product]
namespace.default.link.system.shared_libs = libEGL.so:libGLESv2.so
"""
GPU = {("lib", "libEGL.so"), ("lib", "libGLESv2.so")}


class NamespaceTest(unittest.TestCase):
    def test_vendor_link(self):
        check_vendor_config(SAMPLE, GPU)

    def test_wrong_namespace_cannot_supply_a_missing_name(self):
        before, vendor = SAMPLE.split("[vendor]")
        altered = (
            before + "[vendor]" + vendor.replace("libEGL.so:", "libEGL.so.extra:", 1)
        )
        with self.assertRaisesRegex(ValueError, "libEGL"):
            check_vendor_config(altered, GPU)

    def test_incomplete_or_ambiguous_output(self):
        for text in (
            "",
            SAMPLE + "[vendor]\n",
            SAMPLE.replace("/vendor/bin/", "/system/bin/"),
            SAMPLE.replace("links = rs,system", "links = rs"),
            SAMPLE.replace("/system/${LIB}", "/system/lib64"),
            SAMPLE.replace("rs,system\nnamespace.system", "rs\nnamespace.system"),
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                check_vendor_config(text, GPU)
