"""Check the QA46 file picker identity against the packed TB-9707F EX01 APK."""

import argparse
import csv
import subprocess
import tempfile
from pathlib import Path

from scripts.linker_images import open_image


def check(system: Path, aapt2: Path) -> None:
    image = open_image(system)
    with image.data, tempfile.TemporaryDirectory() as folder:
        nid = image.root
        for part in [
            "system",
            "priv-app",
            "DocumentsUIGoogle",
            "DocumentsUIGoogle.apk",
        ]:
            nid = image.directory(nid)[part]
        apk = Path(folder) / "DocumentsUIGoogle.apk"
        apk.write_bytes(image.read(nid))
        package = subprocess.check_output(
            [aapt2, "dump", "packagename", apk], text=True
        ).strip()
        manifest = subprocess.check_output(
            [aapt2, "dump", "xmltree", "--file", "AndroidManifest.xml", apk],
            text=True,
        )
    if (
        package != "com.google.android.documentsui"
        or '"android.intent.action.OPEN_DOCUMENT"' not in manifest
    ):
        raise ValueError("Recheck the EX01 picker package and open-document action")
    for name in ("apps.tsv", "workflows.tsv"):
        with (Path("configs/tb9707f") / name).open(encoding="utf-8") as source:
            rows = list(csv.reader(source, delimiter="\t"))[1:]
        # The reviewed QA46 matrix assigns its external-drive workflow to case 32.
        if len(rows) != 46 or rows[31][:3] != [
            package,
            "Storage",
            "File picker and external drive",
        ]:
            raise ValueError(f"{name} case 32 does not match the packed picker")
    print(f"QA46 case 32 matched {package} and OPEN_DOCUMENT")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("system", type=Path)
    parser.add_argument("aapt2", type=Path)
    args = parser.parse_args()
    check(args.system, args.aapt2)
