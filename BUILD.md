# Reproduce Media22 offline

## Restore the signed image set

The input is the exact [EX01 memfd baseline](installer/memfd.sha256). The six private Zstandard patches contain firmware-derived bytes and must stay outside Git. Use Bash, shasum, Zstandard and a new local output path. On macOS use an APFS volume for the clone operation.

```sh
bash installer/replay.sh /private/memfd /private/private-delta /private/restored
python3 installer/beta.py /private/rebuilt.zip --pack /private/restored
```

The replay checks ten original images and six [delta hashes](installer/delta.sha256). It carries forward boot, dtbo, recovery and system. It reconstructs odm, product, system_ext, vbmeta, vbmeta_system and vendor. All ten outputs must match [Media22](installer/Media22.sha256). Use Python 3.12 for the recorded ZIP layout. If packing fails, quarantine the incomplete file and choose a fresh destination.

## Review source changes

Use a disposable copy of the extracted memfd files with product, system_ext and vendor directories. Set CONFIG to the absolute path of [the EX01 profile](configs/tb9707f/EX01-C01/). Run from the extracted root.

```sh
shasum -a 256 -c "$CONFIG/original.sha256"
patch -p1 < "$CONFIG/memfd-to-media22.patch"
shasum -a 256 -c "$CONFIG/expected.sha256"
```

The patch covers media service selection, tracing, processor label, init and SELinux changes. The [added libraries](configs/tb9707f/EX01-C01/media22-libs.sha256), camera SDK, compiled ODM policy, image metadata and signatures require separate inputs. The private delta preserves them. The [base builder](scripts/build-export.sh) alone cannot regenerate this signed trial from an OPPO OTA.

## Check the camera sources

Use JDK 21 with Java 17 language support and Android SDK platform 36. Set ANDROID_JAR to the platform android.jar. Run from the repository root on macOS or Linux.

```sh
classes=$(mktemp -d)
javac --release 17 -cp "$ANDROID_JAR" -d "$classes" tools/camera/*.java
java -cp "$classes:$ANDROID_JAR" com.oplus.ocs.camera.producer.info.Tb9707fCameraRolesTest
python3 -B -m unittest discover -s tests -p test_beta.py
```

The Java test covers camera role assignment. It does not execute Android UI code or validate the final camera viewfinder.
