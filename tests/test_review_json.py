"""Synthetic TB-9707F reviews only. Never contact a device."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts import qualify


class ReviewJsonTest(unittest.TestCase):
    def test_duplicate_hold_cannot_be_overwritten(self):
        digest = hashlib.sha256(b"synthetic test build").hexdigest()
        name = "suspend_charging_thermal"
        review = json.dumps(
            {
                "reviewer": "fixture",
                "date": "2026-12-28",
                "digest": digest,
                "electrical_assessment": "synthetic",
                "assessment_result": "PASS",
                "warning_resolution": "fixture",
                "unresolved_warnings": [],
                "suspend_observations": "fixture",
                "charging_observations": "fixture",
                "thermal_observations": "fixture",
                "safety_hold": False,
            }
        )
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for location in ("none", "report", "artifact"):
                for first, last in (
                    ("true", "false"),
                    ("false", "true"),
                    ("false", "false"),
                ):
                    with self.subTest(location=location, first=first, last=last):
                        duplicate = f'"safety_hold":{first},"safety_hold":{last}'
                        field = '"safety_hold": false'
                        body = (
                            review.replace(field, duplicate)
                            if location == "artifact"
                            else review
                        )
                        report = json.dumps(
                            {
                                "status": "PASS",
                                "digest": digest,
                                "safety_hold": False,
                                "sha256": hashlib.sha256(body.encode()).hexdigest(),
                            }
                        )
                        if location == "report":
                            report = report.replace(field, duplicate)
                        (root / f"{name}.json").write_text(report)
                        (root / f"{name}.evidence").write_text(body)
                        self.assertEqual(
                            name in qualify.missing_evidence(root, digest),
                            location != "none",
                        )

    def test_malformed_report_leaves_row_unverified(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for content in (
                b"{",
                b"\xff",
                b"null",
                b'{"status":"HOLD","status":"PASS"}',
            ):
                with self.subTest(content=content):
                    report = root / "speakers.json"
                    report.write_bytes(content)
                    self.assertIsNone(qualify.read_review(report))
                    self.assertIn("speakers", qualify.missing_evidence(root, "a" * 64))
