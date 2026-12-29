# Media32 downloads

**Lenovo Legion Y700 Gen 1 (2022), China model TB-9707F only.** Read the [Media28 requirements](INSTALL.md) before downloading. This is an image archive for an existing port. It cannot be installed through recovery.

## Local upgrade kit · 189 MB

[Download the kit](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-Media32-local-kit.zip) · [Kit SHA-256](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-Media32-local-kit.zip.sha256) · [Instructions](LOCAL-BUILD.md)

If you have the matching Media28 images, use the kit offline instead of downloading the full ROM. Skip the multipart instructions below. GitHub’s automatic source archives exclude the binary patch.

## SourceForge

[Media32 files](https://sourceforge.net/projects/y700-cos17-port/files/Media32/) · [MIT-licensed tooling](https://sourceforge.net/projects/y700-cos17-port/files/Media32/Y700-Media32-tooling.zip/download) · [ROM checksum](https://sourceforge.net/projects/y700-cos17-port/files/Media32/Y700-TB9707F-EX01-Media32.zip.sha256/download)

The tooling ZIP and checksum contain no firmware. [Download the complete ROM ZIP](https://downloads.sourceforge.net/project/y700-cos17-port/Media32/Y700-TB9707F-EX01-Media32.zip) (8,096,820,741 bytes). Check it against the archive hash, skip the join step and verify the extracted images as described below.

## Get the GitHub parts

1. Download all 16 numbered parts, from `.001` through `.016`, into one fresh folder. Keep their names unchanged. Ignore the automatic source archives when looking for ROM images.
2. The parts total **8,096,820,741 bytes**. Allow space for the parts, another copy for the joined ZIP and about 8.6 GB for extraction.
3. Use Python 3.12 from this source tree. The script checks every part and the combined hash before writing a new ZIP. It refuses to replace an existing ZIP.

~~~sh
python3 -B scripts/join.py /path/to/parts
~~~

Use `--check-only` to verify the parts without writing a ZIP. On Windows use `py -3.12` in place of python3. Extract the verified ZIP using a ZIP64-capable tool into an empty folder. On macOS or Linux the following commands also check the ten extracted images against this source tree.

~~~sh
set -eu
manifest="$PWD/manifests/SHA256SUMS"
cd /path/to/parts
mkdir Media32
unzip Y700-TB9707F-EX01-Media32.zip -d Media32
(cd Media32 && shasum -a 256 -c "$manifest")
~~~

Stop on any error. The joined ZIP SHA-256 is
`def0b0133c89b825b284f38b25d8c41777e0a59d9bb93b7077397f2240fdf060`.

[Part hashes](manifests/PARTS.sha256) · [Archive hash](manifests/ARCHIVE.sha256) · [Image hashes](manifests/SHA256SUMS) · [Verification notes](VERIFICATION.md)

## GitHub mirror · full ROM

These parts belong to the [Media32 Beta release](https://github.com/SCP120/y700-cos17-port/releases/tag/media32).

[Part 001](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-TB9707F-EX01-Media32.zip.001) · [Part 002](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-TB9707F-EX01-Media32.zip.002) · [Part 003](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-TB9707F-EX01-Media32.zip.003) · [Part 004](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-TB9707F-EX01-Media32.zip.004)

[Part 005](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-TB9707F-EX01-Media32.zip.005) · [Part 006](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-TB9707F-EX01-Media32.zip.006) · [Part 007](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-TB9707F-EX01-Media32.zip.007) · [Part 008](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-TB9707F-EX01-Media32.zip.008)

[Part 009](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-TB9707F-EX01-Media32.zip.009) · [Part 010](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-TB9707F-EX01-Media32.zip.010) · [Part 011](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-TB9707F-EX01-Media32.zip.011) · [Part 012](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-TB9707F-EX01-Media32.zip.012)

[Part 013](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-TB9707F-EX01-Media32.zip.013) · [Part 014](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-TB9707F-EX01-Media32.zip.014) · [Part 015](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-TB9707F-EX01-Media32.zip.015) · [Part 016](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-TB9707F-EX01-Media32.zip.016)

[PARTS.sha256](https://github.com/SCP120/y700-cos17-port/releases/download/media32/PARTS.sha256) · [ARCHIVE.sha256](https://github.com/SCP120/y700-cos17-port/releases/download/media32/ARCHIVE.sha256) · [SHA256SUMS](https://github.com/SCP120/y700-cos17-port/releases/download/media32/SHA256SUMS) · [VERIFICATION.md](https://github.com/SCP120/y700-cos17-port/releases/download/media32/VERIFICATION.md)
