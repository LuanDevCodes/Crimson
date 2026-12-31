#!/bin/bash

# If launched via double-click (without an attached terminal), reopen inside an available terminal emulator (Item M8)
if [ ! -t 1 ]; then
    if command -v konsole >/dev/null 2>&1; then
        exec konsole --hold -e bash "$0"
    elif command -v gnome-terminal >/dev/null 2>&1; then
        exec gnome-terminal -- bash -c "bash \"$0\"; read -p 'Press [Enter] to close...'"
    elif command -v xfce4-terminal >/dev/null 2>&1; then
        exec xfce4-terminal --hold -e "bash \"$0\""
    elif command -v x-terminal-emulator >/dev/null 2>&1; then
        exec x-terminal-emulator -e bash "$0"
    elif command -v xterm >/dev/null 2>&1; then
        exec xterm -hold -e bash "$0"
    fi
fi

# Navigate to the project root directory (one level above Compile_project)
cd "$(dirname "$0")/.."

echo "=================================================="
echo "       COMPILING PROJECT CRIMSON (LINUX)          "
echo "=================================================="
echo ""

# Stops the build with a clear message, instead of continuing and packaging a broken (or old) binary
falhar() {
    echo ""
    echo "[!] BUILD FAILED: $1"
    read -p "Press [Enter] to close this window..."
    exit 1
}

# Remove previous build artifacts to prevent packaging conflicts
echo "[*] [1/4] Cleaning previous builds..."
rm -rf build dist Crimson.spec
[ -e dist ] && falhar "the old 'dist' folder could not be removed"

# Deno must be in deno/deno before compiling
if [ ! -x deno/deno ]; then
    echo "[!] deno/deno not found. Download deno-x86_64-unknown-linux-gnu.zip from"
    echo "[!] https://github.com/denoland/deno/releases and extract the 'deno' file into the deno folder."
    read -p "Press [Enter] to close this window..."
    exit 1
fi

# Install or verify the exact library versions, otherwise an old venv would ship outdated (vulnerable) libraries
./venv/bin/pip install -r Requirements/requirements_linux.txt || falhar "pip could not install the dependencies"

# Bundle Python source, icon assets and Deno into a single ELF binary
# --name Crimson: binary name | --paths .: lets PyInstaller find the 'crimson' package | crimson/__main__.py: entry point
# --add-binary deno/deno:deno, the JavaScript runtime goes inside the binary, in a folder named 'deno' (see motor.py)
echo "[*] [2/4] Packaging dependencies with PyInstaller..."
./venv/bin/pyinstaller --noconsole --onefile \
  --name Crimson \
  --paths . \
  --exclude-module setuptools \
  --add-data "crimson/Icons:Icons" \
  --add-binary "deno/deno:deno" \
  --add-data "LICENSE:." \
  --add-data "THIRD_PARTY_NOTICES.md:." \
  --add-data "licenses:licenses" \
  crimson/__main__.py || falhar "PyInstaller returned an error (see the messages above)"
[ -f dist/Crimson ] || falhar "PyInstaller did not create dist/Crimson"

# Grant execution permission to the generated Linux binary in dist/
echo "[*] [3/4] Applying execution permissions..."
chmod +x dist/Crimson || falhar "could not make dist/Crimson executable"

# Release folder: the binary and every document that must travel with it
# (the GPL and the bundled libraries require their license texts to travel with the executable)
echo "[*] [4/4] Assembling the release archive..."
PACOTE="dist/Crimson-linux-x86_64"
rm -rf "$PACOTE"
mkdir -p "$PACOTE" || falhar "could not create $PACOTE"
cp dist/Crimson "$PACOTE/Crimson" || falhar "could not copy the binary"
cp LICENSE "$PACOTE/LICENSE" || falhar "could not copy LICENSE"
cp THIRD_PARTY_NOTICES.md "$PACOTE/THIRD_PARTY_NOTICES.md" || falhar "could not copy THIRD_PARTY_NOTICES.md"
cp -r licenses "$PACOTE/licenses" || falhar "could not copy the licenses folder"

# .tar.gz (and not .zip) keeps the executable permission of the binary, so it runs right after extracting
tar -czf dist/Crimson-linux-x86_64.tar.gz -C dist Crimson-linux-x86_64 || falhar "could not create the .tar.gz"

echo ""
echo "=================================================="
echo "       [OK] COMPILATION COMPLETED SUCCESSFULLY!   "
echo "=================================================="
echo "Executable available at: dist/Crimson"
echo "Release package: dist/Crimson-linux-x86_64.tar.gz (upload this file to the GitHub release)"
echo ""
read -p "Press [Enter] to close this window..."