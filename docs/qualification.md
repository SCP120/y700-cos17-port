# Media22 qualification record

**Decision: hold installation and distribution.** The frozen input set is [pinned](../installer/Media22.sha256). Its host results apply only to these image bytes.

| Check | Result |
|---|---|
| SHA-256 | All ten images matched the completed Media22 export |
| Android Verified Boot | External development public key, verified chain and matching vbmeta digest |
| Logical layout | 8,434,675,712 bytes of logical images within the 8,585,740,288-byte group |
| Super round trip | All five slot A images matched byte for byte. Empty slot B logical images |
| EROFS | Host checks passed for product, system and system_ext |
| Camera | SDK JAR matched local v22 output. Java 17 compile and lens role test passed |
| Patch replay | All five modified text files matched extracted Media22 content |
| ZIP | Exact member set and SHA-256 verified after packaging |

The raw EROFS inputs produced sparse-format probe warnings during packing. The packer and byte comparisons completed successfully. The temporary super image is excluded from the ZIP.

- vbmeta SHA-256 digest `ed7b579b6a7cf94d801dab998b3802609ebe668c2e8306ac7cc958c8f90e6c8f`
- Reconstructed super SHA-256 `ee764e3028839b82630e1519960ed24f2d1d98160dad3713b44dd6f8d5e01df8`
- Camera SDK SHA-256 `857a5e3f141fc2e4d2f33a416a201e196ed05db93bb8cd7a6b554ef8d865c386`

## Open evidence

The [qualification tool](../scripts/qualify.py) defines 24 categories. Media20 had zero automated failures and 24 unverified categories. Its result cannot be transferred to Media22. No linked Media22 device report has passed review.

After owner clearance, the lead should bind preflight results to the current vbmeta digest, then check encrypted reboot, SELinux, app launches and crashes before and after the [46 workflows](../configs/tb9707f/workflows.tsv). Review each camera separately, lens changes, mode label, preview alignment, video, audio routes, display timing, radios, sensors, physical keys, USB, DRM and stability. Record CTS, VTS, CTS Verifier and Camera ITS separately. Keep the owner’s electrical and restoration evidence distinct.

## Signed snapshot replay

The private replay verified ten baseline images, six delta files and ten reconstructed outputs. Each output matched the frozen manifest. This reproduces the signed snapshot from the exact baseline without rebuilding proprietary inputs from source.
