#!/bin/sh
# Builds dist/Ikemen_Roster-x86_64.AppImage and its .sha256, both to be attached to a GitHub release.
# Needs: pip install pyinstaller PySide6_Essentials certifi, and tools/fetch-7zip.sh run once.
set -eu
cd "$(dirname "$0")/.."
name=Ikemen_Roster-x86_64.AppImage
get() { [ -s "build/$1" ] || curl -fL --retry 3 -o "build/$1" "https://github.com/AppImage/$2"; }
mkdir -p build dist
get appimagetool appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
get runtime type2-runtime/releases/download/continuous/runtime-x86_64
chmod +x build/appimagetool
rm -rf build/dist build/AppDir
python3 -m PyInstaller --noconfirm --log-level WARN --distpath build/dist --workpath build/work packaging/ikemen-roster.spec
mkdir -p build/AppDir/usr
mv build/dist/ikemen-roster build/AppDir/usr/bin
python3 packaging/prune.py build/AppDir/usr/bin/_internal
cp packaging/ikemen-roster.desktop packaging/ikemen-roster.svg build/AppDir/
ln -s ikemen-roster.svg build/AppDir/.DirIcon
ln -s usr/bin/ikemen-roster build/AppDir/AppRun
version=$(build/AppDir/AppRun --version | cut -d' ' -f3)
ARCH=x86_64 VERSION=$version build/appimagetool --appimage-extract-and-run --no-appstream \
    --runtime-file build/runtime build/AppDir "dist/$name.new"
mv "dist/$name.new" "dist/$name"
(cd dist && sha256sum "$name" > "$name.sha256")
echo "Built version $version: dist/$name, $(du -h "dist/$name" | cut -f1)"
