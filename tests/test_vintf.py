"""TB-9707F declaration and C.09 image regressions."""

import contextlib
import io
import unittest
import xml.etree.ElementTree as ET

from scripts import vintf


class VintfTest(unittest.TestCase):
    def test_provider_floor_and_literal_ranges(self):
        req = vintf.Instance(
            "hidl", "vendor.qti.hardware.qccsyshal", "1.0-2", "IQccsyshal", "qccsyshal"
        )
        self.assertTrue(vintf.matches(req._replace(version="1.2"), req, listed=True))
        self.assertFalse(vintf.matches(req._replace(version="2.0"), req))
        self.assertFalse(vintf.matches(req._replace(version="1.3"), req, listed=True))
        self.assertTrue(
            vintf.matches(req._replace(version="1.2"), req._replace(version="1.0"))
        )
        self.assertFalse(
            vintf.matches(req._replace(version="1.2", instance="other"), req)
        )

    def test_fragment_level_and_nested_instance(self):
        root = ET.fromstring("""<manifest>
          <hal format="hidl" max-level="7"><name>android.hardware.camera.provider</name>
          <fqname>@2.4::ICameraProvider/legacy/0</fqname></hal>
          <hal format="aidl"><name>android.hardware.boot</name>
          <fqname>IBootControl/default</fqname></hal></manifest>""")
        self.assertEqual(vintf.declarations([root], 7)[1].instance, "legacy/0")
        self.assertEqual(
            vintf.declarations([root], 8),
            [("aidl", "android.hardware.boot", "1", "IBootControl", "default")],
        )

    def test_conditional_mismatch_and_patch_floor(self):
        matrix = ET.fromstring("""<compatibility-matrix level="7">
          <kernel level="7" version="4.19.325"/>
          <kernel level="7" version="4.19.325">
            <conditions><config><key>CONFIG_ARM64</key><value type="tristate">y</value>
            </config></conditions>
            <config><key>CONFIG_ANDROID_BINDER_DEVICES</key>
            <value type="string">binder,hwbinder,vndbinder</value></config>
          </kernel></compatibility-matrix>""")
        self.assertIn(
            "NO BASE KERNEL ENTRY for 4.19.324", vintf.kernel(matrix, "4.19.324", {})
        )
        self.assertIn("Inactive CONFIG_ARM64=y", vintf.kernel(matrix, "4.19.325", {}))
        report = vintf.kernel(matrix, "4.19.325", {"CONFIG_ARM64": "y"})
        self.assertIn(
            'CONFIG_ANDROID_BINDER_DEVICES expected "binder,hwbinder,vndbinder", observed None',
            report,
        )

    @unittest.skipUnless(
        vintf.DONOR.exists() and vintf.CONTROL.exists(), "private inputs absent"
    )
    def test_c09_against_control(self):
        # Frozen from the 2026-12-27 TB-9707F control and OPD2515 C.09 XML.
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            vintf.main()
        control, donor = output.getvalue().split("\nC.09\n")
        self.assertIn("Base: 267 checks, 0 mismatches", control)
        self.assertNotIn("Unlisted", control)
        self.assertEqual(control.count("ABSENT"), 3)
        self.assertIn("NO BASE KERNEL ENTRY for 4.19.325", donor)
        self.assertIn("FCM 7 kernel floors 5.10.107, 5.15.41", donor)
        self.assertIn("18 framework manifests, 35 instances", donor)
        self.assertNotIn("ABSENT", donor)
        self.assertEqual(donor.count("Unlisted package"), 10)
        self.assertIn(
            "Unlisted package hidl vendor.lenovo.hardware.display 1.0 IDisplay default",
            donor,
        )
