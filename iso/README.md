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
boot. NetworkManager is enabled.

## The live session

`dot-dm` is enabled and logs the user `dot` in by itself once per boot
(`airootfs/etc/dot-dm.conf`, `[Autologin]`); the login screen comes back if the
session ends. `dot` has no password and may use `sudo` without one; `root` has an
empty password, which is how a serial console is used in tests. Nothing listens on
the network (no sshd). It is a live system: everything is gone at the next restart.
The accounts are made at boot by `systemd-sysusers` (`airootfs/etc/sysusers.d/`).

The installer: `dot-installer` opens at the start of the live session ("Install
Dot" in the launcher brings it back); its service `dot-installer-service` runs
`dot-install` as root and passes its progress to the window. It erases the whole
disk; choosing partitions is hidden until `dot-install` can do it. The keyring that
pacman checks Arch's packages with is made at boot (`pacman-init.service`).

## Testing

```
tools/test-iso.py out/iso/dot-*.iso --mode kernel   # serial console, asks the system
tools/test-iso.py out/iso/dot-*.iso --mode bios     # syslinux, screen only
tools/test-iso.py out/iso/dot-*.iso --mode uefi     # GRUB (needs OVMF), screen only
sudo tools/test-install-from-iso.py out/iso/dot-*.iso  # installs onto a virtual disk, boots it
```

Run on a machine with QEMU and KVM. Results on the test VM (2026-12-02, ISO of
1135 MiB):

| Mode | What passed |
|---|---|
| kernel | login prompt on the serial console; the user `dot` is logged in with a **wayland** session and `dot-compositor` runs; no failed unit; the screen has a picture (1280x800, 9498 colours) |
| bios | the screen has a picture (1280x800, 10659 colours) |
| uefi | the screen has a picture (1280x800, 10660 colours) |

"A picture" means many colours, not a black or single-colour screen. **Nobody has
looked at the screen yet**, so that it shows the Dot desktop (and not an error
page) is an inference from the kernel mode, which asked the system. BIOS and UEFI
do not have a serial console in the test, so the session in them is not asked.
One warning is logged: `gkr-pam: couldn't unlock the login keyring`, expected
with an automatic login (there is no password to unlock it).

`test-install-from-iso.py` (2026-12-02, ISO of 1136 MiB, `dot-installer` r24,
`dot-install` r35): the live system lists the blank 20 GB virtual disk and not the
live medium; `org.dot.Installer.Install` is accepted (through a polkit rule for the
test, because a serial login is not an active local session); `dot-install` goes
through every phase and the service logs `Installed.`; 1032 Progress signals and
Finished reach the bus. The installed disk then boots: with its own kernel and the
serial console, the new user logs in, `dot-dm` runs the login screen with
`dot-compositor`, no unit failed, `/usr` is read-only, the full name is the one
given; through its own GRUB, **BIOS and UEFI** both reach a screen with a picture
(about 10300 colours). One check failed: in the run with the serial console the
screen had 4 colours (a text console), not yet explained; the BIOS and UEFI boots
of the same disk show a picture. Nobody clicked through the installer's window or
looked at a screen. The first run failed at the package step: the live system had
no pacman keyring, fixed by `pacman-init.service` (and `dot-install` now makes one
when the system it runs on has none, published with the next build).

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
