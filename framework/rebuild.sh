#!/usr/bin/env bash
# Arguments are an original Media28 framework JAR and a new output directory.
set -euo pipefail
: "${ANDROID_HOME:?Set ANDROID_HOME to the Android SDK root}"
here=$(cd "$(dirname "$0")" && pwd)
lib="$ANDROID_HOME/cmdline-tools/latest/lib"
align="$ANDROID_HOME/build-tools/36.0.0/zipalign"
test -x "$align"
export CLASSPATH=".:$(find "$lib" -name '*.jar' | paste -sd: -)"
export PYTHONOPTIMIZE=0
mkdir "$2"
cp "$1" "$2/oplus-framework.jar"
cd "$2"
echo '7f98ee1278817da36cf1ac9d33e3c2c498bfe27d62622ff5bd24a4433ee35bc0  oplus-framework.jar' | shasum -a 256 -c -
unzip -p oplus-framework.jar classes.dex > classes.dex
javac -proc:none -d . "$here/FeedWindow.java" "$here/Verify.java"
java FeedWindow
python3 -B "$here/pack.py" sort
java Verify
python3 -B "$here/guards.py"
# Match the four-byte stored DEX alignment in the Media32 framework.
"$align" 4 packed.jar fit.jar
echo 'e1d34db15cc6fd4b04c8433f1b29cf8831d1c5f146b4cc1394b39e44526e78da  fit.jar' | shasum -a 256 -c -
