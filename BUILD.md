# Rebuild the Media32 framework

For the four signed upgrade images, use the [offline kit](LOCAL-BUILD.md). This guide covers development work on the Lenovo Legion Y700 Gen 1 (2022), TB-9707F only.

The tested host used macOS, Python 3.12, liblz4, JDK 17, Android SDK command-line tools with smali 3.0.9 and Build Tools 36.0.0. Set ANDROID_HOME to an absolute SDK path. Use only the matching Media28 images and fresh working paths outside this checkout. Run commands from the source root.

~~~sh
set -eu
base=/path/to/Media28
work=$(mktemp -d)
python3 -B scripts/extract_framework.py "$base/system.img" "$work/original.jar"
bash framework/rebuild.sh "$work/original.jar" "$work/framework"
~~~

The script checks the input hash, rewrites the primary DEX, compacts duplicate code items, compares the disassembly, runs the guard cases and aligns the JAR. Expected results are 6,463 classes, one changed, zero missing and 240 guard cases with one match. The final fit.jar must match the system/framework/oplus-framework.jar row of [changes.tsv](manifests/changes.tsv). Keep the working directory private because it contains donor code.

## Compare the signed package with Media28

Use the [download instructions](DOWNLOADS.md) first. Set candidate to the directory containing the ten extracted images.

~~~sh
candidate=/path/to/Media32
python3 -B scripts/verify.py "$base" --candidate "$candidate"
~~~

The verifier checks the pinned change list, file contents, ownership, modes, timestamps, links and extended attributes. Expect 277 paths in product, 3,288 in system_ext and 11,134 in system. The three partitions contain 4, 327 and 362 replacements respectively. Compare all ten image hashes separately. Filesystem equivalence alone cannot verify a signature.

## Maintainer reconstruction

The build also regenerated ART artifacts and fs-verity records. Reproducing that entire process from public inputs is outside this source snapshot. On APFS, the maintainer can replay the resulting replacements using the original private delta ZIP and compressed EROFS donor image. Both are hash-pinned in the script. The ten base files must match [Media28](manifests/Media28.sha256). Use a fresh output path on the same volume as the base. Leave Python assertions enabled.

~~~sh
python3 -B scripts/reconstruct.py "$base" /private/TB9707F-offline-only.zip /private/donor.img "$work/unsigned"
python3 -B scripts/verify.py "$base" --candidate "$work/unsigned"
~~~

These three reconstructed images are **unsigned**. Never flash them. This step does not create vbmeta_system or reproduce the signed release. See [verification](VERIFICATION.md) for the signed candidate.

## Generate a local upgrade patch

From the checkout root, use Python 3.11+ and an existing empty output directory. Supply the matching signed Media28 and Media32 image directories. The generator verifies the four inputs in each directory and writes only changed blocks into a new patch ZIP.

~~~sh
python3 -m scripts.make_patch /path/to/Media28 /path/to/Media32 /path/to/output
~~~

Compare the printed digest with [the kit patch digest](manifests/patch.sha256). Compression-library differences can change the ZIP hash. The user tool accepts only the pinned patch. Keep generated archives out of Git.
