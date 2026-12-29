# Media32 upgrade scope

**Stop if you are on stock ZUI, Media22, an unknown build or a slot other than A.** This package contains raw images for an existing TB-9707F PRC Media28 layout. A matching model name alone is insufficient. Do not use recovery ZIP installation or the Media22 installer.

## Read-only preflight

Back up user data separately. Preserve a verified Media28 rollback set and a working recovery path. Compare all ten saved images with [the baseline manifest](manifests/Media28.sha256) on the host. Connect only the target tablet for these checks.

~~~sh
manifest="$PWD/manifests/Media28.sha256"
(cd /path/to/Media28 && shasum -a 256 -c "$manifest")
adb shell getprop ro.product.model
adb shell getprop ro.boot.slot_suffix
adb shell getprop ro.boot.vbmeta.digest
~~~

Expected results are TB-9707F, _a and the Media28 boot digest below. Stop on any mismatch.

~~~text
cc8c81341c60eac860fa6d8719e00a4b26d29780393b3040ffeb3c0e3ec75fe8
~~~

## Recorded lab procedure

The validated transition used an unlocked tablet, product tb9707f, active slot A, no pending snapshot update and userspace fastboot for logical partitions. Each logical partition already matched the following image length. No partition resize was part of this transition.

| Partition | Image bytes | Mode |
|---|---:|---|
| system_a | 6,684,504,064 | fastbootd |
| system_ext_a | 987,922,432 | fastbootd |
| product_a | 189,415,424 | fastbootd |
| vbmeta_system_a | 2,688 | bootloader fastboot |

The maintainer wrote those four images in table order, checking logical sizes before and after, then rebooted. The other six images match Media28. Do not mix builds, wipe, relock or use a generic flash-all script. This record covers one lab upgrade. A stock installation and a complete recovery rehearsal are outside its scope.

The tested Media32 boot digest was `0e5309d8973ec61663354978032dd2b6e26314b98558fc1dd56163f5d0b45c7b`. Check boot completion, encryption and enforcing SELinux against the [test record](VERIFICATION.md). Do not share device identifiers or unredacted logs.
