#!/bin/bash
# Install Omarchy Notes as a system application

set -e

echo "=== Omarchy Notes Installation ==="
echo

# Check if running as root
if [ "$EUID" -eq 0 ]; then
    echo "Please run this script as a regular user (not root)."
    echo "The script will ask for sudo when needed."
    exit 1
fi

# Check we're in the right directory
if [ ! -f "pyproject.toml" ] || [ ! -d "src/omarchy_notes" ]; then
    echo "Error: Run this from the omarchy-notes project directory"
    exit 1
fi

# Check Python version
PYTHON_VERSION=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
echo "Detected Python version: $PYTHON_VERSION"
echo

# Pip temp/cache tuning for large wheels
PIP_TMPDIR="${OMARCHY_PIP_TMPDIR:-/var/tmp}"
PIP_COMMON_ARGS="--break-system-packages --no-cache-dir"

# Step 1: Install system (non-Python) dependencies
echo "Step 1: Installing system dependencies..."
SYSTEM_DEPS="python python-pip python-build python-wheel python-setuptools gtk4 libadwaita python-gobject portaudio pipewire pipewire-pulse sqlite ffmpeg cmake"
MISSING_DEPS=()

for dep in $SYSTEM_DEPS; do
    if ! pacman -Qi "$dep" &> /dev/null; then
        MISSING_DEPS+=("$dep")
    fi
done

if [ ${#MISSING_DEPS[@]} -gt 0 ]; then
    echo "Installing: ${MISSING_DEPS[*]}"
    sudo pacman -S --needed "${MISSING_DEPS[@]}"
fi
echo "✓ System dependencies OK"

# Step 2: Install Python dependencies via pip
# (pacman Python packages are for 3.14 but system is 3.13)
echo
echo "Step 2: Installing Python dependencies (core + transcription + generation)..."
# Install CPU torch by default to avoid multi-GB CUDA wheel downloads on normal installs.
TORCH_BACKEND="${OMARCHY_TORCH_BACKEND:-cpu}"  # cpu|cuda
if [ "$TORCH_BACKEND" = "cuda" ]; then
    echo "Installing PyTorch backend: CUDA"
    sudo env TMPDIR="$PIP_TMPDIR" python3 -m pip install $PIP_COMMON_ARGS torch
else
    echo "Installing PyTorch backend: CPU (default)"
    sudo env TMPDIR="$PIP_TMPDIR" python3 -m pip install $PIP_COMMON_ARGS \
        --index-url https://download.pytorch.org/whl/cpu \
        torch
fi

sudo env TMPDIR="$PIP_TMPDIR" python3 -m pip install $PIP_COMMON_ARGS \
    pyaudio numpy pyyaml pydantic pydantic-settings click loguru rich aiosqlite \
    mcp transformers llama-cpp-python psutil
echo "✓ Python dependencies OK"

# Step 3: Build wheel
echo
echo "Step 3: Building package..."
rm -rf dist/ build/ src/*.egg-info
python3 -m build --wheel --no-isolation
echo "✓ Package built"

# Step 4: Install the package
echo
echo "Step 4: Installing omarchy-notes..."
sudo python3 -m pip install --break-system-packages --no-deps --force-reinstall dist/*.whl
# Keep user entrypoints in sync (shell PATH usually prefers ~/.local/bin).
python3 -m pip install --user --break-system-packages --no-deps --force-reinstall dist/*.whl
echo "✓ Package installed"

# Step 5: Install desktop file and icon
echo
echo "Step 5: Installing desktop integration..."
sudo install -Dm644 packaging/omarchy-notes.desktop \
    /usr/share/applications/omarchy-notes.desktop
sudo install -Dm644 packaging/omarchy-notes.png \
    /usr/share/pixmaps/omarchy-notes.png
sudo install -Dm644 config/default.yaml \
    /usr/share/omarchy-notes/config.yaml
if [ -d "config/templates" ]; then
    for template in config/templates/*.yaml; do
        [ -f "$template" ] || continue
        sudo install -Dm644 "$template" \
            "/usr/share/omarchy-notes/templates/$(basename "$template")"
    done
fi
echo "✓ Desktop integration OK"

# Step 6: Auto-download and configure recommended note model
echo
echo "Step 6: Setting up note-generation model..."
if [ "${OMARCHY_SKIP_MODEL_DOWNLOAD:-0}" = "1" ]; then
    echo "Skipping model setup because OMARCHY_SKIP_MODEL_DOWNLOAD=1"
else
python3 - <<'PY'
from pathlib import Path
import yaml

from omarchy_notes.generation import ModelManager

config_path = Path.home() / ".config" / "omarchy-notes" / "config.yaml"
config_path.parent.mkdir(parents=True, exist_ok=True)

if config_path.exists():
    with open(config_path, "r") as f:
        cfg = yaml.safe_load(f) or {}
else:
    cfg = {}

generation = cfg.setdefault("generation", {})

manager = ModelManager(Path.home() / ".local" / "share" / "omarchy-notes" / "models")
model_id = generation.get("preferred_model_id") or manager.recommend_model()
info = manager.get_model_info(model_id)

print(f"Recommended model: {model_id} ({info['name']})")
model_path = manager.download_model(model_id, quant=info["recommended_quant"])
print(f"Model ready: {model_path}")

current_path = generation.get("model_path")
if not current_path or not Path(current_path).expanduser().exists():
    generation["model_path"] = str(model_path)
    generation["preferred_model_id"] = model_id
    with open(config_path, "w") as f:
        yaml.dump(cfg, f, default_flow_style=False, sort_keys=False)
    print(f"Updated config model_path in: {config_path}")
else:
    print(f"Keeping existing config model_path: {current_path}")
PY
fi
echo "✓ Model setup complete"

# Step 7: Verify installation
echo
echo "Step 7: Verifying..."
if python3 -c "import omarchy_notes; import loguru; import click; import transformers; import torch; import llama_cpp; print('✓ All imports OK')" 2>/dev/null; then
    echo "✓ Installation verified"
else
    echo "✗ Warning: Some imports failed"
fi

if command -v omarchy-notes &> /dev/null; then
    echo "✓ CLI command available"
else
    echo "✗ CLI command not found"
fi

echo
echo "=== Installation Complete ==="
echo
echo "Usage:"
echo "  CLI:  omarchy-notes record 'Meeting Title'"
echo "  GUI:  omarchy-notes-gui"
echo "        Or launch 'Omarchy Notes' from application menu"
echo
echo "No extra setup should be needed."
echo "Torch backend defaults to CPU to avoid large CUDA downloads."
echo "To install CUDA torch instead, run:"
echo "  OMARCHY_TORCH_BACKEND=cuda ./install.sh"
echo "If you want to skip model auto-download during install, set:"
echo "  OMARCHY_SKIP_MODEL_DOWNLOAD=1 ./install.sh"
echo
