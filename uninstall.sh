#!/bin/bash
# Uninstall Omarchy Notes

echo "=== Omarchy Notes Uninstall ==="
echo

# Check if installed
if ! pacman -Qi omarchy-notes &> /dev/null; then
    echo "Omarchy Notes is not installed."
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
    sudo pacman -R omarchy-notes
    echo
    echo "Omarchy Notes has been uninstalled."
    echo
    echo "To remove your data as well:"
    echo "  rm -rf ~/.config/omarchy-notes"
    echo "  rm -rf ~/.local/share/omarchy-notes"
else
    echo "Uninstall cancelled."
fi
