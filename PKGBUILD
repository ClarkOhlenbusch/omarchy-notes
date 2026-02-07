# Maintainer: Omarchy Notes
pkgname=omarchy-notes
pkgver=0.1.0
pkgrel=1
pkgdesc="Local AI note-taking application with real-time transcription"
arch=('x86_64')
url="https://github.com/omarchy/omarchy-notes"
license=('MIT')
depends=(
    'python>=3.10'
    'python-pip'
    'python-gobject'
    'gtk4'
    'libadwaita'
    'portaudio'
    'pipewire'
    'pipewire-pulse'
    'sqlite'
    'ffmpeg'
)
makedepends=('python-build' 'python-installer' 'python-wheel' 'python-setuptools')
source=("$pkgname::git+file://$(pwd)")
md5sums=('SKIP')

pkgver() {
    cd "$srcdir/$pkgname"
    echo "0.1.0.r$(git rev-list --count HEAD).$(git rev-parse --short HEAD)"
}

build() {
    cd "$srcdir/$pkgname"
    python -m build --wheel --no-isolation
}

package() {
    cd "$srcdir/$pkgname"

    # Install Python package
    python -m installer --destdir="$pkgdir" dist/*.whl

    # Install desktop file
    install -Dm644 "$srcdir/$pkgname/packaging/omarchy-notes.desktop" \
        "$pkgdir/usr/share/applications/omarchy-notes.desktop"

    # Install icon
    install -Dm644 "$srcdir/$pkgname/packaging/omarchy-notes.png" \
        "$pkgdir/usr/share/pixmaps/omarchy-notes.png"

    # Install MCP server script
    install -Dm755 "$srcdir/$pkgname/packaging/omarchy-notes-mcp-server" \
        "$pkgdir/usr/bin/omarchy-notes-mcp-server"

    # Install default config
    install -Dm644 "$srcdir/$pkgname/config/default.yaml" \
        "$pkgdir/usr/share/omarchy-notes/config.yaml"

    # Install documentation
    install -Dm644 "$srcdir/$pkgname/README.md" \
        "$pkgdir/usr/share/doc/$pkgname/README.md"
    install -Dm644 "$srcdir/$pkgname/QUICKSTART.md" \
        "$pkgdir/usr/share/doc/$pkgname/QUICKSTART.md"
    install -Dm644 "$srcdir/$pkgname/USAGE.md" \
        "$pkgdir/usr/share/doc/$pkgname/USAGE.md"
}
