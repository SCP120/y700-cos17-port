#!/bin/bash
# Run from the repository root with an external test certificate.
set -euo pipefail
sdk=${1:?Android SDK}
key=${2:?Private signing directory}
out=${3:?New output directory}
bt="$sdk/build-tools/36.0.0"
api="$sdk/platforms/android-36/android.jar"
mkdir "$out"
mkdir "$out/classes"
javac --release 8 -classpath "$api" -d "$out/classes" tools/audio-probe/SpeakerTest.java
"$bt/d8" --min-api 36 --lib "$api" --output "$out" "$out/classes/local/tb9707f/audio/"*.class
"$bt/aapt2" link -I "$api" --min-sdk-version 36 --target-sdk-version 37 \
    --manifest tools/audio-probe/AndroidManifest.xml -o "$out/raw.apk"
(cd "$out" && zip -q raw.apk classes.dex)
"$bt/zipalign" 4 "$out/raw.apk" "$out/aligned.apk"
"$bt/apksigner" sign --key "$key/key.pk8" --cert "$key/key.crt" \
    --out "$out/test.apk" "$out/aligned.apk"
"$bt/apksigner" verify "$out/test.apk"
"$bt/aapt2" dump permissions "$out/test.apk"
