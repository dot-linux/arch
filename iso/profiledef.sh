#!/usr/bin/env bash
# shellcheck disable=SC2034
# The profile of the Dot live ISO (archiso). See ADR 0003 (two ISOs) and the
# size notes in README.md next to this file.

iso_name="dot"
iso_label="DOT_$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y%m)"
iso_publisher="Dot"
iso_application="Dot live"
iso_version="$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y.%m.%d)"
install_dir="dot"
bootmodes=('bios.syslinux'
           'uefi.grub')
pacman_conf="pacman.conf"
airootfs_image_type="erofs"
airootfs_image_tool_options=('-zlzma,109' -C 131072 -E 'ztailpacking')
file_permissions=(
  ["/etc/shadow"]="0:0:400"
  ["/etc/sudoers.d/10-live"]="0:0:440"
)
