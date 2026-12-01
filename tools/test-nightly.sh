#!/usr/bin/env bash
# Proves that the published `nightly` repository installs on a clean Arch Linux
# (run as root in a fresh container or VM; it changes the system it runs on):
#
#   ./tools/test-nightly.sh [package]      # default package: dot-desktop
#
# It adds the repository, installs the package with its dependencies, then checks
# that no ELF file of a Dot package has a missing library and that the session
# and login manager files are in place. Exit status is 0 only when all pass.
set -Eeuo pipefail

PKG=${1:-dot-desktop}
REPO_URL=${DOT_REPO_URL:-https://github.com/dot-linux/arch/releases/download/nightly}

[[ $EUID -eq 0 ]] || { echo "run as root" >&2; exit 2; }

if ! grep -q '^\[dot\]' /etc/pacman.conf; then
  printf '\n[dot]\nSigLevel = Optional TrustAll\nServer = %s\n' "$REPO_URL" >> /etc/pacman.conf
fi

# pacman 7 downloads inside a Landlock sandbox; a container whose kernel lacks it
# (an unprivileged LXC, for one) cannot synchronise at all. Only the sandbox of the
# download process is turned off, and only when the kernel cannot provide it.
if ! grep -qw landlock /sys/kernel/security/lsm 2>/dev/null && ! grep -q '^DisableSandbox' /etc/pacman.conf; then
  echo "Landlock is not available here: pacman runs with DisableSandbox"
  sed -i '/^\[options\]/a DisableSandbox' /etc/pacman.conf
fi

# A container template ships without a keyring.
if [[ ! -s /etc/pacman.d/gnupg/pubring.gpg ]]; then
  echo "== initialise the pacman keyring"
  pacman-key --init
  pacman-key --populate archlinux
fi

echo "== install $PKG"
pacman -Syu --noconfirm
pacman -S --noconfirm --needed "$PKG"

echo "== check libraries"
# Everything the Dot repository provides, whatever its name.
mapfile -t dot_pkgs < <(pacman -Sql dot)
mapfile -t files < <(pacman -Qlq "${dot_pkgs[@]}" 2>/dev/null | grep -E '^/usr/(bin|lib|libexec)/' | grep -v '/$' || true)
checked=0; broken=0
for f in "${files[@]}"; do
  [[ -f $f ]] && file -L "$f" | grep -q ELF || continue
  checked=$((checked + 1))
  if missing=$(ldd "$f" 2>&1 | grep 'not found'); then
    echo "MISSING in $f:"; echo "$missing"; broken=$((broken + 1))
  fi
done
echo "ELF files checked: $checked, with missing libraries: $broken"

echo "== check files"
failed=0
for f in /usr/share/wayland-sessions/dot-wayland.desktop /usr/bin/dot-compositor /usr/bin/dot-session; do
  [[ -e $f ]] && echo "ok   $f" || { echo "FAIL $f"; failed=1; }
done
systemctl cat dot-dm.service >/dev/null 2>&1 && echo "ok   dot-dm.service" || { echo "FAIL dot-dm.service"; failed=1; }

[[ $checked -gt 0 && $broken -eq 0 && $failed -eq 0 ]] && echo "PASS" || { echo "FAILED"; exit 1; }
