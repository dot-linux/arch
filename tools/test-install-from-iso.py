#!/usr/bin/env python3
"""Installs Dot from the live ISO onto a virtual disk, through the installer service,
then boots what was installed.

    sudo tools/test-install-from-iso.py ISO [--keep-disk FILE]

Needs QEMU with KVM, `bsdtar`, OVMF (edk2-ovmf), the network (the installer fetches
the system from the Dot repository and from Arch's mirrors) and about 8 GB in /var/tmp.
Run as root (it mounts the new disk to read its kernel).

  1. boots the ISO with a blank 20 GB disk (the serial console is on);
  2. calls `org.dot.Installer.Install` on the system bus, as the installer's window does,
     with a polkit rule for the test, and follows the Progress and Finished signals;
  3. boots the installed disk with the kernel read from it and the serial console on, logs
     in as the new user and asks the system (login screen running, no failed unit);
  4. boots the installed disk through its own boot loader, BIOS and UEFI, and checks that
     the screen shows a picture.

What it does not do: click the installer's window (the window is covered by its own
tests), or look at any screen. A "picture" is a screen with many colours. Exit status 0
only when every check passed.
"""
import argparse
import importlib.machinery
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

here = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("test_iso", os.path.join(here, "test-iso.py"))
spec = importlib.util.spec_from_loader("test_iso", loader)
ti = importlib.util.module_from_spec(spec)
loader.exec_module(ti)

results = []


def clean(text):
    """The text without the terminal's escape sequences: systemd's shell marks every
    prompt and command with OSC 3008, which would sit in front of the first line."""
    text = re.sub(r"\x1b\][^\x07\x1b]*(\x07|\x1b\\)", "", text)
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text)
    return text.replace("\r", "")


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""), flush=True)


class Machine:
    """A QEMU machine with a serial console and a monitor."""

    def __init__(self, tmp, name, args, serial=True):
        self.tmp, self.name = tmp, name
        self.ser = f"{tmp}/{name}.ser"
        self.mon = f"{tmp}/{name}.mon"
        cmd = ["qemu-system-x86_64", "-enable-kvm", "-m", "4G", "-smp", "2", "-vga", "std", "-display", "none",
               "-no-reboot", "-monitor", f"unix:{self.mon},server,nowait"]
        cmd += ["-serial", f"unix:{self.ser},server,nowait"] if serial else ["-serial", "null"]
        self.proc = subprocess.Popen(cmd + args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.m = ti.connect(self.mon)
        self.s = ti.connect(self.ser) if serial else None

    def login(self, user, password=None, timeout=240):
        out = ti.read_until(self.s, r"login: ", timeout)
        if "login: " not in out:
            return False
        self.s.sendall(user.encode() + b"\n")
        out = ti.read_until(self.s, r"[#$] $|Password: ", 30)
        if "Password: " in out:
            self.s.sendall((password or "").encode() + b"\n")
            out = ti.read_until(self.s, r"[#$] $|incorrect", 30)
        return bool(re.search(r"[#$] $", out))

    def run(self, cmd, timeout=60):
        self.s.sendall((cmd + "; printf '__%s__%s\\n' DONE $?\n").encode())
        return clean(ti.read_until(self.s, r"__DONE__\d+", timeout))

    def screen(self):
        shot = f"{self.tmp}/{self.name}.ppm"
        ti.monitor(self.m, f"screendump {shot}")
        time.sleep(1)
        return ti.screen_stats(shot) if os.path.exists(shot) else (0, 1.0, (0, 0))

    def stop(self):
        self.proc.terminate()
        try:
            self.proc.wait(10)
        except subprocess.TimeoutExpired:
            self.proc.kill()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("iso")
    ap.add_argument("--keep-disk", help="copy the installed disk image to this path")
    ap.add_argument("--wait", type=int, default=150, help="seconds to wait for a login screen")
    args = ap.parse_args()
    if os.geteuid() != 0:
        sys.exit("run as root")

    tmp = tempfile.mkdtemp(prefix="dot-install-test.", dir="/var/tmp")
    disk = f"{tmp}/disk.img"
    subprocess.run(["truncate", "-s", "20G", disk], check=True)
    subprocess.run(["bsdtar", "-xf", args.iso, "-C", tmp, "dot/boot/x86_64/vmlinuz-linux",
                    "dot/boot/x86_64/initramfs-linux.img"], check=True)
    live = None
    try:
        # 1 and 2: the live system installs onto the disk
        live = Machine(tmp, "live", [
            "-drive", f"file={args.iso},media=cdrom,readonly=on",
            "-drive", f"file={disk},if=virtio,format=raw",
            "-kernel", f"{tmp}/dot/boot/x86_64/vmlinuz-linux", "-initrd", f"{tmp}/dot/boot/x86_64/initramfs-linux.img",
            "-append", "archisobasedir=dot archisodevice=/dev/sr0 console=ttyS0,115200 console=tty0"])
        check("the live system boots to a login prompt", live.login("root"))
        # The window's own polkit action needs a local, active session, which a serial login is not.
        live.run("printf '%s\\n' 'polkit.addRule(function(a, s) { if (a.id == \"org.dot.installer.install\") "
                 "return polkit.Result.YES; });' > /etc/polkit-1/rules.d/00-test.rules")
        online = ""
        for _ in range(30):
            online = live.run("curl -sfI -m 5 https://geo.mirror.pkgbuild.com/ >/dev/null && echo ONLINE")
            if "ONLINE" in online:
                break
            time.sleep(5)
        check("the live system is online", "ONLINE" in online)
        live.run("systemctl start dot-installer.service; sleep 2; systemctl is-active dot-installer.service")
        disks = live.run("busctl --system call org.dot.Installer /org/dot/Installer org.dot.Installer GetDisks")
        # The blank disk is the only virtio one; the live medium (sr0) must not be offered.
        target = (re.findall(r'"path" s "(/dev/vd[a-z])"', disks) or [""])[0]
        check("the service lists the virtual disk and not the live medium", bool(target) and "/dev/sr0" not in disks,
              re.sub(r"\s+", " ", disks)[-120:])
        live.run("(busctl --system monitor org.dot.Installer --json=short > /tmp/signals.json 2>&1 &)")
        time.sleep(2)
        call = live.run("busctl --system call org.dot.Installer /org/dot/Installer org.dot.Installer Install "
                        f"'a{{sv}}' 6 disk s {target or '/dev/vda'} fullName s 'Test User' userName s tester "
                        "password s 's3cret' hostName s dot-test timeZone s Asia/Jakarta")
        check("Install is accepted", "__DONE__0" in call, re.sub(r"\s+", " ", call)[-100:])
        # The service's log says how it ended: "Installed." or "Failed: ...".
        log = ""
        end = time.time() + 1800
        while time.time() < end:
            log = live.run("grep -E '^(Installed\\.|Failed:)' /var/log/dot-installer.log", 20)
            if re.search(r"^(Installed\.|Failed: )", log, re.M):
                break
            time.sleep(15)
        installed = bool(re.search(r"^Installed\.", log, re.M))
        if not installed:
            tail = live.run("grep -av '^progress' /var/log/dot-installer.log | tail -25", 20)
            print("---- the end of the installer's log:\n" + "\n".join(
                l[:200] for l in tail.splitlines() if "__DONE__" not in l and "grep -av" not in l))
        check("the installation finishes with success", installed, re.sub(r"\s+", " ", log)[-160:])
        phases = live.run("grep -aP '^phase\\t' /var/log/dot-installer.log | cut -f2 | tr '\\n' ','", 20)
        check("dot-install went through every phase",
              all(x in phases for x in ("partitioning", "installing the system", "configuring", "installing the boot loader", "done")),
              re.sub(r"\s+", " ", phases)[-120:])
        signals = live.run('echo "FIN=$(grep -c Finished /tmp/signals.json) PROG=$(grep -c Progress /tmp/signals.json)"', 20)
        counts = re.search(r"FIN=(\d+) PROG=(\d+)", signals)
        check("the window would have been told: Progress and Finished signals",
              bool(counts) and int(counts.group(1)) >= 1 and int(counts.group(2)) >= 10,
              counts.group(0) if counts else "no count")
        live.run("sync; poweroff", 10)
        try:
            live.proc.wait(90)
        except subprocess.TimeoutExpired:
            pass
        live.stop()
        live = None
        if not installed:
            print("FAILED (nothing installed, so nothing to boot)")
            return 1

        # 3: boot what was installed, with its own kernel, on the serial console
        loop = subprocess.run(["losetup", "-f", "--show", "-P", disk], capture_output=True, text=True, check=True).stdout.strip()
        mnt = f"{tmp}/mnt"
        os.makedirs(mnt)
        kernel = initrd = uuid = None
        try:
            subprocess.run(["mount", "-o", "ro,subvol=@", f"{loop}p3", mnt], check=True)
            for f in ("vmlinuz-linux", "initramfs-linux.img"):
                shutil.copy(f"{mnt}/boot/{f}", f"{tmp}/inst-{f}")
            kernel, initrd = f"{tmp}/inst-vmlinuz-linux", f"{tmp}/inst-initramfs-linux.img"
            uuid = subprocess.run(["blkid", "-s", "UUID", "-o", "value", f"{loop}p3"], capture_output=True, text=True).stdout.strip()
        finally:
            subprocess.run(["umount", mnt], capture_output=True)
            subprocess.run(["losetup", "-d", loop], capture_output=True)
        check("the installed disk has a kernel and an initramfs", bool(kernel and os.path.exists(kernel)))
        inst = Machine(tmp, "inst", ["-drive", f"file={disk},if=virtio,format=raw", "-kernel", kernel, "-initrd", initrd,
                                     "-append", f"root=UUID={uuid} rootflags=subvol=@ rw console=ttyS0,115200 console=tty0"])
        try:
            check("the installed system boots to a login prompt", inst.login("tester", "s3cret"))
            greeter = ""
            end = time.time() + args.wait
            while time.time() < end:
                greeter = inst.run("systemctl is-active dot-dm; pgrep -x dot-compositor >/dev/null && echo COMPOSITOR")
                if "COMPOSITOR" in greeter and "\nactive" in greeter.replace("\r", ""):
                    break
                time.sleep(5)
            check("the display manager runs the login screen", "COMPOSITOR" in greeter,
                  re.sub(r"\s+", " ", greeter)[-60:])
            failed = inst.run("systemctl --failed --no-legend --plain | grep -v '^$'; echo END")
            names = [l for l in failed.splitlines() if re.match(r"^\S+\.(service|socket|mount|target|timer)", l)]
            check("no failed unit", not names, ", ".join(l.split()[0] for l in names))
            timing = inst.run("systemd-analyze; systemd-analyze critical-chain dot-dm.service | sed -n '3,9p'; "
                              "systemctl is-enabled NetworkManager-wait-online.service systemd-time-wait-sync.service", 30)
            print("---- boot time (kernel, initramfs and system up to the login screen):\n" + "\n".join(
                l for l in timing.splitlines() if l.strip() and "__DONE__" not in l and "systemd-analyze;" not in l))
            facts = inst.run("hostname; id -un; getent passwd tester | cut -d: -f5; findmnt -no FSTYPE,OPTIONS /usr | cut -c1-30; "
                             "ls /usr/lib/modules | head -1; btrfs subvolume list / 2>/dev/null | wc -l")
            print("---- installed system:\n" + "\n".join(l for l in facts.splitlines() if l.strip() and "__DONE__" not in l and "printf" not in l))
            check("the hostname and the full name are the ones given", "dot-test" in facts and "Test User" in facts)
            colours, top, size = inst.screen()
            check("the screen shows a picture", colours > 200 and top < 0.9, f"{size[0]}x{size[1]}, {colours} colours, commonest {top:.0%}")
        finally:
            inst.stop()

        # 4: the boot loader the installer put on the disk, BIOS and UEFI
        for mode in ("bios", "uefi"):
            extra = ["-drive", f"file={disk},if=virtio,format=raw,snapshot=on"]
            if mode == "uefi":
                code = next((p for p in ("/usr/share/edk2/x64/OVMF_CODE.4m.fd", "/usr/share/edk2/x64/OVMF_CODE.fd") if os.path.exists(p)))
                vars_ = f"{tmp}/vars-{mode}.fd"
                shutil.copy(code.replace("CODE", "VARS"), vars_)
                extra += ["-drive", f"if=pflash,format=raw,readonly=on,file={code}", "-drive", f"if=pflash,format=raw,file={vars_}"]
            boot = Machine(tmp, mode, extra, serial=False)
            try:
                # With the menu hidden the splash comes a few seconds after power on.
                time.sleep(6)
                colours, top, size = boot.screen()
                check(f"the installed system shows the boot splash ({mode.upper()}, 6 s)", top >= 0.85 and colours >= 12,
                      f"{colours} colours, commonest {top:.0%}")
                time.sleep(max(0, args.wait - 7))
                colours, top, size = boot.screen()
                check(f"the installed disk boots by itself ({mode.upper()}) and shows a picture",
                      colours > 200 and top < 0.9, f"{size[0]}x{size[1]}, {colours} colours, commonest {top:.0%}")
            finally:
                boot.stop()
        if args.keep_disk:
            shutil.copy(disk, args.keep_disk)
    finally:
        if live:
            live.stop()
        shutil.rmtree(tmp, ignore_errors=True)

    ok = all(results)
    print("PASS" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
