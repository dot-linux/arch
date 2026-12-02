# Dot live ISO (archiso profile)

The profile of the live ISO, built with `mkarchiso` (package `archiso`):

```
sudo ./tools/build-iso.sh            # iso/ -> out/iso/dot-<date>-x86_64.iso
```

Run it as root on Arch Linux, or in an `archlinux` container started with
`--privileged`. It needs the network (the `[dot]` repository is the `nightly`
release) and about 8 GB of free space in `/var/tmp`.

What is in it: `base`, `linux`, `linux-firmware`, what `dot-install` needs
(`arch-install-scripts`, `btrfs-progs`, `grub`, ...) and the desktop
(`dot-desktop`, `dot-install`, `dot-update`). BIOS (syslinux) and UEFI (GRUB)
boot. NetworkManager is enabled. **Not done yet:** the graphical session does not
start by itself (no autologin, `dot-dm` is not enabled), and the graphical
installer (`dot-installer`) does not drive `dot-install` yet.

## Keeping it small

The ISO is read once into a squashfs-like image, so what a live session never
reads is left out:

| What | How | Effect |
|---|---|---|
| `usr/share/doc`, `man`, `info`, `gtk-doc` | `NoExtract` in `pacman.conf` | man pages are not on the live system (`--help` is) |
| `usr/share/locale` | `NoExtract`, except `en*`, `id*` and every `dot-*.mo` | Dot keeps all of its own translations; other packages only English and Indonesian |
| fonts | `NoExtract` of the CJK Serif, the four lightest CJK Sans weights (Black, DemiLight, Light, Thin) and the 102 historical or rare Noto script families | 178 MiB smaller image; Latin, every living script, the Mono, Math and Symbols fonts and the emoji stay |
| initramfs | one image, `zstd -19`, the hooks `base udev modconf archiso block filesystems` | no fallback copy |
| root image | EROFS, LZMA level 109, 128 KiB clusters (`-zlzma,109 -C 131072`) | 125 MiB smaller than the same image with default clusters (see the measurements) |

Licences (`usr/share/licenses`) stay in. The policy is for the **live system**.
If the installed system is later a copy of this image (ADR 0003), it would have
no man pages, only these locales and the trimmed fonts, so that has to be decided for the
installed system on its own.

### Measured (2026-12-02, `archiso` 92, same package set, built on the test VM)

| | Baseline (archiso defaults) | Cheap steps | + 128 KiB clusters | + fonts | + no NVIDIA firmware (this profile) |
|---|---|---|---|---|---|
| ISO | 1654 MiB | 1542 MiB | 1417 MiB | 1239 MiB | **1135 MiB** (-31%) |
| root image (`airootfs.erofs`) | 1558 MiB | 1449 MiB | 1324 MiB | 1146 MiB | 1042 MiB |
| firmware in the image | 453 MiB | 453 MiB | 453 MiB | 453 MiB | 348 MiB |
| fonts in the image | 308 MiB | 308 MiB | 308 MiB | 85 MiB | 85 MiB |
| build time of the ISO | ~4 min | ~4 min | ~5 min | ~5.5 min | ~5.5 min |

Where the saving came from: leaving out `doc`, `man`, `info` and most locales about
108 MiB; smaller EROFS clusters 125 MiB; the fonts 178 MiB (almost all of it the CJK
Serif and the light CJK Sans weights; the rare Noto scripts together are small, about
28 MiB before compression); the NVIDIA firmware (`linux-firmware-nvidia`) 104 MiB; the initramfs 2.4 MiB (the
baseline profile already has one image and few hooks). This is far less than the "400 MB" estimate of the cheap
steps, which was for the installed size before compression.

What the font rules cost, honestly: text that asks for a CJK serif face falls back
to the CJK Sans; the light CJK weights fall back to the nearest of Regular, Medium
and Bold; text in a historical script (cuneiform, hieroglyphs, runes, ...) shows
empty boxes in the live session. The installed system is made from the full Arch
font packages and has all of them.

Compression variants tried on the same tree (EROFS, `mkfs.erofs` 1.9.4):

| Variant | Root image | Time |
|---|---|---|
| `-zlzma,109 -E ztailpacking` (the first build) | 1449 MiB | 173 s |
| `-zlzma,109 -C 131072 -E ztailpacking` (**used**) | 1324 MiB | 571 s with two other jobs running, ~4 min alone |
| `-zlzma,109 -C 1048576 -E fragments,dedupe,ztailpacking` | not finished | stopped after 37 min |
| `-zzstd,22 -C 1048576 -E fragments,dedupe,ztailpacking` | not finished | stopped after 37 min |

The 1 MiB clusters with fragment deduplication were far too slow to be useful in CI,
so they were not measured to the end.

What is left, data that does not compress further: firmware 348 MiB (31% of the ISO),
kernel modules ~170 MiB, fonts 85 MiB.

Firmware: `packages.x86_64` lists the vendor families that start a live session and
get it online (`amd`, `amdgpu`, `atheros`, `broadcom`, `cirrus`, `intel`,
`mediatek`, `other`, `radeon`, `realtek`, `ti`, `whence`), not the whole
`linux-firmware`. Only `linux-firmware-nvidia` is left out: on an NVIDIA machine
the live session runs without the accelerated driver (slower) until the firmware
is installed. `dot-install` still installs the whole `linux-firmware` on the disk.
The base list and the rest are decided in ADR 0006 (draft, in the docs).

The boot test, on the first and on every later build: the kernel and initramfs of
the ISO, started with QEMU and KVM and the ISO as the CD drive, reach `dot login:`
with no failed unit (serial console).
The BIOS (syslinux) and UEFI (GRUB) boot menus themselves were not booted.
