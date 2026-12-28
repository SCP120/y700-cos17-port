#!/bin/bash
# Run under fakeroot in y700-images:local with read-only donor images.
set -euo pipefail
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
fsck.erofs --xattrs --preserve --extract=product /images/product.img
case "${1-C09}" in
    C09) source_image=/images/system.img ;;
    EX01-C01)
        source_image=/images
        if bash /scripts/camera-product.sh /images/system.img product; then exit 1; fi
        ;;
    *) exit 1 ;;
esac
if bash /scripts/camera-product.sh "$source_image" product unknown; then exit 1; fi
bash /scripts/camera-product.sh "$source_image" product "$@"
if bash /scripts/camera-product.sh "$source_image" product "$@"; then exit 1; fi
mkfs.erofs -T0 -zlz4 fixture.img product > build.log
fsck.erofs --xattrs --preserve --extract=checked fixture.img
python3 - <<'PY'
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

root = Path("checked")
sdk = "com.oplus.camera.unit.sdk"
xml = ElementTree.parse(root / f"etc/permissions/{sdk}_product.xml")
libs = {node.attrib["name"]: node.attrib["file"] for node in xml.findall("library")}
assert len(xml.findall("library")) == len(libs) == 4
assert libs["com.oppo.camera.unit.sdk"] == f"/product/framework/{sdk}.jar"
assert libs["androidx.camera.extensions.impl"] == "/system/system_ext/framework/androidx.camera.extensions.impl.jar"
for name in (sdk, sdk + ".adapter"):
    assert libs[name] == f"/product/framework/{name}.jar"
    assert (root / "framework" / (name + ".jar")).is_file()
with ZipFile(root / "framework" / (sdk + ".jar")) as jar:
    assert b"Lcom/oplus/ocs/camera/appinterface/adapter/CameraAdapterUtils;" in jar.read("classes.dex")
PY
for f in framework/com.oplus.camera.unit.sdk.jar framework/com.oplus.camera.unit.sdk.adapter.jar etc/permissions/com.oplus.camera.unit.sdk_product.xml; do
    cmp "product/$f" "checked/$f"
    getfattr --only-values -n security.selinux "product/$f" > label
    getfattr --only-values -n security.selinux "checked/$f" | cmp - label
done
