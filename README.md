# ColorOS 17 for Lenovo Legion Y700 Gen 1 (2022)

An unofficial port of **ColorOS 17.0.1 (Android 17)** from the OPPO Pad Mini to the original 8.8-inch Lenovo Legion Y700 with Snapdragon 870.

> [!IMPORTANT]
> **Media32 Beta is an upgrade for Gen 1 tablets already running Media28 on slot A.**
> Check the model number under **Settings → About device**. It must be **TB-9707F** (China model).
> Stop if you’re on stock ZUI, Media22, a different slot or a later Y700 generation.

[Watch the 60-second demo](https://x.com/SCP120/status/2137785954060706191) · [Read the upgrade guide](INSTALL.md) · [View the beta release](https://github.com/SCP120/y700-cos17-port/releases/tag/media32)

![ColorOS 17 on the first-generation Lenovo Legion Y700](assets/y700.svg)

## Get Media32

If you already have a Media28 backup, **use the local kit**. It saves nearly 8 GB of downloading. Both routes give you the same four signed upgrade images.

| Choose one | Download | What you get |
|---|---|---|
| Build locally from your Media28 backup | [Local kit · 189 MB](https://github.com/SCP120/y700-cos17-port/releases/download/media32/Y700-Media32-local-kit.zip) | Python tool and patch for the four changed images |
| Get all ten images | [Full ROM · 8.10 GB](https://downloads.sourceforge.net/project/y700-cos17-port/Media32/Y700-TB9707F-EX01-Media32.zip) | One ZIP from SourceForge |

[Checksums and GitHub mirror](DOWNLOADS.md) · [Local build instructions for Windows, macOS and Linux](LOCAL-BUILD.md)

Neither ZIP is a recovery installer. The full ROM has the same Media28 requirement. Back up your data and keep all ten original Media28 images for rollback.

## Build locally in one command

Extract the local kit and leave the inner patch ZIP intact. Open a terminal in the folder containing `scripts`. With Python 3.11 or newer, run the following command, replacing `../Media28` with your backup folder.

~~~sh
python3 scripts/local_build.py ../Media28 --output ../Media32
~~~

On Windows, use `py -3` in place of `python3`. Choose a new output folder with at least 7.87 GB of free space.

The tool checks your backup and patch, then rebuilds `system.img`, `system_ext.img`, `product.img` and `vbmeta_system.img`. It checks all four against the [release hashes](manifests/SHA256SUMS). It runs offline and never flashes your tablet. Follow the [device checks](INSTALL.md) before using the images.

## What’s in this beta?

- **Tablet features.** The [demo](https://x.com/SCP120/status/2137785954060706191) shows resizable split screen, floating windows, lock screen customization and Smart Sidebar. OPPO Share opened and searched for devices. File transfer is untested.
- **Facebook HDR adjustment.** Media32 limits brightness boosts for specific Facebook windows. Highlights may look dimmer. The display still advertises HDR support.
- **Known limits.** Scrolling tests recorded dropped frames. The demo was filmed at 30 fps with 120 Hz selected on the tablet. Charging, thermal behavior and full stock restoration still need separate review. See the [test results](VERIFICATION.md).

This build uses development signatures. Keep OPPO system updates disabled. There is no OTA update for this port.

## For developers

[Build the framework from source](BUILD.md) · [Inspect the HDR patch](framework/FeedWindow.java) · [Review 693 file changes](manifests/changes.tsv) · [Credits](CREDITS.md)

The local kit reconstructs signed images from binary differences. The framework build is separate and starts from the Media28 framework JAR. This repository excludes the full proprietary OS build environment, kernel source and private signing keys.

The [MIT license](LICENSE) covers our original tools and documentation. It excludes firmware, binary patch data, third-party components and trademarks.
