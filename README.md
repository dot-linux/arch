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

`dot-desktop` pulls in every Dot component. `dot-computer-use` (agent control of the desktop) is optional. The kernel cmdline and initramfs hook for the boot splash are yours to set; see the notes printed when `dot-plymouth-theme` installs. A bootable ISO is not built yet.

## Build

On Arch (or in an Arch container), as a normal user with `sudo`:

```shell
./build.sh                    # everything, in build-order, into out/
./build.sh dot-toolkit        # just one package (its Dot dependencies must be in out/ or the repository)
```

In a throwaway container, as root: `./build.sh --setup [package...]`. The GitHub Actions workflow *Build* does exactly this; it is manual only, with options to keep going after a failure and to publish the result as the `nightly` release, which is the pacman repository above.

`dot-toolkit` fetches Skia and `dot-framework` fetches PDFium during `prepare()`, so those builds need network access. `dot-ghostty-vt` builds libghostty-vt with a pinned Zig release from ziglang.org.

## Not packaged yet

- `dot-webkit` (the web engine): a very large build; it needs its own plan.
- A live and installer ISO.

## Layout

- `packages/<name>/PKGBUILD`: one directory per package, with its `.install`, sysusers and tmpfiles files.
- `build-order`: dependency order. `versions`: upstream versions inherited from the Debian packaging.
- `tools/gen-pkgbuilds.py`: the table the PKGBUILDs come from; edit it and regenerate rather than editing generated files by hand.

## License

BSD-3-Clause for these packaging files; see `LICENSE`. Each packaged project keeps its own license. Dot is built on Cutefish; see the `NOTICE.md` of each project.
