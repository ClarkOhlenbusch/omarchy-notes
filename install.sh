#!/bin/bash
# Install Omarchy Notes as a system package

set -e

echo "=== Omarchy Notes Installation ==="
echo

# Check if we're in the right directory
if [ ! -f "PKGBUILD" ]; then
    echo "Error: PKGBUILD not found. Run this from the project directory."
    exit 1
fi

# Check system dependencies
echo "Step 1: Checking system dependencies..."
MISSING_DEPS=()

for dep in python python-pip python-gobject gtk4 libadwaita portaudio pipewire pipewire-pulse sqlite ffmpeg; do
    if ! pacman -Qi "$dep" &> /dev/null; then
        MISSING_DEPS+=("$dep")
    fi
done

if [ ${#MISSING_DEPS[@]} -gt 0 ]; then
    echo "Missing dependencies: ${MISSING_DEPS[*]}"
    read -p "Install missing dependencies? (requires sudo) [Y/n] " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]] || [[ -z $REPLY ]]; then
        sudo pacman -S --needed "${MISSING_DEPS[@]}"
    else
        echo "Please install dependencies manually: sudo pacman -S ${MISSING_DEPS[*]}"
        exit 1
    fi
fi

echo "✓ System dependencies satisfied"
echo

# Install build dependencies
echo "Step 2: Installing build dependencies..."
if ! pacman -Qi python-build &> /dev/null || ! pacman -Qi python-installer &> /dev/null; then
    sudo pacman -S --needed python-build python-installer python-wheel python-setuptools
fi
echo "✓ Build dependencies installed"
echo

# Initialize git if not already (required for pkgver)
if [ ! -d .git ]; then
    echo "Step 3: Initializing git repository..."
    git init
    git add -A
    git commit -m "Initial commit for packaging"
    echo "✓ Git repository initialized"
    echo
fi

# Build the package
echo "Step 4: Building package with makepkg..."
makepkg -sf --noconfirm

# Find the built package
PKG_FILE=$(ls -t omarchy-notes-*.pkg.tar.zst 2>/dev/null | head -1)

if [ -z "$PKG_FILE" ]; then
    echo "Error: Package build failed"
    exit 1
fi

echo "✓ Package built: $PKG_FILE"
echo

# Install the package
echo "Step 5: Installing package with pacman..."
sudo pacman -U --noconfirm "$PKG_FILE"

echo
echo "=== Installation Complete ==="
echo
echo "Omarchy Notes is now installed on your system!"
echo
echo "Usage:"
echo "  • CLI: omarchy-notes record 'Meeting Title'"
echo "  • GUI: omarchy-notes-gui (or launch from application menu)"
echo "  • MCP Server: omarchy-notes-mcp-server"
echo
echo "Commands are now available system-wide."
echo "Configuration: ~/.config/omarchy-notes/config.yaml"
echo "Data: ~/.local/share/omarchy-notes/"
echo
echo "To uninstall: sudo pacman -R omarchy-notes"
echo
