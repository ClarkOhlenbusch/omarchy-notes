#!/bin/bash
# Uninstall Omarchy Notes

echo "=== Omarchy Notes Uninstall ==="
echo

# Check if installed
if ! command -v omarchy-notes &> /dev/null; then
    echo "Omarchy Notes doesn't appear to be installed."
    exit 0
fi

echo "This will remove Omarchy Notes from your system."
echo "Your recordings and configuration will be kept in:"
echo "  • ~/.config/omarchy-notes/"
echo "  • ~/.local/share/omarchy-notes/"
echo

read -p "Continue with uninstall? [y/N] " -n 1 -r
echo

if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "Removing package..."
    sudo pip uninstall -y omarchy-notes 2>/dev/null || true

    echo "Removing desktop files..."
    sudo rm -f /usr/share/applications/omarchy-notes.desktop
    sudo rm -f /usr/share/pixmaps/omarchy-notes.png
    sudo rm -rf /usr/share/omarchy-notes

    echo
    echo "Omarchy Notes has been uninstalled."
    echo
    echo "To also remove your data:"
    echo "  rm -rf ~/.config/omarchy-notes"
    echo "  rm -rf ~/.local/share/omarchy-notes"
else
    echo "Uninstall cancelled."
fi
