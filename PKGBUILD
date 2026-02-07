# Maintainer: Omarchy Notes
pkgname=omarchy-notes
pkgver=0.1.0
pkgrel=1
pkgdesc="Local AI note-taking application with real-time transcription"
arch=('any')
url="https://github.com/omarchy/omarchy-notes"
license=('MIT')
depends=(
    'python>=3.10'
    'python-gobject'
    'python-pyaudio'
    'python-numpy'
    'python-pyaml'
    'python-pydantic'
    'python-click'
    'python-loguru'
    'gtk4'
    'libadwaita'
    'portaudio'
    'pipewire'
    'pipewire-pulse'
    'sqlite'
    'ffmpeg'
)
optdepends=(
    'python-faster-whisper: for transcription support'
    'python-llama-cpp: for note generation support'
)
makedepends=('python-build' 'python-installer' 'python-wheel' 'python-setuptools')

build() {
    cd "$startdir"
    python -m build --wheel --no-isolation
}

package() {
    cd "$startdir"

    # Install Python package
    python -m installer --destdir="$pkgdir" dist/*.whl

    # Install missing dependencies not in Arch repos via pip
    PIP_CONFIG_FILE=/dev/null pip install --isolated \
        --root="$pkgdir" --prefix=/usr --no-deps --ignore-installed \
        pydantic-settings rich aiosqlite

    # Install desktop file
    install -Dm644 packaging/omarchy-notes.desktop \
        "$pkgdir/usr/share/applications/omarchy-notes.desktop"

    # Install icon
    install -Dm644 packaging/omarchy-notes.png \
        "$pkgdir/usr/share/pixmaps/omarchy-notes.png"

    # Install default config
    install -Dm644 config/default.yaml \
        "$pkgdir/usr/share/omarchy-notes/config.yaml"

    # Install documentation
    install -Dm644 README.md \
        "$pkgdir/usr/share/doc/$pkgname/README.md"
    install -Dm644 QUICKSTART.md \
        "$pkgdir/usr/share/doc/$pkgname/QUICKSTART.md"
    install -Dm644 USAGE.md \
        "$pkgdir/usr/share/doc/$pkgname/USAGE.md"
    install -Dm644 BUILD_AND_INSTALL.md \
        "$pkgdir/usr/share/doc/$pkgname/BUILD_AND_INSTALL.md"
}
