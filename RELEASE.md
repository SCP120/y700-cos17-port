# Media32 · ColorOS 17.0.1 EX01 C.01 for Lenovo Legion Y700 Gen 1 (2022)

**Only for the original 2022 Lenovo Legion Y700 (Gen 1, China model TB-9707F) already running Media28 on slot A.** This is a development-signed beta. Keep a verified matching rollback set. There is no stock installation, OTA or recovery installer.

This build narrows a display adjustment to Facebook base windows requesting 2× HDR headroom. Highlights can look dimmer. The framework change passed a 240-case simulation. The signed images booted with encrypted storage and enforcing SELinux on the test unit. Scrolling tests still recorded dropped frames.

### Build locally from Media28

**[Download the 189 MB offline kit](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-Media32-local-kit.zip)** · [Kit checksum](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-Media32-local-kit.zip.sha256) · [Instructions](https://github.com/SCP120/y700-cos17-port/blob/release/media32/LOCAL-BUILD.md)

Extract the outer kit and run `python3 scripts/local_build.py ../Media28 --output ../Media32` from the extracted folder. Use your own Media28 backup path. The tool reconstructs the four signed upgrade images offline and verifies each hash. No full ROM download or device connection is needed. Do not flash either ZIP.

### Full image archive

**[Download the complete Media32 ROM from SourceForge](https://downloads.sourceforge.net/project/y700-cos17-port/Media32/Y700-TB9707F-EX01-Media32.zip)** · [SHA-256](https://sourceforge.net/projects/y700-cos17-port/files/Media32/Y700-TB9707F-EX01-Media32.zip.sha256/download)

The single ZIP is 8,096,820,741 bytes. Check it against ARCHIVE.sha256 and extract with a ZIP64-capable tool. Skip reassembly if using this file.

Alternatively, download **all 16 numbered ZIP parts** from GitHub. Check PARTS.sha256, join in order, check ARCHIVE.sha256 and use a ZIP64 extractor. Verify all ten images against SHA256SUMS. See VERIFICATION.md for the hardware results. GitHub's automatic source archives do not contain ROM images. Do not use Media22 tools.

[Download instructions](https://github.com/SCP120/y700-cos17-port/blob/release/media32/DOWNLOADS.md) · [Upgrade requirements](https://github.com/SCP120/y700-cos17-port/blob/release/media32/INSTALL.md)

[SourceForge tooling and checksum](https://sourceforge.net/projects/y700-cos17-port/files/Media32/) · [MIT license for the original tools](https://github.com/SCP120/y700-cos17-port/blob/release/media32/LICENSE). The tooling ZIP contains no firmware.
