![ColorOS 17 on Lenovo Legion Y700](assets/y700.svg)

# ColorOS 17.0.1 for Lenovo Legion Y700 (2022)

**Media32 · TB-9707F PRC only · EX01 C.01 · Android 17**

[Downloads and checksums](DOWNLOADS.md) · [Upgrade requirements](INSTALL.md) · [Build the framework](BUILD.md) · [Test results](VERIFICATION.md) · [Credits](CREDITS.md)

This unofficial development build pairs OPPO Pad Mini OPD2516_17.0.1.200(EX01) userspace with Lenovo hardware support. The Media32 patch targets a Facebook display issue. It changes a base application window requesting HDR with exactly 2× headroom to standard color mode and 1× headroom. This can dim highlights. It leaves other requests alone in the [240-case simulation](framework/guards.py).

The Y700 demo shows split screen, a floating clock, lock screen customization, Smart Sidebar and OPPO Share discovery. File transfer was not tested. The tablet reported 120 Hz selected. The video is 30 fps.

## Before downloading

This is a development-signed upgrade for an existing **Media28 slot A** setup. Do not use it for a stock installation, a different partition layout or another Y700 generation. There is no OTA. Keep the matching rollback set and leave donor updates disabled. Charging, thermal behavior and complete stock restoration require separate review.

## What's in this tree

- [Framework patch](framework/FeedWindow.java) and a reproducible framework build from a matching Media28 JAR
- [File changes](manifests/changes.tsv) with the SHA-256 before and after each of 693 replacements
- [Filesystem verifier](scripts/verify.py) and [unsigned image reconstruction](scripts/reconstruct.py) with private inputs
- [Image hashes](manifests/SHA256SUMS) for the ten distributed images

This is the Media28-to-Media32 change set. The proprietary OS, kernel source, private signing files and complete donor-to-ROM build environment are outside this tree. GitHub's source ZIP is not flashable.

## License and public files

The original tooling and its documentation are available under the [MIT License](LICENSE). Firmware, third-party components and trademarks are excluded. [SourceForge](https://sourceforge.net/projects/y700-cos17-port/files/Media32/) hosts the [complete Media32 ROM ZIP](https://downloads.sourceforge.net/project/y700-cos17-port/Media32/Y700-TB9707F-EX01-Media32.zip), standalone tooling, README and ROM checksum.
