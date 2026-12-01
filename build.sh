#!/usr/bin/env bash
# Builds the Dot packages for Arch Linux in dependency order into a local pacman
# repository, so each package builds against the ones before it.
#
#   ./build.sh [--setup] [package...]
#
# --setup prepares a throwaway Arch container (run it as root there): installs the
# tools, creates the build user, then builds as that user. Without package names it
# builds everything in build-order, skipping dot-webkit which is not packaged yet.
set -Eeuo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ "${1:-}" == --setup ]]; then
  shift
  pacman -Syu --noconfirm --needed base-devel git sudo
  id builder >/dev/null 2>&1 || useradd -m builder
  echo 'builder ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/builder
  mkdir -p "$HERE/out"
  chown -R builder: /home/builder "$HERE"
  exec sudo -u builder -H env "PATH=$PATH" bash "$HERE/build.sh" "$@"
fi

# Not under $HOME: pacman downloads as an unprivileged user that cannot enter it.
REPO=${REPO_DIR:-/var/tmp/dot-local}
OUT="$HERE/out"
sudo mkdir -p "$REPO"
sudo chown "$(id -u):$(id -g)" "$REPO"
chmod 755 "$REPO"
mkdir -p "$OUT"

# An empty database first, so pacman can sync a repository that has no packages yet.
if [[ ! -e "$REPO/dot-local.db.tar.gz" ]]; then
  empty="$(mktemp -d)"; bsdtar -czf "$REPO/dot-local.db.tar.gz" -C "$empty" .; rm -rf "$empty"
  ln -sf dot-local.db.tar.gz "$REPO/dot-local.db"
fi
if ! grep -q '^\[dot-local\]' /etc/pacman.conf; then
  printf '\n[dot-local]\nSigLevel = Optional TrustAll\nServer = file://%s\n' "$REPO" | sudo tee -a /etc/pacman.conf >/dev/null
fi

if [[ $# -gt 0 ]]; then
  packages=("$@")
else
  mapfile -t packages < <(grep -v -E '^#|^$' "$HERE/build-order")
fi

failed=()
for p in "${packages[@]}"; do
  echo "::group::$p"
  dir="$HERE/packages/$p"
  [[ -f "$dir/PKGBUILD" ]] || { echo "no PKGBUILD for $p"; failed+=("$p"); echo "::endgroup::"; continue; }
  sudo pacman -Sy --noconfirm >/dev/null
  if (cd "$dir" && makepkg -s --noconfirm --needed -f --skippgpcheck); then
    for f in "$dir"/*.pkg.tar.zst; do
      cp "$f" "$REPO/" && cp "$f" "$OUT/"
      repo-add -q "$REPO/dot-local.db.tar.gz" "$REPO/$(basename "$f")"
    done
  else
    echo "::error::build of $p failed"; failed+=("$p")
    echo "::endgroup::"
    # Later packages need this one; stop at the first failure unless told otherwise.
    [[ "${KEEP_GOING:-0}" == 1 ]] || break
    continue
  fi
  echo "::endgroup::"
done

# The published repository is named dot.
if ls "$OUT"/*.pkg.tar.zst >/dev/null 2>&1; then
  rm -f "$OUT"/dot.db* "$OUT"/dot.files*
  repo-add -q "$OUT/dot.db.tar.gz" "$OUT"/*.pkg.tar.zst
  cp -L "$OUT/dot.db.tar.gz" "$OUT/dot.db"; cp -L "$OUT/dot.files.tar.gz" "$OUT/dot.files"
fi
((${#failed[@]} == 0)) || { echo "Failed: ${failed[*]}"; exit 1; }
