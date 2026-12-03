#!/usr/bin/env python3
"""Generate the PKGBUILDs under packages/ from the table below.

The table follows the Debian packaging of the same project (build and runtime
dependencies), translated to Arch package names. Run from the repository root:
    python3 -I tools/gen-pkgbuilds.py
"""
import os, textwrap

ORG = 'https://github.com/dot-linux'
TOOLKIT_DEPS = ['dot-toolkit']

# name: (repo, description, license, depends, makedepends, extra cmake flags, kind)
# kind: cmake (default) | any (architecture independent) | special
P = {}
def pkg(name, repo, desc, lic, depends, make=(), flags='', kind='cmake', **kw):
    P[name] = dict(repo=repo, desc=desc, lic=lic, depends=list(depends), make=list(make), flags=flags, kind=kind, **kw)

BSD = 'BSD-3-Clause'
GL = ['libglvnd', 'wayland', 'libxkbcommon', 'systemd-libs', 'fontconfig', 'freetype2', 'harfbuzz', 'icu']

pkg('dot-toolkit', 'dot-toolkit', 'Dot UI toolkit: a Wayland client toolkit drawing with Skia on GLES', BSD,
    GL + ['libpng', 'libjpeg-turbo', 'zlib', 'expat', 'libwebp', 'libtiff', 'libheif', 'libjxl'],
    ['cmake', 'clang', 'gn', 'ninja', 'python', 'pkgconf', 'wayland-protocols', 'git'],
    kind='toolkit')
pkg('dot-framework', 'dot-framework', 'Dot system clients and services libraries (audio, network, Bluetooth, power, PDF)', BSD,
    ['dot-toolkit', 'abseil-cpp', 'fontconfig', 'freetype2', 'harfbuzz', 'highway', 'icu', 'libjpeg-turbo', 'lcms2',
     'openjpeg2', 'libpng', 'systemd-libs', 'pipewire', 'zlib', 'bluez', 'gnome-keyring', 'networkmanager',
     'pipewire-pulse', 'upower', 'wireplumber'],
    ['cmake', 'pkgconf', 'git', 'python', 'clang', 'ninja'], kind='framework')
pkg('dot-qt-plugins', 'qt-plugins', 'Qt 6 platform plugins that make Qt applications look right on Dot', BSD,
    ['qt6-base', 'qt6-declarative', 'libheif', 'libjxl', 'librsvg', 'wayland'],
    ['cmake', 'pkgconf', 'wayland-protocols', 'git', 'vulkan-headers'],
    '-DBUILD_TESTING=OFF -DQT_PATHS_EXECUTABLE=/usr/lib/qt6/bin/qtpaths6')
pkg('dot-icon-theme', 'icons', 'The Dot icon theme', 'GPL-3.0-only', [], ['cmake', 'gtk-update-icon-cache', 'git'], kind='any',
    install='icon-theme')
pkg('dot-wallpapers', 'wallpapers', 'Dot wallpapers and account pictures', 'LicenseRef-Unsplash', [], ['cmake', 'git'], kind='any')
pkg('dot-plymouth-theme', 'plymouth-theme', 'Dot boot splash (Plymouth) and boot menu (GRUB) themes', ['GPL-3.0-only', 'GPL-2.0-or-later'],
    ['plymouth'], ['git'], kind='plymouth')
pkg('dot-core', 'dot-core', 'Dot core services: appearance, sessions, policies, screen recording', BSD,
    ['dot-toolkit', 'dot-framework', 'accountsservice', 'acl', 'dot-update', 'polkit', 'gsettings-desktop-schemas', 'wayland',
     'ffmpeg', 'libva', 'libdrm', 'mesa', 'systemd-libs', 'fontconfig', 'icu', 'pipewire'],
    ['cmake', 'pkgconf', 'wayland-protocols', 'git'], '-DBUILD_TESTING=OFF',
    opt=['libva-mesa-driver: hardware video decoding'], tmpfiles='dot-core')
pkg('dot-dm', 'dot-dm', 'Dot display manager: login screen and session start', BSD,
    ['dot-toolkit', 'dot-compositor', 'pam', 'systemd-libs'], ['cmake', 'pkgconf', 'git'], '-DBUILD_TESTING=OFF',
    sysusers='dot-dm', install='dm')
pkg('lzfse', 'lzfse', 'LZFSE compression library and command line tool (Apple, BSD-3-Clause)', BSD, [], ['cmake', 'ninja'], kind='lzfse')
pkg('dot-filemanager', 'filemanager', 'Dot file manager', BSD,
    ['dot-toolkit', 'dot-framework', 'udisks2', 'util-linux', 'fuse3', 'libarchive', 'bzip2', 'icu', 'lzfse', 'xz', 'libmtp',
     'smbclient', 'libssh', 'systemd-libs', 'libzip', 'zlib'],
    ['cmake', 'pkgconf', 'git'], '-DBUILD_TESTING=OFF')
pkg('dot-ghostty-vt', 'dot-ghostty-vt', 'libghostty-vt as a static library for building dot-terminal', 'MIT', [], ['curl'],
    kind='ghostty')
pkg('dot-terminal', 'terminal', 'Dot terminal emulator', 'MIT', ['dot-toolkit', 'pcre2', 'libxkbcommon'],
    ['cmake', 'pkgconf', 'dot-ghostty-vt', 'git'], '-DBUILD_TESTING=OFF')
pkg('xdg-desktop-portal-dot', 'xdg-desktop-portal-dot', 'xdg-desktop-portal backend for Dot', BSD,
    ['xdg-desktop-portal', 'dot-toolkit', 'wayland', 'libdrm', 'mesa', 'pipewire', 'systemd-libs'],
    ['cmake', 'pkgconf', 'wayland-protocols', 'git'], '-DBUILD_TESTING=OFF', opt=['dot-compositor: the screen to share'])
pkg('dot-settings', 'settings', 'Dot settings', BSD,
    ['dot-toolkit', 'dot-framework', 'dot-wallpapers', 'power-profiles-daemon', 'icu', 'libxcrypt', 'expat', 'fontconfig',
     'pipewire', 'systemd-libs', 'libxcursor', 'libxkbcommon'],
    ['cmake', 'pkgconf', 'git'], '-DBUILD_TESTING=OFF')
pkg('dot-system-monitor', 'system-monitor', 'Dot system monitor', BSD, ['dot-toolkit', 'icu'], ['cmake', 'pkgconf', 'git'],
    '-DBUILD_TESTING=OFF')
pkg('dot-disk-utility', 'disk-utility', 'Dot disk utility', BSD,
    ['dot-toolkit', 'btrfs-progs', 'dosfstools', 'e2fsprogs', 'exfatprogs', 'ntfs-3g', 'polkit', 'udisks2', 'xfsprogs'],
    ['cmake', 'git'], '-DBUILD_TESTING=OFF')
pkg('dot-clock', 'clock', 'Dot clock: world clocks, alarms, timer, stopwatch', BSD, ['dot-toolkit', 'tzdata', 'icu', 'pipewire'],
    ['cmake', 'pkgconf', 'git'], '-DBUILD_TESTING=OFF')
pkg('dot-text-editor', 'text-editor', 'Dot text editor', BSD, ['dot-toolkit', 'icu', 'pcre2'], ['cmake', 'pkgconf', 'git'],
    '-DBUILD_TESTING=OFF')
pkg('dot-video-player', 'video-player', 'Dot video player', BSD, ['dot-toolkit', 'icu', 'mpv'], ['cmake', 'pkgconf', 'git'],
    '-DBUILD_TESTING=OFF')
pkg('dot-calendar', 'calendar', 'Dot calendar', BSD, ['dot-toolkit', 'curl', 'libical', 'icu'], ['cmake', 'pkgconf', 'git'],
    '-DBUILD_TESTING=OFF')
pkg('dot-calculator', 'calculator', 'Dot calculator', BSD, ['dot-toolkit'], ['cmake', 'git'], '-DBUILD_TESTING=OFF')
pkg('dot-preview', 'preview', 'Dot image and PDF viewer', BSD, ['dot-toolkit', 'dot-framework', 'libpng'],
    ['cmake', 'gettext', 'pkgconf', 'git'], '-DBUILD_TESTING=OFF')
pkg('dot-compositor', 'dot-compositor', 'Dot Wayland compositor and desktop shell', ['BSD-3-Clause', 'APSL-2.0'],
    ['dot-toolkit', 'dot-framework', 'wayland', 'seatd', 'libdrm', 'mesa', 'libglvnd', 'libxkbcommon', 'libinput',
     'systemd-libs', 'pam', 'pipewire', 'harfbuzz', 'freetype2', 'fontconfig', 'icu', 'libxcb', 'xcb-util', 'xcb-util-wm',
     'xorg-xwayland', 'pipewire'],
    ['cmake', 'pkgconf', 'wayland-protocols', 'git'], '-DBUILD_TESTING=OFF -DDOT_ENABLE_XWAYLAND=ON',
    opt=['appmenu-gtk-module: menus of GTK applications in the menu bar'])
pkg('dot-computer-use', 'dot-computer-use', 'Lets MCP agents see and drive the Dot desktop through the compositor', BSD,
    ['dot-compositor'], ['cargo', 'git'], kind='cargo')
pkg('dot-installer', 'dot-installer', 'Dot installer', BSD,
    ['dot-toolkit', 'dot-install', 'polkit', 'util-linux'], ['cmake', 'pkgconf', 'git'], '-DBUILD_TESTING=OFF')

pkg('dot-immutable', None, 'Read-only system for Dot: dot-lock, dot-unlock, snapshots and a pacman wrapper that opens and closes it', BSD,
    ['btrfs-progs', 'util-linux', 'pacman', 'polkit'], [], kind='immutable')

pkg('dot-update', None, 'Update tool of Dot: lists and installs updates and software for the desktop (replaces PackageKit)', BSD,
    ['pacman', 'pacman-contrib', 'polkit'], [], kind='update')

pkg('dot-install', None, 'Installs Dot on a disk or into an image: GPT, btrfs subvolumes of ADR 0002, GRUB for BIOS and UEFI, the Dot desktop', BSD,
    ['arch-install-scripts', 'btrfs-progs', 'dosfstools', 'gptfdisk', 'util-linux', 'grub', 'pacman', 'coreutils'], [], kind='install')

pkg('dot-branding', None, 'Makes the system call itself Dot: os-release and /etc/issue', BSD, ['filesystem'], [], kind='branding')
pkg('dot-fastfetch', None, 'fastfetch with the Dot logo and a Dot configuration', BSD, ['fastfetch'], [], kind='fastfetch')

# The Dot Store (ADR 0010): a system application, updated in Settings like the rest; its
# code lives with the store in the dot-linux-apps organization.
pkg('dot-store', 'store-app', 'Dot Store: applications chosen by Dot, installed and updated one at a time', BSD,
    ['dot-toolkit', 'dot-framework', 'dot-update', 'curl'], ['cmake', 'git'], '-DBUILD_TESTING=OFF',
    org='https://github.com/dot-linux-apps')

DESKTOP = ['dot-calculator', 'dot-calendar', 'dot-clock', 'dot-compositor', 'dot-core', 'dot-disk-utility', 'dot-dm',
           'dot-filemanager', 'dot-framework', 'dot-icon-theme', 'dot-plymouth-theme', 'dot-preview', 'dot-qt-plugins',
           'dot-settings', 'dot-system-monitor', 'dot-terminal', 'dot-text-editor', 'dot-toolkit', 'dot-video-player',
           'dot-wallpapers', 'dot-update', 'dot-store', 'xdg-desktop-portal-dot', 'sound-theme-freedesktop',
           # Debian recommends these; the design font is Inter (56-dot-sans.conf), with Noto for the rest.
           'inter-font', 'noto-fonts', 'noto-fonts-cjk', 'noto-fonts-emoji', 'dot-branding', 'dot-fastfetch']
pkg('dot-desktop', None, 'The Dot desktop: installs every Dot component', BSD, DESKTOP, [], kind='meta',
    opt=['dot-computer-use: agent control of the desktop', 'firefox: web browser',
         'dot-immutable: read-only system with dot-lock and dot-unlock (needs the btrfs layout of ADR 0002)'])

def ver(repo):
    return {'dot-toolkit':'1.0','dot-framework':'1.0','dot-ghostty-vt':'1.0.1'}.get(repo, '1.0')

HEAD = '# Maintainer: Dot\n'

def arr(name, items):
    items = list(dict.fromkeys(items))
    return f"{name}=({' '.join(chr(39) + i + chr(39) for i in items)})\n" if items else ''

def common(name, d, arch='(x86_64 aarch64)'):
    repo = d['repo']; lic = d['lic'] if isinstance(d['lic'], list) else [d['lic']]
    s = HEAD
    s += f"pkgname={name}\npkgver={ver(repo)}\npkgrel=1\npkgdesc='{d['desc']}'\narch={arch}\n"
    s += f"url='{d.get('org', ORG)}/{repo}'\nlicense=({' '.join(chr(39)+l+chr(39) for l in lic)})\n"
    make = d['make'] + (['ninja'] if 'cmake' in d['make'] else [])
    s += arr('depends', d['depends']) + arr('makedepends', make)
    if d.get('opt'): s += arr('optdepends', d['opt'])
    s += "options=('!debug')\n"
    return s

VCS_SRC = lambda repo, org=ORG: f"source=(\"git+{org}/{repo}.git#branch=main\")\nsha256sums=('SKIP')\n"
PKGVER = lambda repo, base: f'''
pkgver() {{
  cd {repo}
  printf '{base}.r%s.g%s' "$(git rev-list --count HEAD)" "$(git rev-parse --short HEAD)"
}}
'''
LICENSE_INSTALL = lambda repo: f'  install -Dm644 {repo}/LICENSE -t "$pkgdir/usr/share/licenses/$pkgname/"\n'

def cmake_build(repo, flags, pre='', src=None):
    return f'''
build() {{
{pre}  cmake -S {repo} -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr \\
    -DCMAKE_INSTALL_LIBDIR=lib -DCMAKE_INSTALL_LIBEXECDIR=lib {flags}
  cmake --build build
}}

package() {{
  DESTDIR="$pkgdir" cmake --install build
{LICENSE_INSTALL(repo)}}}
'''

def gen(name, d):
    repo = d['repo']; kind = d['kind']; out = os.path.join('packages', name); os.makedirs(out, exist_ok=True)
    extra_files = {}
    if kind == 'meta':
        s = HEAD + f"pkgname={name}\npkgver=1.0\npkgrel=1\npkgdesc='{d['desc']}'\narch=(any)\nurl='{ORG}/dot'\nlicense=('{BSD}')\n"
        s += arr('depends', d['depends']) + arr('optdepends', d['opt'])
        s += "source=(dot-nouveau-atomic.conf)\nsha256sums=('SKIP')\n\npackage() {\n"
        s += "  install -Dm644 dot-nouveau-atomic.conf \"$pkgdir/etc/modprobe.d/dot-nouveau-atomic.conf\"\n}\n"
        extra_files['dot-nouveau-atomic.conf'] = open('files/dot-nouveau-atomic.conf').read()
    elif kind == 'any' and name == 'dot-wallpapers':
        s = common(name, d, '(any)') + VCS_SRC(repo) + PKGVER(repo, '1.0') + cmake_build(repo, '')
    elif kind == 'any':
        s = common(name, d, '(any)') + f"install={name}.install\n" + VCS_SRC(repo) + PKGVER(repo, '1.0') + cmake_build(repo, '')
        extra_files[f'{name}.install'] = '''post_install() {
  gtk-update-icon-cache -q -t -f usr/share/icons/Dot 2>/dev/null || true
}
post_upgrade() { post_install; }
'''
    elif kind == 'plymouth':
        s = common(name, d, '(any)') + f"install={name}.install\n" + VCS_SRC(repo) + PKGVER(repo, '1.0')
        s += f'''
package() {{
  cd {repo}
  install -d "$pkgdir/usr/share/plymouth/themes" "$pkgdir/usr/share/grub/themes"
  cp -a dot-logo dot-text "$pkgdir/usr/share/plymouth/themes/"
  cp -a grub/dot "$pkgdir/usr/share/grub/themes/"
  install -Dm644 LICENSE -t "$pkgdir/usr/share/licenses/$pkgname/" 2>/dev/null || true
}}
'''
        extra_files[f'{name}.install'] = '''post_install() {
  # Make the Dot splash the default unless the administrator chose another.
  if ! grep -q '^Theme=' /etc/plymouth/plymouthd.conf 2>/dev/null; then
    plymouth-set-default-theme dot-logo 2>/dev/null || true
  fi
  echo "==> Add the plymouth hook to HOOKS in /etc/mkinitcpio.conf and rebuild the initramfs to see the splash."
}
'''
    elif kind == 'toolkit':
        s = common(name, d) + VCS_SRC(repo) + PKGVER(repo, '1.0')
        s += cmake_build(repo, '-DBUILD_TESTING=OFF', pre=f'''  # Skia is fetched at its pinned revision; the build uses the system GN.
''')
        s = s.replace('\nbuild() {', f'''
prepare() {{
  cd {repo}
  scripts/fetch-skia.sh
  ln -sf /usr/bin/gn third_party/skia/bin/gn
}}

build() {{''', 1)
        s += ''
    elif kind == 'framework':
        s = common(name, d) + VCS_SRC(repo) + PKGVER(repo, '1.0')
        s += cmake_build(repo, '-DBUILD_TESTING=OFF')
        s = s.replace('\nbuild() {', f'''
prepare() {{
  cd {repo}
  scripts/fetch-pdfium.sh
}}

build() {{''', 1)
    elif kind == 'immutable':
        names = ['dot-readonly', 'dot-readonly.service', 'dot-snapshot', 'dot-pacman', '00-dot-snapshot.hook', '90-dot-grub.hook', '41_dot_snapshots', 'org.dot.readonly.policy']
        s = HEAD + f"pkgname={name}\npkgver=1.0\npkgrel=1\npkgdesc='{d['desc']}'\narch=(any)\nurl='{ORG}/arch'\nlicense=('{BSD}')\n"
        s += arr('depends', d['depends']) + "options=('!debug')\n"
        s += f"source=({' '.join(names)})\nsha256sums=({' '.join(chr(39) + 'SKIP' + chr(39) for _ in names)})\n"
        s += '''
package() {
  install -Dm755 dot-readonly dot-snapshot -t "$pkgdir/usr/bin"
  install -Dm644 dot-readonly.service -t "$pkgdir/usr/lib/systemd/system"
  printf '#!/bin/sh\\nexec /usr/bin/dot-readonly disable "$@"\\n' > "$pkgdir/usr/bin/dot-unlock"
  printf '#!/bin/sh\\nexec /usr/bin/dot-readonly enable "$@"\\n' > "$pkgdir/usr/bin/dot-lock"
  chmod 755 "$pkgdir/usr/bin/dot-unlock" "$pkgdir/usr/bin/dot-lock"
  install -Dm755 dot-pacman "$pkgdir/usr/local/bin/pacman"
  install -Dm644 00-dot-snapshot.hook 90-dot-grub.hook -t "$pkgdir/usr/share/libalpm/hooks"
  install -Dm755 41_dot_snapshots -t "$pkgdir/etc/grub.d"
  install -Dm644 org.dot.readonly.policy -t "$pkgdir/usr/share/polkit-1/actions"
}
'''
        for n in names: extra_files[n] = open('files/immutable/' + n).read()
    elif kind == 'update':
        names = ['dot-update', 'org.dot.update.policy', '95-dot-store.hook']
        s = HEAD + f"pkgname={name}\npkgver=1.0\npkgrel=1\npkgdesc='{d['desc']}'\narch=(any)\nurl='{ORG}/arch'\nlicense=('{BSD}')\n"
        s += arr('depends', d['depends']) + "options=('!debug')\n"
        s += f"source=({' '.join(names)})\nsha256sums=({' '.join(chr(39) + 'SKIP' + chr(39) for _ in names)})\n"
        s += '''
package() {
  install -Dm755 dot-update -t "$pkgdir/usr/bin"
  install -Dm644 org.dot.update.policy -t "$pkgdir/usr/share/polkit-1/actions"
  install -Dm644 95-dot-store.hook -t "$pkgdir/usr/share/libalpm/hooks"
}
'''
        for n in names: extra_files[n] = open('files/update/' + n).read()
    elif kind == 'install':
        names = ['dot-install']
        s = HEAD + f"pkgname={name}\npkgver=1.0\npkgrel=1\npkgdesc='{d['desc']}'\narch=(any)\nurl='{ORG}/arch'\nlicense=('{BSD}')\n"
        s += arr('depends', d['depends']) + "options=('!debug')\n"
        s += f"source=({' '.join(names)})\nsha256sums=({' '.join(chr(39) + 'SKIP' + chr(39) for _ in names)})\n"
        s += '''
package() {
  install -Dm755 dot-install -t "$pkgdir/usr/bin"
}
'''
        for n in names: extra_files[n] = open('files/install/' + n).read()
    elif kind == 'branding':
        names = ['os-release', 'dot-branding', '10-dot-branding.hook']
        s = HEAD + f"pkgname={name}\npkgver=1.0\npkgrel=1\npkgdesc='{d['desc']}'\narch=(any)\nurl='{ORG}/arch'\nlicense=('{BSD}')\n"
        s += arr('depends', d['depends']) + "options=('!debug')\n"
        s += f"source=({' '.join(names)})\nsha256sums=({' '.join(chr(39) + 'SKIP' + chr(39) for _ in names)})\n"
        s += '''
package() {
  install -Dm644 os-release "$pkgdir/usr/share/dot/os-release"
  install -Dm755 dot-branding "$pkgdir/usr/bin/dot-branding"
  install -Dm644 10-dot-branding.hook -t "$pkgdir/usr/share/libalpm/hooks"
}
'''
        for n in names: extra_files[n] = open('files/branding/' + n).read()
    elif kind == 'fastfetch':
        names = ['config.jsonc', 'logo.txt']
        s = HEAD + f"pkgname={name}\npkgver=1.0\npkgrel=1\npkgdesc='{d['desc']}'\narch=(any)\nurl='{ORG}/arch'\nlicense=('{BSD}')\n"
        s += arr('depends', d['depends']) + "options=('!debug')\n"
        s += f"source=({' '.join(names)})\nsha256sums=({' '.join(chr(39) + 'SKIP' + chr(39) for _ in names)})\n"
        s += '''
package() {
  # fastfetch reads /etc/xdg/fastfetch/config.jsonc when the user has no configuration of their own.
  install -Dm644 config.jsonc "$pkgdir/etc/xdg/fastfetch/config.jsonc"
  install -Dm644 logo.txt "$pkgdir/usr/share/dot/fastfetch/logo.txt"
}
'''
        for n in names: extra_files[n] = open('files/fastfetch/' + n).read()
    elif kind == 'lzfse':
        s = HEAD + '''pkgname=lzfse
pkgver=1.0
pkgrel=1
pkgdesc='LZFSE compression library and command line tool'
arch=(x86_64 aarch64)
url='https://github.com/lzfse/lzfse'
license=('BSD-3-Clause')
makedepends=('cmake' 'ninja')
source=("lzfse-$pkgver.tar.gz::https://github.com/lzfse/lzfse/archive/refs/tags/lzfse-$pkgver.tar.gz")
sha256sums=('cf85f373f09e9177c0b21dbfbb427efaedc02d035d2aade65eb58a3cbf9ad267')

build() {
  cmake -S "lzfse-lzfse-$pkgver" -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr \\
    -DCMAKE_INSTALL_LIBDIR=lib -DCMAKE_POLICY_VERSION_MINIMUM=3.5
  cmake --build build
}

package() {
  DESTDIR="$pkgdir" cmake --install build
  install -Dm644 "lzfse-lzfse-$pkgver/LICENSE" -t "$pkgdir/usr/share/licenses/$pkgname/"
}
'''
    elif kind == 'ghostty':
        s = HEAD + f'''pkgname={name}
pkgver=1.0.1
pkgrel=1
pkgdesc='{d['desc']}'
arch=(x86_64 aarch64)
url='https://github.com/ghostty-org/ghostty'
license=('MIT')
makedepends=()
source_x86_64=("zig-x86_64-linux-0.17.1.tar.xz::https://ziglang.org/download/0.17.1/zig-x86_64-linux-0.17.1.tar.xz")
source_aarch64=("zig-aarch64-linux-0.17.1.tar.xz::https://ziglang.org/download/0.17.1/zig-aarch64-linux-0.17.1.tar.xz")
sha256sums_x86_64=('3581863e3cbcfd0fce0efc682ce7e9e93da96668a977791d356a26d2a7e9b17a')
sha256sums_aarch64=('a1546d5646eb184437918d6635ca6b762a0e889eac09cef720ee7a1ed3fe7795')
source=("libghostty-vt-$pkgver.tar.gz::https://release.files.ghostty.org/libghostty-vt/$pkgver/libghostty-vt-$pkgver.tar.gz"
        "libghostty-vt-$pkgver-deps.tar.gz::https://release.files.ghostty.org/libghostty-vt/$pkgver/libghostty-vt-$pkgver-deps.tar.gz"
        dot-ghostty-vt.pc.in)
sha256sums=('333dfce97641ef9b536bb9e08907ad86abaaada50e8f7417b70d9284adef37aa'
            '91a4e10960a52bf5bf4b15aa2a2cddaff8a89d6cd903d3055bda4fd17de3356d'
            'SKIP')
noextract=("libghostty-vt-$pkgver-deps.tar.gz")
options=(!strip !debug staticlibs)

prepare() {{
  mkdir -p zigdeps
  tar -xzf "libghostty-vt-$pkgver-deps.tar.gz" -C zigdeps --strip-components=1
}}

build() {{
  export PATH="$srcdir/zig-$CARCH-linux-0.17.1:$PATH"
  export ZIG_GLOBAL_CACHE_DIR="$srcdir/zig-cache"
  cd "libghostty-vt-$pkgver"
  zig build --system "$srcdir/zigdeps" -Dcpu=baseline -Doptimize=ReleaseFast \\
    --prefix "$srcdir/stage/usr" --prefix-lib-dir lib/dot-ghostty-vt --prefix-include-dir include/dot-ghostty-vt
}}

package() {{
  # Names and paths of its own, so a distribution's libghostty-vt can be installed beside it.
  install -Dm644 "$srcdir/stage/usr/lib/dot-ghostty-vt/libghostty-vt.a" -t "$pkgdir/usr/lib/dot-ghostty-vt/"
  install -d "$pkgdir/usr/include/dot-ghostty-vt"
  cp -a "$srcdir/stage/usr/include/dot-ghostty-vt/ghostty" "$pkgdir/usr/include/dot-ghostty-vt/"
  install -d "$pkgdir/usr/lib/pkgconfig"
  sed -e 's|@LIBDIR@|/usr/lib/dot-ghostty-vt|' -e 's|@INCLUDEDIR@|/usr/include/dot-ghostty-vt|' \\
      -e "s|@VERSION@|$pkgver|" "$srcdir/dot-ghostty-vt.pc.in" > "$pkgdir/usr/lib/pkgconfig/dot-ghostty-vt.pc"
  install -Dm644 "libghostty-vt-$pkgver/LICENSE" -t "$pkgdir/usr/share/licenses/$pkgname/" 2>/dev/null || true
}}
'''
        extra_files['dot-ghostty-vt.pc.in'] = open('files/dot-ghostty-vt.pc.in').read()
    elif kind == 'cargo':
        s = common(name, d) + VCS_SRC(repo) + PKGVER(repo, '1.0')
        s += f'''
prepare() {{
  cd {repo}
  # The project's cargo config points at Debian's packaged crates; use crates.io.
  rm -rf .cargo
  cargo fetch --target "$(rustc -vV | sed -n 's/host: //p')"
}}

build() {{
  cd {repo}
  cargo build --release
}}

package() {{
  # The compositor only trusts the server at this path.
  install -Dm755 {repo}/target/release/dot-computer-use "$pkgdir/usr/bin/dot-computer-use"
{LICENSE_INSTALL(repo)}}}
'''
    else:
        s = common(name, d) + VCS_SRC(repo, d.get('org', ORG)) + PKGVER(repo, '1.0') + cmake_build(repo, d['flags'])
    # install scripts, sysusers, tmpfiles
    if d.get('sysusers'):
        extra_files[f'{name}.sysusers'] = 'u dot-greeter - "Dot login screen" /var/lib/dot-greeter\n'
        s = s.replace("source=(", f"source=({name}.sysusers {name}.tmpfiles ", 1).replace("sha256sums=('SKIP')", "sha256sums=('SKIP' 'SKIP' 'SKIP')", 1)
        extra_files[f'{name}.tmpfiles'] = 'd /var/lib/dot-dm 0755 root root -\n'
        s = s.replace('package() {', f'package() {{\n  install -Dm644 "$srcdir/{name}.sysusers" "$pkgdir/usr/lib/sysusers.d/{name}.conf"\n  install -Dm644 "$srcdir/{name}.tmpfiles" "$pkgdir/usr/lib/tmpfiles.d/{name}.conf"', 1)
        s = s.replace('install=dm.install', '')
        # Arch has no common-* stacks; the upstream PAM files are replaced by ones of our own.
        extra_files['dot-dm.pam'] = open('files/dot-dm.pam').read()
        extra_files['dot-dm-greeter.pam'] = open('files/dot-dm-greeter.pam').read()
        s = s.replace("source=(dot-dm.sysusers dot-dm.tmpfiles ", "source=(dot-dm.sysusers dot-dm.tmpfiles dot-dm.pam dot-dm-greeter.pam ", 1)
        s = s.replace("sha256sums=('SKIP' 'SKIP' 'SKIP')", "sha256sums=('SKIP' 'SKIP' 'SKIP' 'SKIP' 'SKIP')", 1)
        s = s.replace('  install -Dm644 dot-dm/LICENSE', '  install -Dm644 "$srcdir/dot-dm.pam" "$pkgdir/etc/pam.d/dot-dm"\n  install -Dm644 "$srcdir/dot-dm-greeter.pam" "$pkgdir/etc/pam.d/dot-dm-greeter"\n  install -Dm644 dot-dm/LICENSE', 1)
        s += ''
    if d.get('tmpfiles') == 'dot-core':
        extra_files['dot-core.tmpfiles'] = ('d /Applications 2775 root wheel -\n'
                                            'a+ /Applications - - - - g:wheel:rwx,d:g:wheel:rwx\n'
                                            'd /Volumes 1777 root root -\n')
        s = s.replace("source=(", "source=(dot-core.tmpfiles ", 1).replace("sha256sums=('SKIP')", "sha256sums=('SKIP' 'SKIP')", 1)
        # The system ships /Applications and /Volumes as empty mount points: on an immutable root they cannot be
        # created at boot. /Applications is a writable subvolume, /Volumes a tmpfs (ADR 0002); tmpfiles only sets
        # their mode and ACL.
        s = s.replace('package() {', 'package() {\n  install -Dm644 "$srcdir/dot-core.tmpfiles" "$pkgdir/usr/lib/tmpfiles.d/dot-core.conf"\n  install -dm2775 "$pkgdir/Applications"\n  install -dm1777 "$pkgdir/Volumes"', 1)
    if kind in ('meta', 'immutable', 'update', 'install', 'branding', 'fastfetch'):
        # Made of files of this repository, with nothing upstream to count: the number of
        # commits keeps the version rising, so that pacman sees a change as an update.
        s += '''
pkgver() {
  printf '1.0.r%s' "$(git -C "$startdir" rev-list --count HEAD)"
}
'''
    with open(os.path.join(out, 'PKGBUILD'), 'w') as f: f.write(s)
    for fn, text in extra_files.items():
        with open(os.path.join(out, fn), 'w') as f: f.write(text)

for n, d in P.items(): gen(n, d)

# build order: depth first over depends and makedepends that are Dot packages
order = []
def visit(n, seen=()):
    if n in order or n not in P: return
    for x in P[n]['depends'] + P[n]['make']: visit(x)
    order.append(n)
for n in P:
    if not P[n].get("skip"): visit(n)
open('build-order', 'w').write('# Packages in the order they can be built (dependencies first).\n' + '\n'.join(order) + '\n')
print(len(P), 'packages; order:', ' '.join(order))
