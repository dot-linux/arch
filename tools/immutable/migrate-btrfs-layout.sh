#!/usr/bin/env bash
# Moves a Dot system whose root is the btrfs top level into the subvolume layout
# that the immutable system (ADR 0002) builds on:
#
#   @              the system (later read-only)
#   @home @var     user data and state, kept apart so a rollback never touches them
#   @applications  /Applications, the writable home of Mac-style apps
#   @snapshots     /.snapshots
#   swap           unchanged
#   /Volumes       a tmpfs: mount points only
#
# The old tree stays on the top level, untouched, as a way back
# (btrfs subvolume set-default 5 /). Run as root, once, then reboot.
set -Eeuo pipefail

[[ $EUID == 0 ]] || { echo "run as root" >&2; exit 1; }
DEV=$(findmnt -no SOURCE / | sed 's/\[.*//')
[[ $(findmnt -no FSTYPE /) == btrfs ]] || { echo "the root is not btrfs" >&2; exit 1; }
UUID=$(blkid -s UUID -o value "$DEV")
TOP=/mnt/dot-top
mkdir -p "$TOP"
mountpoint -q "$TOP" || mount -o subvolid=5 "$DEV" "$TOP"
trap 'umount "$TOP" 2>/dev/null || true' EXIT
[[ ! -e $TOP/@ ]] || { echo "$TOP/@ exists already; nothing to do" >&2; exit 1; }

echo "== snapshot the running system as @"
btrfs subvolume snapshot "$TOP" "$TOP/@" >/dev/null

echo "== create the data subvolumes"
for sv in @home @var @applications @snapshots; do btrfs subvolume create "$TOP/$sv" >/dev/null; done

echo "== move data (reflink where the files allow it)"
for pair in home:@home var:@var; do
  src=${pair%%:*}; dst=${pair##*:}
  cp -a --reflink=auto "$TOP/@/$src/." "$TOP/$dst/"
  find "$TOP/@/$src" -mindepth 1 -maxdepth 1 -exec rm -rf {} +   # only inside @, the new root
done
# /Applications keeps its mode, owner and ACL on the new subvolume
chown --reference=/Applications "$TOP/@applications"
chmod --reference=/Applications "$TOP/@applications"
getfacl -p /Applications | setfacl --set-file=- "$TOP/@applications" 2>/dev/null || true
cp -a --reflink=auto /Applications/. "$TOP/@applications/" 2>/dev/null || true
find "$TOP/@/Applications" -mindepth 1 -maxdepth 1 -exec rm -rf {} + 2>/dev/null || true

echo "== write fstab into @"
O="compress=zstd:1,ssd,discard=async,space_cache=v2"
cat > "$TOP/@/etc/fstab" <<FSTAB
# Static information about the filesystems. Dot subvolume layout, see ADR 0002.
UUID=$UUID /             btrfs subvol=@,$O 0 0
UUID=$UUID /home         btrfs subvol=@home,$O 0 0
UUID=$UUID /var          btrfs subvol=@var,$O 0 0
UUID=$UUID /Applications btrfs subvol=@applications,$O 0 0
UUID=$UUID /.snapshots   btrfs subvol=@snapshots,$O 0 0
UUID=$UUID /swap         btrfs subvol=swap,noatime 0 0
/swap/swapfile none swap defaults 0 0
tmpfs /Volumes tmpfs mode=1777,nosuid,nodev 0 0
FSTAB
mkdir -p "$TOP/@/.snapshots" "$TOP/@/swap" "$TOP/@/Applications" "$TOP/@/Volumes"

echo "== boot from @ (GRUB and the kernel follow the default subvolume)"
ID=$(btrfs subvolume list "$TOP" | awk '$NF=="@" {print $2}')
btrfs subvolume set-default "$ID" "$TOP"
sync
echo "done; reboot now. Way back: btrfs subvolume set-default 5 / (from a running system, then reboot)."
