# Dot for Arch Linux

PKGBUILDs for the Dot desktop. Every package builds from the `main` branch of its repository in the `dot-linux` organization (VCS packages: the version is `1.0.r<commit count>.g<hash>`).

## Install

Add the repository to `/etc/pacman.conf` (unsigned for now):

```ini
[dot]
SigLevel = Optional TrustAll
Server = https://github.com/dot-linux/arch/releases/download/nightly
```

Then:

```shell
sudo pacman -Syu dot-desktop
sudo systemctl enable dot-dm.service   # the Dot login screen; it is not enabled for you
```

`dot-desktop` pulls in every Dot component, `dot-update` (what Settings updates and installs with) included. `dot-computer-use` (agent control of the desktop) is optional. The kernel cmdline and initramfs hook for the boot splash are yours to set; see the notes printed when `dot-plymouth-theme` installs.

The read-only system (`dot-immutable`: `/usr` and `/boot` locked, a btrfs snapshot before every pacman transaction, snapshots in the GRUB menu) needs the btrfs subvolume layout that `dot-install` makes; installing it on an existing system is not supported.

## Build

On Arch (or in an Arch container), as a normal user with `sudo`:

```shell
./build.sh                    # everything, in build-order, into out/
./build.sh dot-toolkit        # just one package (its Dot dependencies must be in out/ or the repository)
```

In a throwaway container, as root: `./build.sh --setup [package...]`. The GitHub Actions workflow *Build* does exactly this; it is manual only, with options to keep going after a failure and to publish the result as the `nightly` release, which is the pacman repository above.

`dot-toolkit` fetches Skia and `dot-framework` fetches PDFium during `prepare()`, so those builds need network access. `dot-ghostty-vt` builds libghostty-vt with a pinned Zig release from ziglang.org.

## The live ISO and the installer

```shell
sudo ./tools/build-iso.sh                              # iso/ -> out/iso/dot-<date>-x86_64.iso
tools/test-iso.py out/iso/dot-*.iso --mode bios        # boots it in QEMU (also: kernel, uefi)
sudo tools/test-install-from-iso.py out/iso/dot-*.iso  # installs from it onto a virtual disk and boots that
```

The live session logs a live user in and opens the installer (`dot-installer`),
whose service runs `dot-install`: it erases the chosen disk, makes the btrfs
layout, installs the system from the repositories (so it needs the network) and
the boot loader for BIOS and UEFI. See [`iso/README.md`](iso/README.md) for what
the ISO carries, what is left out to keep it small, and the test results. The ISO
is not published for download yet.

## Not packaged yet

- `dot-webkit` (the web engine): a very large build; it needs its own plan.
- Package signing.

## Layout

- `packages/<name>/PKGBUILD`: one directory per package, with its `.install`, sysusers and tmpfiles files.
- `build-order`: dependency order. `versions`: upstream versions inherited from the Debian packaging.
- `tools/gen-pkgbuilds.py`: the table the PKGBUILDs come from; edit it and regenerate rather than editing generated files by hand (the *Build* workflow fails when they differ).
- `files/`: Dot's own tools packaged from this repository: `install` (`dot-install`), `update` (`dot-update`), `immutable` (`dot-immutable`), `branding`, `fastfetch`.
- `iso/`: the archiso profile of the live ISO. `tools/`: the build and test scripts.

## License

BSD-3-Clause for these packaging files; see `LICENSE`. Each packaged project keeps its own license. Dot is built on Cutefish; see the `NOTICE.md` of each project.
