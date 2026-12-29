# Build Media32 locally from Media28

**Lenovo Legion Y700 Gen 1 (2022) · China model TB-9707F only**

This kit rebuilds the four signed images changed in Media32 from your own matching backup. It includes a binary patch and Python source. Once extracted, it needs no internet connection, Android SDK, root privileges or USB connection. It cannot create a first installation from stock ZUI.

## Prepare your files

1. Download the [189 MB local build kit](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-Media32-local-kit.zip) and compare its SHA-256 with the [published checksum](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-Media32-local-kit.zip.sha256). On Windows use `Get-FileHash .\Y700-Media32-local-kit.zip`. On macOS or Linux use `shasum -a 256 Y700-Media32-local-kit.zip`.
2. Extract the outer kit. Leave the inner `Media28-to-Media32.zip` intact. Open a terminal inside the extracted folder containing `scripts` and `manifests`.
3. Use Python 3.11 or newer. Have at least 7.87 GB free for the output on a volume that supports files larger than 4 GB. FAT32 cannot hold the system image.
4. Point the script at your Media28 folder containing `system.img`, `system_ext.img`, `product.img` and `vbmeta_system.img`. Keep the complete ten-image backup for rollback. The examples assume your backup is in a sibling folder called Media28.

## Check and rebuild

**Windows PowerShell**

~~~powershell
py -3 scripts/local_build.py ../Media28 --check-only
py -3 scripts/local_build.py ../Media28 --output ../Media32
~~~

**macOS or Linux**

~~~sh
python3 scripts/local_build.py ../Media28 --check-only
python3 scripts/local_build.py ../Media28 --output ../Media32
~~~

The second command repeats the input checks, patches fresh copies and checks their SHA-256 values against [Media32](manifests/SHA256SUMS). The output directory must be new. The four resulting files are byte-identical to their counterparts in the full ROM. The six other partitions remain unchanged.

**Stop on any error.** A hash mismatch means the backup or patch differs from the expected build. Check the [Media28 hashes](manifests/Media28.sha256) and [patch hash](manifests/patch.sha256). Never mix images from different releases.

## Before using the images

The script never connects to the tablet. A successful build checks files only. Read the [upgrade requirements](INSTALL.md) and verify the tablet is running Media28 on slot A. Never flash either ZIP through recovery.

This is a binary reconstruction. For the independent source build of the framework patch, see the [framework guide](https://github.com/SCP120/y700-cos17-port/blob/release/media32/BUILD.md). The MIT license applies to the original tools and documentation only. Firmware and patch data are excluded.
