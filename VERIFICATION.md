# TB-9707F Media32 development build

This EX01 C.01 build uses the project AVB key and separate development certificates for the two fs-verity manifests. It is specific to the Media28 partition layout. Keep the Media28 rollback set.

## Build verification

- All three filesystems passed fsck.erofs. Independent comparison before and after AVB signing verified 14,699 paths, with 693 expected replacements and no other content or metadata differences.
- The two manifests verified with v3 and v4 signatures. All 314 system records and 430 system_ext records passed the SHA-256 descriptor and Merkle-root checks. Four absent donor location files were excluded in system_ext.
- Android tools loaded all 24 boot images offline. The build checked 366 DEX checksum records and 621 output paths. Of 268 ODEX dependencies, 267 were rebuilt. BeidouMsgService had no installed APK and its leftover ODEX was retained.
- Both AVB checks passed, including recovery and vbmeta_system. Logical partitions total 8,434,675,712 bytes. All ten files in the Media28 rollback set passed checksum verification.
- The tablet booted on slot A with matching vbmeta digest, encryption, enforcing SELinux and odsign verification success. The installed framework and both manifests matched the staged SHA-256 values.

## Display tests

The framework adjusts base application windows in com.facebook.katana requesting HDR at exactly 2× headroom. The guard simulation passed 240 cases. Facebook now reports 1× headroom, inactive EDR and equal display and SDR brightness. Highlights can be reduced in these windows. The display continues advertising HDR types 2, 3 and 4. Hardware composition was active, with free rotation and normal animations.

Two scroll runs for each app returned to the launcher on all four attempts. Facebook reported 11/428 and 9/418 janky frames. Shopee reported 57/303 and 24/499. Launcher focus alone does not establish what the panel showed. No device wipe or app data reset was performed.
