"""Read-only TB-9707F acceptance checks. Never flash or unlock a device."""

import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APPS = ROOT / "configs/tb9707f/apps.tsv"
REQUIRED = (
    "donor_provenance",
    "avb_and_pack",
    "install_reboot_recovery",
    "selinux_audit",
    "cts",
    "vts",
    "cts_verifier",
    "camera_its",
    "front_camera",
    "rear_camera",
    "speakers",
    "microphones",
    "audio_routes",
    "power_volume_keys",
    "touch_rotation_grid",
    "brightness_refresh",
    "frame_pacing",
    "wifi_bluetooth",
    "usb_storage",
    "sensors_location",
    "suspend_charging_thermal",
    "video_drm",
    "app_workflows",
    "stability",
)


def adb(serial: str, *args: str) -> str:
    return subprocess.run(
        ["adb", "-s", serial, "shell", *args],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
    ).stdout.strip()


def collect(serial: str) -> dict:
    """Collect only allowlisted facts. Raw logs and package inventories stay in memory."""
    model = adb(serial, "getprop", "ro.product.model")
    if model != "TB-9707F":
        raise ValueError("Wrong device model")
    props = {
        name: adb(serial, "getprop", name)
        for name in (
            "ro.build.display.id",
            "ro.boot.vbmeta.digest",
            "sys.boot_completed",
            "ro.crypto.state",
            "ro.build.version.release",
            "init.svc.bootanim",
            "ro.zygote",
            "ro.product.cpu.abilist",
            "ro.product.cpu.abilist64",
            "ro.product.cpu.abilist32",
            "init.svc.zygote",
            "init.svc.zygote_secondary",
            "init.svc.zygote_tango",
        )
    }
    windows = adb(serial, "dumpsys", "window", "displays")
    corners = next(
        (line for line in windows.splitlines() if "mRoundedCorners=" in line), ""
    )
    packages = set(adb(serial, "pm", "list", "packages", "-e").splitlines())
    expected = [
        row.split("\t")[0]
        for row in APPS.read_text().splitlines()
        if row and not row.startswith("#")
    ]
    crashes = adb(serial, "logcat", "-b", "crash", "-d")
    return {
        "model": model,
        **props,
        "selinux": adb(serial, "getenforce"),
        "size": adb(serial, "wm", "size"),
        "density": adb(serial, "wm", "density"),
        "radii": re.findall(r"radius=(\d+)", corners),
        "empty_cutout": "mDisplayCutout=DisplayCutout{insets=Rect(0, 0 - 0, 0)"
        in windows,
        "stune": adb(
            serial, "test -e /dev/stune/top-app/schedtune.boost && echo yes || echo no"
        ),
        "fatal_events": len(
            re.findall(r"FATAL EXCEPTION|Fatal signal [0-9]+", crashes)
        ),
        "enabled": {name: "package:" + name in packages for name in expected},
    }


def failures(facts: dict, digest: str) -> list[str]:
    checks = {
        "device": facts["model"] == "TB-9707F",
        "android": facts["ro.build.version.release"] == "17",
        "international": bool(
            re.fullmatch(r"OPD2516_17[.0-9]+\(EX01\)", facts["ro.build.display.id"])
        ),
        "image": bool(re.fullmatch("[0-9a-f]{64}", digest))
        and facts["ro.boot.vbmeta.digest"] == digest,
        "boot": facts["sys.boot_completed"] == "1"
        and facts["init.svc.bootanim"] == "stopped",
        # C.01 ships app_process64 only. ARM32 native vendor services run separately.
        "app_runtime": (
            facts["ro.zygote"] == "zygote64"
            and facts["init.svc.zygote"] == "running"
            and facts["ro.product.cpu.abilist"]
            == facts["ro.product.cpu.abilist64"]
            == "arm64-v8a"
            and facts["ro.product.cpu.abilist32"] == ""
            and all(
                facts[key] in ("", "stopped")
                for key in ("init.svc.zygote_secondary", "init.svc.zygote_tango")
            )
        ),
        "enforcement": facts["selinux"] == "Enforcing",
        "encryption": facts["ro.crypto.state"] == "encrypted",
        "panel": facts["size"]
        in ("Physical size: 1600x2560", "Physical size: 2560x1600")
        and facts["empty_cutout"]
        and facts["radii"] == ["0"] * 4,
        # Stock TB-9707F wm density, with no user override during baseline tests.
        "density": facts["density"] == "Physical density: 400",
        "scheduler": facts["stune"] == "yes",
        "crash_buffer": facts["fatal_events"] == 0,
        "google_services": all(
            facts["enabled"].get(p)
            for p in ("com.google.android.gms", "com.android.vending")
        ),
    }
    return [name for name, passed in checks.items() if not passed]


def workflows_passed(sheet: Path, digest: str) -> bool:
    """Require a reviewed result for each app in the release matrix."""
    expected = [
        line.split("\t")[0]
        for line in APPS.read_text().splitlines()
        if line and not line.startswith("#")
    ]
    if not expected or len(set(expected)) != len(expected):
        return False
    required = (
        "App version",
        "Orientation",
        "Observation",
        "Evidence path",
        "Reviewer",
        "Date",
    )
    with sheet.open(newline="", encoding="utf-8-sig") as source:
        rows = csv.DictReader(source, delimiter="\t")
        headers = rows.fieldnames or []
        if len(headers) != len(set(headers)) or not {"Safety hold", "Blocker"} <= set(
            headers
        ):
            return False
        for case, package in enumerate(expected, start=1):
            row = next(rows, None)
            if not row or None in row or None in row.values():
                return False
            if row.get("Case") != str(case) or row.get("Package") != package:
                return False
            if row.get("Build") != digest or row.get("Result") != "PASS":
                return False
            if row["Safety hold"].strip() or row["Blocker"].strip():
                return False
            if not all(row.get(key, "").strip() for key in required):
                return False
        return next(rows, None) is None


def read_review(path: Path) -> dict | None:
    """Reject ambiguous JSON before a later field can replace a safety hold."""

    def unique_fields(pairs: list[tuple[str, object]]) -> dict:
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError("Duplicate review field")
        return fields

    try:
        review = json.loads(
            path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields
        )
    except ValueError:
        return None
    return review if isinstance(review, dict) else None


def charging_review_passed(artifact: Path, digest: str) -> bool:
    """Require a separate electrical review. A raw event cannot clear a warning."""
    review = read_review(artifact)
    records = {
        "reviewer",
        "date",
        "electrical_assessment",
        "warning_resolution",
        "suspend_observations",
        "charging_observations",
        "thermal_observations",
    }
    fields = records | {
        "digest",
        "safety_hold",
        "unresolved_warnings",
        "assessment_result",
    }
    if review is None or set(review) != fields:
        return False
    return (
        review["digest"] == digest
        and review["assessment_result"] == "PASS"
        and review["safety_hold"] is False
        and review["unresolved_warnings"] == []
        and all(isinstance(review[key], str) and review[key].strip() for key in records)
    )


def missing_evidence(folder: Path, digest: str) -> list[str]:
    """Require a reviewed result and matching artifact per test and per image."""
    missing = []
    for name in REQUIRED:
        report = folder / (name + ".json")
        if not report.is_file():
            missing.append(name)
            continue
        result = read_review(report)
        artifact = folder / (name + ".evidence")
        if (
            not (
                result is not None
                and result.get("digest") == digest
                and result.get("status") == "PASS"
                and result.get("safety_hold", False) is False
                and artifact.is_file()
                and artifact.stat().st_size
                and result.get("sha256")
                == hashlib.sha256(artifact.read_bytes()).hexdigest()
            )
            or name == "app_workflows"
            and not workflows_passed(artifact, digest)
            or name == "suspend_charging_thermal"
            and not charging_review_passed(artifact, digest)
        ):
            missing.append(name)
    return missing


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("serial_file", type=Path)
    parser.add_argument("verify_log", type=Path)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    serial = args.serial_file.read_text().strip()
    if not serial or any(c.isspace() for c in serial):
        raise ValueError("Expected one device identifier in a private file")
    digest = args.verify_log.read_text().strip().splitlines()[-1]
    facts = collect(serial)
    failed = failures(facts, digest)
    missing = missing_evidence(args.evidence, digest)
    print(
        json.dumps(
            {
                "facts": facts,
                "failed": failed,
                "unverified": missing,
                "eligible_for_review": not (failed or missing),
            },
            indent=2,
        )
    )
    return int(bool(failed or missing))


if __name__ == "__main__":
    sys.exit(main())
