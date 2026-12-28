#!/usr/bin/env bash
# Puts the static 7-Zip binary (zip, 7z and rar) in vendor/. Its licence goes with it.
set -euo pipefail
cd "$(dirname "$0")/.."
version=26.06
sum=2b539cf067b2ad48e1baa5093dbaa8818b73542d1222a0ffde9dc5f2922ea62e
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
curl -fsSL -o "$temp/7z.tar.xz" "https://github.com/ip7z/7zip/releases/download/$version/7z${version/./}-linux-x64.tar.xz"
echo "$sum  $temp/7z.tar.xz" | sha256sum -c --quiet
mkdir -p vendor
tar xf "$temp/7z.tar.xz" -C vendor 7zzs License.txt
echo "vendor/7zzs $version is ready"
