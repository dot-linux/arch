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

# pacman can only sync the repository once its database exists, so it joins
# pacman.conf after the first package has been added.
enable_repo() {
  grep -q '^\[dot-local\]' /etc/pacman.conf ||
    printf '\n[dot-local]\nSigLevel = Optional TrustAll\nServer = file://%s\n' "$REPO" | sudo tee -a /etc/pacman.conf >/dev/null
}
[[ -e "$REPO/dot-local.db.tar.gz" ]] && enable_repo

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
  built=0
  (cd "$dir" && makepkg -s --noconfirm --needed -f --skippgpcheck) && built=1
  # The sources and the build tree of a package are of no use once it is packaged, and Skia and
  # PDFium are large: on a runner with 14 GB the next package would run out of disk.
  rm -rf "$dir/src" "$dir/pkg"
  if [[ $built == 1 ]]; then
    for f in "$dir"/*.pkg.tar.zst; do
      cp "$f" "$REPO/" && cp "$f" "$OUT/"
      repo-add -q "$REPO/dot-local.db.tar.gz" "$REPO/$(basename "$f")"
    done
    enable_repo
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
  # Release assets must be files, not the symlinks repo-add leaves.
  rm -f "$OUT/dot.db" "$OUT/dot.files"
  cp "$OUT/dot.db.tar.gz" "$OUT/dot.db"; cp "$OUT/dot.files.tar.gz" "$OUT/dot.files"
fi
((${#failed[@]} == 0)) || { echo "Failed: ${failed[*]}"; exit 1; }
