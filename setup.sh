#!/bin/bash
# Setup script for Omarchy Notes

set -e

echo "=== Omarchy Notes Setup ==="
echo

# Check if running on Arch Linux
if [ ! -f /etc/arch-release ]; then
    echo "Warning: This script is designed for Arch Linux"
    read -p "Continue anyway? (y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# 1. System dependencies
echo "Step 1: Installing system dependencies..."
echo "This requires sudo access."
sudo pacman -S --needed python python-pip python-gobject gtk4 libadwaita \
    portaudio pipewire pipewire-pulse sqlite ffmpeg

echo
echo "Step 2: Creating virtual environment..."
if [ ! -d "venv" ]; then
    python -m venv venv
    echo "Created virtual environment: venv/"
else
    echo "Virtual environment already exists: venv/"
fi

echo
echo "Step 3: Installing Python package in venv..."
./venv/bin/pip install --upgrade pip
./venv/bin/pip install -e .

echo
echo "Step 4: Initializing directories..."
./venv/bin/python -c "from omarchy_notes.core import get_config; get_config()"

echo
echo "Step 5: Creating default config..."
mkdir -p ~/.config/omarchy-notes
if [ ! -f ~/.config/omarchy-notes/config.yaml ]; then
    cp config/default.yaml ~/.config/omarchy-notes/config.yaml
    echo "Created: ~/.config/omarchy-notes/config.yaml"
else
    echo "Config already exists: ~/.config/omarchy-notes/config.yaml"
fi

echo
echo "=== Setup Complete ==="
echo
echo "Virtual environment created at: ./venv/"
echo
echo "Next steps:"
echo "1. Test CLI: ./venv/bin/omarchy-notes record 'test' --list-devices"
echo "   Or activate venv: source venv/bin/activate"
echo "2. Launch GUI: ./omarchy-notes-gui"
echo "3. For MCP integration, see INSTALL.md"
echo
echo "Note: The CLI command 'omarchy-notes' is available in the venv."
echo "      Use './venv/bin/omarchy-notes' or activate the venv first."
echo
echo "Optional: Download LLM model for note generation"
echo "  mkdir -p ~/.local/share/omarchy-notes/models/llama"
echo "  cd ~/.local/share/omarchy-notes/models/llama"
echo "  wget https://huggingface.co/TheBloke/Mistral-7B-Instruct-v0.2-GGUF/resolve/main/mistral-7b-instruct-v0.2.Q4_K_M.gguf"
echo
