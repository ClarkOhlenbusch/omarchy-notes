#!/bin/bash
# Verification script for Omarchy Notes installation

set -e

echo "=== Omarchy Notes Verification ==="
echo

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

success() {
    echo -e "${GREEN}✓${NC} $1"
}

warning() {
    echo -e "${YELLOW}⚠${NC} $1"
}

error() {
    echo -e "${RED}✗${NC} $1"
}

# 1. Check Python version
echo "1. Checking Python version..."
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
    MAJOR=$(echo $PYTHON_VERSION | cut -d'.' -f1)
    MINOR=$(echo $PYTHON_VERSION | cut -d'.' -f2)

    if [ "$MAJOR" -ge 3 ] && [ "$MINOR" -ge 10 ]; then
        success "Python $PYTHON_VERSION (>=3.10 required)"
    else
        error "Python $PYTHON_VERSION found, but 3.10+ required"
        exit 1
    fi
else
    error "Python not found"
    exit 1
fi

# 2. Check system dependencies
echo
echo "2. Checking system dependencies..."

check_package() {
    if pacman -Qi "$1" &> /dev/null; then
        success "$1 installed"
        return 0
    else
        error "$1 not installed"
        return 1
    fi
}

MISSING_PACKAGES=()

for pkg in python-pip python-gobject gtk4 libadwaita portaudio pipewire pipewire-pulse sqlite ffmpeg; do
    if ! check_package "$pkg"; then
        MISSING_PACKAGES+=("$pkg")
    fi
done

if [ ${#MISSING_PACKAGES[@]} -gt 0 ]; then
    echo
    warning "Missing packages: ${MISSING_PACKAGES[*]}"
    echo "Install with: sudo pacman -S ${MISSING_PACKAGES[*]}"
fi

# 3. Check virtual environment
echo
echo "3. Checking virtual environment..."
if [ -d ./venv ]; then
    success "Virtual environment exists"

    # Check if package is installed in venv
    if ./venv/bin/python -c "import omarchy_notes" 2>/dev/null; then
        success "omarchy-notes package installed in venv"
        VERSION=$(./venv/bin/python -c "import omarchy_notes; print(omarchy_notes.__version__)")
        echo "  Version: $VERSION"
    else
        error "omarchy-notes package not installed in venv"
        echo "  Install with: ./venv/bin/pip install -e ."
        exit 1
    fi
else
    error "Virtual environment not found"
    echo "  Create with: python -m venv venv"
    echo "  Or run: ./setup.sh"
    exit 1
fi

# 4. Check Python dependencies in venv
echo
echo "4. Checking Python dependencies in venv..."

check_python_module() {
    if ./venv/bin/python -c "import $1" 2>/dev/null; then
        success "$1"
        return 0
    else
        error "$1 not installed in venv"
        return 1
    fi
}

REQUIRED_MODULES=(
    "pyaudio"
    "yaml"
    "pydantic"
    "click"
    "rich"
    "loguru"
    "numpy"
    "sqlite3"
)

MISSING_MODULES=()
for mod in "${REQUIRED_MODULES[@]}"; do
    if ! check_python_module "$mod"; then
        MISSING_MODULES+=("$mod")
    fi
done

# Check optional dependencies in venv
echo
echo "5. Checking optional dependencies in venv..."

if ./venv/bin/python -c "import faster_whisper" 2>/dev/null; then
    success "faster-whisper (transcription)"
else
    warning "faster-whisper not installed (required for transcription)"
    echo "  Install with: ./venv/bin/pip install faster-whisper"
fi

if ./venv/bin/python -c "import llama_cpp" 2>/dev/null; then
    success "llama-cpp-python (note generation)"
else
    warning "llama-cpp-python not installed (optional, for note generation)"
    echo "  Install with: ./venv/bin/pip install llama-cpp-python"
fi

if ./venv/bin/python -c "import mcp" 2>/dev/null; then
    success "mcp (agent integration)"
else
    warning "mcp not installed (optional, for MCP server)"
    echo "  Install with: ./venv/bin/pip install mcp"
fi

# GTK4 bindings are system-level, check with system Python
if python3 -c "import gi; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk" 2>/dev/null; then
    success "GTK4 Python bindings (system)"
else
    warning "GTK4 bindings not working (GUI won't work)"
fi

# 6. Check directory structure
echo
echo "6. Checking directory structure..."

if [ -d ~/.local/share/omarchy-notes ]; then
    success "Data directory exists"
else
    warning "Data directory not initialized"
    echo "  Run: ./venv/bin/python -c 'from omarchy_notes.core import get_config; get_config()'"
fi

if [ -d ~/.config/omarchy-notes ]; then
    success "Config directory exists"
else
    warning "Config directory not created"
fi

# 7. Check configuration
echo
echo "7. Checking configuration..."

if [ -f ~/.config/omarchy-notes/config.yaml ]; then
    success "Config file exists"
else
    warning "Config file not found (will use defaults)"
    echo "  Create with: cp config/default.yaml ~/.config/omarchy-notes/config.yaml"
fi

# 8. Check database
echo
echo "8. Checking database..."

if [ -f ~/.local/share/omarchy-notes/notes.db ]; then
    success "Database exists"

    # Check if database is valid
    if sqlite3 ~/.local/share/omarchy-notes/notes.db "SELECT COUNT(*) FROM sessions" &>/dev/null; then
        SESSION_COUNT=$(sqlite3 ~/.local/share/omarchy-notes/notes.db "SELECT COUNT(*) FROM sessions")
        success "Database is valid ($SESSION_COUNT sessions)"
    else
        error "Database exists but may be corrupted"
    fi
else
    warning "Database not created yet (will be created on first run)"
fi

# 9. Check CLI
echo
echo "9. Checking CLI..."

if [ -f ./venv/bin/omarchy-notes ]; then
    success "CLI command exists in venv"

    # Test help
    if ./venv/bin/omarchy-notes --help &>/dev/null; then
        success "CLI executes successfully"
    else
        error "CLI command fails"
    fi
else
    error "CLI command not found in venv"
    echo "  Make sure pip install completed successfully"
fi

# Check wrapper script
if [ -f ./omarchy-notes ] && [ -x ./omarchy-notes ]; then
    success "CLI wrapper script exists (./omarchy-notes)"
else
    warning "CLI wrapper not found (optional convenience script)"
fi

# 10. Check GUI launcher
echo
echo "10. Checking GUI launcher..."

if [ -f ./omarchy-notes-gui ]; then
    if [ -x ./omarchy-notes-gui ]; then
        success "GUI launcher exists and is executable"
    else
        warning "GUI launcher not executable"
        echo "  Fix with: chmod +x ./omarchy-notes-gui"
    fi
else
    error "GUI launcher not found"
fi

# 11. Check MCP server
echo
echo "11. Checking MCP server..."

if [ -f ./mcp-server/run_server.py ]; then
    if [ -x ./mcp-server/run_server.py ]; then
        success "MCP server script exists and is executable"
    else
        warning "MCP server not executable"
        echo "  Fix with: chmod +x ./mcp-server/run_server.py"
    fi
else
    error "MCP server not found"
fi

# 12. Check audio devices
echo
echo "12. Checking audio devices..."

if command -v pactl &> /dev/null; then
    SOURCES=$(pactl list sources short | wc -l)
    if [ "$SOURCES" -gt 0 ]; then
        success "Found $SOURCES audio sources"

        # Check for monitor device
        if pactl list sources short | grep -i monitor &>/dev/null; then
            success "System audio monitor available"
        else
            warning "No system audio monitor found (dual-source won't work)"
        fi
    else
        warning "No audio sources found"
    fi
else
    warning "pactl not available (can't check audio devices)"
fi

# Summary
echo
echo "=== Verification Summary ==="
echo

if [ ${#MISSING_PACKAGES[@]} -eq 0 ] && [ ${#MISSING_MODULES[@]} -eq 0 ]; then
    echo -e "${GREEN}✓ All required dependencies installed${NC}"
    echo
    echo "Next steps:"
    echo "1. Activate venv: source venv/bin/activate"
    echo "2. Test recording: omarchy-notes record 'test'"
    echo "   Or without activating: ./venv/bin/omarchy-notes record 'test'"
    echo "   Or use wrapper: ./omarchy-notes record 'test'"
    echo "3. Launch GUI: ./omarchy-notes-gui"
    echo "4. See QUICKSTART.md for usage"
else
    echo -e "${YELLOW}⚠ Some dependencies missing${NC}"
    echo
    if [ ${#MISSING_PACKAGES[@]} -gt 0 ]; then
        echo "Install system packages:"
        echo "  sudo pacman -S ${MISSING_PACKAGES[*]}"
        echo
    fi
    if [ ${#MISSING_MODULES[@]} -gt 0 ]; then
        echo "Install Python packages in venv:"
        echo "  source venv/bin/activate"
        echo "  pip install -e ."
        echo "  Or: ./venv/bin/pip install -e ."
        echo
    fi
fi

echo "For detailed installation help, see INSTALL.md"
