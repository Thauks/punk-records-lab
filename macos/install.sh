#!/bin/bash
# Run from a reviewed checkout. Install into a fresh, user-owned directory.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
[[ $(uname -s) == Darwin ]] || { echo "Requires macOS."; exit 1; }
app=${1:-"$HOME/Applications/Punk Records.app"}
[[ "$app" == /*.app && ! -e "$app" && ! -L "$app" ]] || { echo "Choose a new absolute .app path."; exit 1; }
xcode-select -p >/dev/null || { echo "Install Command Line Tools first."; exit 1; }
if ! command -v python3.14 >/dev/null; then
    command -v brew >/dev/null || { echo "Install Python 3.14 or Homebrew first."; exit 1; }
    brew install python@3.14
fi
case "$(uname -m)" in
    arm64) arch=arm64; sha=4df1e454ac5385da12332df159e74c1c834cd59aac80dc084d0dcac3a9ce4876 ;;
    x86_64) arch=amd64; sha=1e85787809b37cd1917f67029f47f47ee9c9940545beb1f60e08ee5feac3fade ;;
    *) echo "Unsupported architecture."; exit 1 ;;
esac
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
curl -fsSL "https://github.com/FiloSottile/age/releases/download/v1.4.0/age-v1.4.0-darwin-$arch.tar.gz" -o "$tmp/age.tgz"
echo "$sha  $tmp/age.tgz" | shasum -a 256 -c -
tar -xzf "$tmp/age.tgz" -C "$tmp" age/age age/age-keygen age/LICENSE
mkdir -p "$(dirname "$app")"
mkdir "$app"
res="$app/Contents/Resources"
mkdir -p "$app/Contents/MacOS" "$res"
mv "$tmp/age" "$res/"
python3.14 -I -m venv "$res/owner"
python3.14 -I -m venv "$res/adapter"
"$res/owner/bin/python" -I -m pip install --only-binary=:all: -c requirements-dev.txt . pyobjc-framework-Cocoa==13.1
"$res/adapter/bin/python" -I -m pip install --only-binary=:all: -c requirements-dev.txt '.[bridge]'
cp macos/owner.py LICENSE "$res/"
cp macos/Info.plist "$app/Contents/"
cp macos/start "$app/Contents/MacOS/PunkRecords"
chmod 700 "$app/Contents/MacOS/PunkRecords"
echo "Ready. Open $app in Finder. Keep it at this location."
