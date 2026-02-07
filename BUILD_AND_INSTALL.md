# Build and Install Instructions

This guide shows how to install Omarchy Notes as a proper system application on Arch Linux.

## Quick Install

```bash
./install.sh
```

This single command will:
1. Check and install system dependencies
2. Build an Arch Linux package
3. Install it system-wide with pacman

## What You Get

After installation, Omarchy Notes is a fully integrated system application:

### Commands Available System-Wide

```bash
# CLI - use from anywhere
omarchy-notes record "Meeting Title"
omarchy-notes list
omarchy-notes search "query"

# GUI - use from anywhere or application menu
omarchy-notes-gui

# MCP Server - for agent integration
omarchy-notes-mcp-server
```

### Desktop Integration

- Application appears in your application menu
- Desktop file: `/usr/share/applications/omarchy-notes.desktop`
- Icon: `/usr/share/pixmaps/omarchy-notes.png`
- Click to launch from GUI menu

### System Integration

- Installed via pacman (Arch package manager)
- All files in standard locations
- Managed like any other system package
- Clean uninstall supported

## Manual Build Process

If you want to build manually:

### 1. Install Dependencies

```bash
sudo pacman -S python python-pip python-gobject gtk4 libadwaita \
               portaudio pipewire pipewire-pulse sqlite ffmpeg \
               python-build python-installer python-wheel python-setuptools
```

### 2. Initialize Git (if needed)

```bash
git init
git add -A
git commit -m "Initial commit"
```

### 3. Build Package

```bash
makepkg -sf
```

This creates `omarchy-notes-*.pkg.tar.zst`

### 4. Install Package

```bash
sudo pacman -U omarchy-notes-*.pkg.tar.zst
```

## Verify Installation

```bash
# Check package is installed
pacman -Qi omarchy-notes

# Check commands are available
which omarchy-notes
which omarchy-notes-gui
which omarchy-notes-mcp-server

# Test CLI
omarchy-notes --help

# Launch GUI
omarchy-notes-gui
```

## Usage After Installation

### CLI

```bash
# Record a meeting
omarchy-notes record "Team Standup"

# List all sessions
omarchy-notes list

# Show specific session
omarchy-notes show 1

# Search across all recordings
omarchy-notes search "authentication"
```

### GUI

```bash
# Launch from terminal
omarchy-notes-gui

# Or find "Omarchy Notes" in your application menu
```

### MCP Integration

Edit `~/.config/claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "omarchy-notes": {
      "command": "omarchy-notes-mcp-server"
    }
  }
}
```

## File Locations

After installation:

```
System files (managed by pacman):
/usr/bin/omarchy-notes              # CLI command
/usr/bin/omarchy-notes-gui          # GUI command
/usr/bin/omarchy-notes-mcp-server   # MCP server
/usr/lib/python3.*/site-packages/omarchy_notes/  # Python package
/usr/share/applications/omarchy-notes.desktop    # Desktop entry
/usr/share/pixmaps/omarchy-notes.png             # Application icon
/usr/share/doc/omarchy-notes/                    # Documentation

User data (your recordings and config):
~/.config/omarchy-notes/config.yaml  # User configuration
~/.local/share/omarchy-notes/        # Database and models
```

## Updating

To update after making changes:

```bash
# Rebuild and reinstall
./install.sh

# Or manually
makepkg -sf
sudo pacman -U omarchy-notes-*.pkg.tar.zst
```

## Uninstalling

### Remove Application Only

```bash
sudo pacman -R omarchy-notes
```

Or use the script:
```bash
./uninstall.sh
```

This removes the application but keeps your data.

### Remove Everything

```bash
# Uninstall package
sudo pacman -R omarchy-notes

# Remove user data
rm -rf ~/.config/omarchy-notes
rm -rf ~/.local/share/omarchy-notes
```

## Troubleshooting

### "ERROR: Cannot find the fakeroot binary"

Install fakeroot:
```bash
sudo pacman -S fakeroot
```

### "ERROR: Cannot find the strip binary"

Install binutils:
```bash
sudo pacman -S binutils
```

### Build fails with "No such file or directory"

Make sure you're in the project directory:
```bash
cd /home/clark/Work/Notes/omarchy-notes
./install.sh
```

### Commands not found after install

Verify installation:
```bash
pacman -Ql omarchy-notes | grep bin
```

### GUI won't launch

Check GTK4 is installed:
```bash
pacman -Qi gtk4 python-gobject
```

Test manually:
```bash
python -c "import gi; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk; print('OK')"
```

## Advantages of This Approach

1. **Proper System Integration**: Installed like any other application
2. **Clean Management**: Use pacman to update/remove
3. **No Virtual Environments**: Uses system Python properly
4. **Desktop Integration**: Appears in application menu
5. **Follows Arch Standards**: Standard package structure
6. **Easy Distribution**: Share the .pkg.tar.zst file

## For Developers

### Modify and Rebuild

```bash
# Make changes to source code
vim src/omarchy_notes/...

# Rebuild and reinstall
makepkg -sf
sudo pacman -U omarchy-notes-*.pkg.tar.zst
```

### Create AUR Package

To publish to AUR:

1. Create AUR repository
2. Update PKGBUILD with proper source URL
3. Generate .SRCINFO: `makepkg --printsrcinfo > .SRCINFO`
4. Push to AUR

## Next Steps

After installation:

1. **Configure**: Edit `~/.config/omarchy-notes/config.yaml`
2. **Test recording**: `omarchy-notes record "test"`
3. **Try GUI**: Launch from application menu
4. **Set up MCP**: Configure Claude Code integration
5. **Read docs**: Check `/usr/share/doc/omarchy-notes/`

Enjoy your installed application!
