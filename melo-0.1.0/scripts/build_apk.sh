#!/usr/bin/env bash
# Build a debug APK on Linux, WSL or a CI runner.
#
#   bash scripts/build_apk.sh
#
# Everything buildozer needs is installed first, so a fresh Ubuntu works.
set -euo pipefail

cd "$(dirname "$0")/.."

SUDO=""
if [ "$(id -u)" -ne 0 ]; then
  SUDO="sudo"
fi

echo "==> installing system packages"
$SUDO apt-get update
$SUDO apt-get install -y --no-install-recommends \
  git zip unzip openjdk-17-jdk python3-pip python3-venv \
  autoconf libtool pkg-config zlib1g-dev libncurses-dev libtinfo6 \
  cmake libffi-dev libssl-dev libltdl-dev

echo "==> installing buildozer"
python3 -m pip install --upgrade pip
python3 -m pip install "buildozer==1.5.0" "cython==0.29.36"

echo "==> building (first run downloads the Android SDK/NDK, 20-40 min)"
buildozer -v android debug

echo
echo "==> done"
ls -lh bin/*.apk
