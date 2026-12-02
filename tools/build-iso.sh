#!/usr/bin/env bash
# Builds the Dot live ISO from iso/ with mkarchiso (package archiso). Run as root
# on Arch Linux, or in an archlinux container started with --privileged:
#
#   ./tools/build-iso.sh [PROFILE_DIR] [OUT_DIR]     # defaults: iso out/iso
#
# The work directory (several GB) is under /var/tmp and removed afterwards.
set -Eeuo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
profile=$(realpath "${1:-$here/iso}")
out=${2:-$here/out/iso}
[[ $EUID -eq 0 ]] || { echo "run as root" >&2; exit 2; }
command -v mkarchiso >/dev/null || { echo "mkarchiso is missing: pacman -S archiso" >&2; exit 2; }
work=$(mktemp -d /var/tmp/dot-iso.XXXXXX)
trap 'rm -rf "$work"' EXIT
mkdir -p "$out"
mkarchiso -v -w "$work" -o "$out" "$profile"
ls -l "$out"
