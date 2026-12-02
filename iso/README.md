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
| initramfs | one image, `zstd -19`, the hooks `base udev modconf archiso block filesystems` | no fallback copy |
| root image | EROFS, LZMA level 109, 128 KiB clusters (`-zlzma,109 -C 131072`) | 125 MiB smaller than the same image with default clusters (see the measurements) |

Licences (`usr/share/licenses`) stay in. The policy is for the **live system**.
If the installed system is later a copy of this image (ADR 0003), it would have
no man pages and only these locales, so that has to be decided for the
installed system on its own.

### Measured (2026-12-02, `archiso` 92, same package set, built on the test VM)

| | Baseline (archiso defaults) | After the cheap steps | + 128 KiB clusters (this profile) |
|---|---|---|---|
| ISO | 1654 MiB | 1542 MiB | **1417 MiB** (-14%) |
| root image (`airootfs.erofs`) | 1558 MiB | 1449 MiB | 1324 MiB |
| initramfs | 39.1 MiB | 36.7 MiB | 36.7 MiB |
| build time of the ISO | ~4 min | ~4 min | ~5 min |

Where the saving came from: leaving out `doc`, `man`, `info` and most locales about
108 MiB; the initramfs 2.4 MiB (the baseline profile already has one image and few
hooks, so the preset changed little); smaller EROFS clusters another 125 MiB. This
is far less than the "400 MB" estimate, which was for the installed size before
compression (`doc`, `man` and `locale` compress well).

Compression variants tried on the same tree (EROFS, `mkfs.erofs` 1.9.4):

| Variant | Root image | Time |
|---|---|---|
| `-zlzma,109 -E ztailpacking` (the first build) | 1449 MiB | 173 s |
| `-zlzma,109 -C 131072 -E ztailpacking` (**used**) | 1324 MiB | 571 s with two other jobs running, ~4 min alone |
| `-zlzma,109 -C 1048576 -E fragments,dedupe,ztailpacking` | not finished | stopped after 37 min |
| `-zzstd,22 -C 1048576 -E fragments,dedupe,ztailpacking` | not finished | stopped after 37 min |

The 1 MiB clusters with fragment deduplication were far too slow to be useful in CI,
so they were not measured to the end.

What is left is mostly data that does not compress further:

| Part of the root image (first build) | Size in the image (share of that ISO) |
|---|---|
| `linux-firmware` (`usr/lib/firmware`, already zstd-compressed files) | ~453 MiB (29%) |
| fonts (Noto CJK is most of it) | ~308 MiB (20%) |
| kernel modules | ~170 MiB (11%) |

The boot test, on both the first and the final build: the kernel and initramfs of
the ISO, started with QEMU and KVM and the ISO as the CD drive, reach `dot login:`
with no failed unit (serial console).
The BIOS (syslinux) and UEFI (GRUB) boot menus themselves were not booted.
