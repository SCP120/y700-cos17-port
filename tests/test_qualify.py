import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts import qualify


class QualificationTest(unittest.TestCase):
    def setUp(self):
        self.digest = "a" * 64
        self.facts = {
            "model": "TB-9707F",
            "ro.build.version.release": "17",
            "ro.build.display.id": "OPD2516_17.0.1.200(EX01)",
            "ro.boot.vbmeta.digest": self.digest,
            "sys.boot_completed": "1",
            "init.svc.bootanim": "stopped",
            "selinux": "Enforcing",
            "ro.zygote": "zygote64",
            "init.svc.zygote": "running",
            "ro.product.cpu.abilist": "arm64-v8a",
            "ro.product.cpu.abilist64": "arm64-v8a",
            "ro.product.cpu.abilist32": "",
            "init.svc.zygote_secondary": "",
            "init.svc.zygote_tango": "stopped",
            "density": "Physical density: 400",
            "ro.crypto.state": "encrypted",
            "size": "Physical size: 1600x2560",
            "empty_cutout": True,
            "radii": ["0"] * 4,
            "stune": "yes",
            "fatal_events": 0,
            "enabled": {"com.google.android.gms": True, "com.android.vending": True},
        }

    def test_chinese_build_and_missing_services(self):
        self.assertEqual([], qualify.failures(self.facts, self.digest))
        self.facts["ro.build.display.id"] = "OPD2515_17.0.1.201(CN01)"
        self.facts["enabled"]["com.google.android.gms"] = False
        self.assertEqual(
            ["international", "google_services"],
            qualify.failures(self.facts, self.digest),
        )

    def test_incomplete_panel_and_wrong_image(self):
        self.facts.update(radii=[], fatal_events=1)
        self.assertEqual(
            ["image", "panel", "crash_buffer"], qualify.failures(self.facts, "b" * 64)
        )

    def test_incompatible_app_runtime(self):
        for key, value in (
            ("ro.zygote", "zygote64_32"),
            ("ro.product.cpu.abilist", "arm64-v8a,armeabi-v7a"),
            ("ro.product.cpu.abilist32", "armeabi-v7a"),
            ("ro.product.cpu.abilist64", ""),
            ("init.svc.zygote", "restarting"),
            ("init.svc.zygote_secondary", "running"),
            ("init.svc.zygote_tango", "running"),
        ):
            with self.subTest(key=key):
                facts = {**self.facts, key: value}
                self.assertEqual(["app_runtime"], qualify.failures(facts, self.digest))

    def test_panel_density_baseline(self):
        for density in (
            "Physical density: 420",
            "Physical density: 400\nOverride density: 344",
        ):
            self.assertEqual(
                ["density"],
                qualify.failures(dict(self.facts, density=density), self.digest),
            )

    def test_artifact_must_match_and_be_bound_to_build(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertIn("speakers", qualify.missing_evidence(root, self.digest))
            (root / "speakers.evidence").write_bytes(b"left and right")
            (root / "speakers.json").write_text(
                json.dumps(
                    {
                        "digest": self.digest,
                        "status": "PASS",
                        "sha256": hashlib.sha256(b"left and right").hexdigest(),
                    }
                )
            )
            self.assertNotIn("speakers", qualify.missing_evidence(root, self.digest))
            self.assertIn("speakers", qualify.missing_evidence(root, "c" * 64))
            (root / "speakers.evidence").write_bytes(b"changed")
            self.assertIn("speakers", qualify.missing_evidence(root, self.digest))

    def test_matrix(self):
        rows = [
            row.split("\t")
            for row in qualify.APPS.read_text().splitlines()
            if not row.startswith("#")
        ]
        self.assertTrue(all(len(row) == 3 for row in rows))
        self.assertEqual(len(rows), len({row[0] for row in rows}))
        self.assertIn("net.sourceforge.opencamera", {row[0] for row in rows})

    def charging_review(self):
        return {
            "digest": self.digest,
            "assessment_result": "PASS",
            "safety_hold": False,
            "unresolved_warnings": [],
            "reviewer": "synthetic",
            "date": "2026-12-28",
            "electrical_assessment": "fixture",
            "warning_resolution": "fixture",
            "suspend_observations": "fixture",
            "charging_observations": "fixture",
            "thermal_observations": "fixture",
        }

    def test_charging_rejects_duplicate_keys(self):
        name = "suspend_charging_thermal"
        review = json.dumps(self.charging_review())
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            # Keep the hash valid and the passing value last in each duplicate pair.
            for artifact, report in (
                ('"safety_hold":true,', ""),
                ('"unresolved_warnings":["charge_voltage_high"],', ""),
                ("", '"safety_hold":true,'),
                ("", '"status":"HOLD",'),
            ):
                with self.subTest(artifact=artifact, report=report):
                    payload = ("{" + artifact + review[1:]).encode()
                    result = json.dumps(
                        {
                            "digest": self.digest,
                            "status": "PASS",
                            "safety_hold": False,
                            "sha256": hashlib.sha256(payload).hexdigest(),
                        }
                    )
                    (root / (name + ".evidence")).write_bytes(payload)
                    (root / (name + ".json")).write_text("{" + report + result[1:])
                    self.assertIn(name, qualify.missing_evidence(root, self.digest))

    def test_charging_requires_separate_review(self):
        review = self.charging_review()
        name = "suspend_charging_thermal"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for payload, hold, accepted in (
                (json.dumps(review), False, True),
                (json.dumps(review), True, False),
                ("x", False, False),
                ('{"warning":"charge_voltage_high"}', False, False),
                ('{"notifycode":-1,"source":"query_failed"}', False, False),
                ('{"previous":0,"notifycode":2}', False, False),
                ('{"previous":0,"chargervolstatus":4,"plugged":true}', False, False),
                (json.dumps(dict(review, safety_hold=True)), False, False),
                (json.dumps(dict(review, assessment_result="UNKNOWN")), False, False),
                (
                    json.dumps(
                        dict(review, unresolved_warnings=["charge_voltage_high"])
                    ),
                    False,
                    False,
                ),
                (json.dumps(dict(review, electrical_assessment=" ")), False, False),
                (json.dumps(dict(review, digest="b" * 64)), False, False),
            ):
                with self.subTest(payload=payload, hold=hold):
                    (root / (name + ".evidence")).write_text(payload)
                    (root / (name + ".json")).write_text(
                        json.dumps(
                            {
                                "digest": self.digest,
                                "status": "PASS",
                                "safety_hold": hold,
                                "sha256": hashlib.sha256(payload.encode()).hexdigest(),
                            }
                        )
                    )
                    self.assertEqual(
                        accepted,
                        name not in qualify.missing_evidence(root, self.digest),
                    )

    def test_reviewed_matrix_rejects_partial_or_stale_results(self):
        packages = [
            line.split("\t")[0]
            for line in qualify.APPS.with_name("workflows.tsv")
            .read_text()
            .splitlines()[1:]
        ]
        header = (
            "Case\tPackage\tBuild\tApp version\tOrientation\tResult\tObservation\t"
            "Evidence path\tBlocker\tReviewer\tDate\tSafety hold\n"
        )
        rows = [
            f"{i}\t{name}\t{self.digest}\t1\tboth\tPASS\tobserved\t{i}.txt\t\tQA\t2026-12-28\t\n"
            for i, name in enumerate(packages, start=1)
        ]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            sheet = root / "app_workflows.evidence"
            report = root / "app_workflows.json"
            for case, entries in (
                ("complete", rows),
                ("missing", rows[:-1]),
                ("extra", rows + rows[:1]),
                ("duplicate", [rows[0], *rows[:-1]]),
                ("hold", [rows[0][:-1] + "hold\n", *rows[1:]]),
                ("stale", [rows[0].replace(self.digest, "b" * 64), *rows[1:]]),
                ("untested", [rows[0].replace("PASS", "UNTESTED"), *rows[1:]]),
                ("empty", [rows[0].replace("observed", ""), *rows[1:]]),
            ):
                with self.subTest(case=case):
                    sheet.write_text(header + "".join(entries))
                    report.write_text(
                        json.dumps(
                            {
                                "digest": self.digest,
                                "status": "PASS",
                                "sha256": hashlib.sha256(
                                    sheet.read_bytes()
                                ).hexdigest(),
                            }
                        )
                    )
                    missing = qualify.missing_evidence(root, self.digest)
                    self.assertEqual(case == "complete", "app_workflows" not in missing)
