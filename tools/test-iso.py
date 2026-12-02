#!/usr/bin/env python3
"""Boots the Dot live ISO with QEMU and checks that the graphical session starts.

    tools/test-iso.py ISO [--mode kernel|bios|uefi] [--wait SECONDS]

Run it on a machine with QEMU and KVM (a virtual machine with nested KVM works).
It needs `bsdtar` (libarchive) for the `kernel` mode and OVMF for `uefi`.

  kernel  starts the kernel and initramfs of the ISO directly, with the serial
          console on, logs in as root there (the live system has no password) and
          asks the system: failed units, the login session, the compositor.
  bios    boots the ISO through its own BIOS boot loader (syslinux), no serial
          console; only the screen is checked.
  uefi    the same through UEFI (GRUB); needs OVMF.

The screen is checked from a screendump, by counting colours: a black or a single
colour screen is a failure, a screen with many colours is a picture. That says a
picture was drawn, **not that it is the right one**; look at it yourself.
Exit status 0 only when every check passed.
"""
import argparse
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time


def read_until(sock, pattern, timeout):
    """Reads from the socket until the regular expression matches or time is up."""
    sock.settimeout(1)
    end = time.time() + timeout
    data = b""
    while time.time() < end:
        try:
            chunk = sock.recv(65536)
        except socket.timeout:
            chunk = b""
        if chunk:
            data += chunk
            if re.search(pattern, data.decode("utf-8", "replace")):
                return data.decode("utf-8", "replace")
    return data.decode("utf-8", "replace") + "\n<<timeout>>"


def connect(path, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        try:
            s = socket.socket(socket.AF_UNIX)
            s.connect(path)
            return s
        except OSError:
            time.sleep(0.3)
    raise SystemExit(f"cannot connect to {path}")


def monitor(sock, command):
    sock.sendall(command.encode() + b"\n")
    time.sleep(0.8)
    sock.settimeout(0.5)
    try:
        sock.recv(65536)
    except socket.timeout:
        pass


def screen_stats(ppm):
    """Colour statistics of a P6 PPM: (colours, share of the commonest colour)."""
    with open(ppm, "rb") as f:
        raw = f.read()
    m = re.match(rb"P6\s+(\d+)\s+(\d+)\s+(\d+)\s", raw)
    if not m:
        return 0, 1.0, (0, 0)
    w, h = int(m.group(1)), int(m.group(2))
    px = raw[m.end():]
    count = {}
    step = 3 * 7  # every seventh pixel is enough
    for i in range(0, len(px) - 2, step):
        c = px[i:i + 3]
        count[c] = count.get(c, 0) + 1
    total = sum(count.values())
    return len(count), max(count.values()) / total, (w, h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("iso")
    ap.add_argument("--mode", choices=["kernel", "bios", "uefi"], default="kernel")
    ap.add_argument("--wait", type=int, default=120, help="seconds to wait for the session")
    ap.add_argument("--keep", help="copy the screendump to this path")
    ap.add_argument("--splash-at", type=int, default=15, help="seconds after start to look for the splash (bios, uefi)")
    args = ap.parse_args()

    tmp = tempfile.mkdtemp(prefix="dot-iso-test.")
    ser, mon = f"{tmp}/serial.sock", f"{tmp}/monitor.sock"
    qemu = ["qemu-system-x86_64", "-enable-kvm", "-m", "4G", "-smp", "2", "-vga", "std",
            "-display", "none", "-no-reboot",
            "-monitor", f"unix:{mon},server,nowait",
            "-drive", f"file={args.iso},media=cdrom,readonly=on"]
    # Only the kernel mode reads the serial console. A boot loader that writes to a
    # serial port nobody reads (syslinux, GRUB) waits there and never boots.
    qemu += ["-serial", f"unix:{ser},server,nowait"] if args.mode == "kernel" else ["-serial", "null"]
    if args.mode == "kernel":
        subprocess.run(["bsdtar", "-xf", args.iso, "-C", tmp, "dot/boot/x86_64/vmlinuz-linux",
                        "dot/boot/x86_64/initramfs-linux.img"], check=True)
        qemu += ["-kernel", f"{tmp}/dot/boot/x86_64/vmlinuz-linux",
                 "-initrd", f"{tmp}/dot/boot/x86_64/initramfs-linux.img",
                 "-append", "archisobasedir=dot archisodevice=/dev/sr0 console=ttyS0,115200 console=tty0"]
    elif args.mode == "uefi":
        code = next((p for p in ("/usr/share/edk2/x64/OVMF_CODE.4m.fd", "/usr/share/edk2/x64/OVMF_CODE.fd",
                                 "/usr/share/OVMF/OVMF_CODE.fd") if os.path.exists(p)), None)
        if not code:
            raise SystemExit("OVMF not found (package edk2-ovmf)")
        vars_ = f"{tmp}/vars.fd"
        shutil.copy(code.replace("CODE", "VARS"), vars_)
        qemu += ["-drive", f"if=pflash,format=raw,readonly=on,file={code}",
                 "-drive", f"if=pflash,format=raw,file={vars_}"]
    else:
        qemu += ["-boot", "d"]

    proc = subprocess.Popen(qemu, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    results = []

    def check(name, ok, detail=""):
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))

    try:
        m = connect(mon)
        s = connect(ser) if args.mode == "kernel" else None
        if args.mode == "kernel":
            out = read_until(s, r"login: ", 180)
            check("boots to a login prompt on the serial console", "login: " in out)
            s.sendall(b"root\n")
            read_until(s, r"[#$] $|Password", 20)
            s.sendall(b"\n")
            read_until(s, r"# $", 10)

            def run(cmd, timeout=30):
                s.sendall((cmd + "; printf '__%s__%s\\n' DONE $?\n").encode())
                text = read_until(s, r"__DONE__\d+", timeout)
                return text

            # Wait for the graphical session: a wayland session of the user dot.
            session = ""
            end = time.time() + args.wait
            while time.time() < end:
                session = run("loginctl list-sessions --no-legend; pgrep -x dot-compositor >/dev/null && echo COMPOSITOR")
                if "dot" in session and "COMPOSITOR" in session:
                    break
                time.sleep(5)
            check("the live user is logged in and the compositor runs", "COMPOSITOR" in session and " dot " in session,
                  session.strip().replace("\n", " | ")[-120:])
            failed = run("systemctl --failed --no-legend --plain | grep -v '^$'; echo END")
            names = [l for l in failed.splitlines() if re.match(r"^\S+\.(service|socket|mount|target|timer)", l)]
            check("no failed unit", not names, ", ".join(l.split()[0] for l in names))
            kind = run("loginctl show-session $(loginctl list-sessions --no-legend | awk '$3==\"dot\"{print $1; exit}') -p Type -p State -p Active")
            check("the session is a wayland one", "Type=wayland" in kind, kind.strip().replace("\n", " ")[-100:])
            time.sleep(10)
            log = run("journalctl -u dot-dm -b --no-pager -p warning | tail -8; echo END")
            print("---- dot-dm warnings and errors:\n" + "\n".join(
                l for l in log.splitlines() if "END" not in l and "__DONE__" not in l).strip())
        else:
            # The splash: mostly black with the anti-aliased logo (a text console or a boot
            # menu has only a few colours). A guess from colours, like the screen check below.
            time.sleep(args.splash_at)
            early = f"{tmp}/early.ppm"
            monitor(m, f"screendump {early}")
            time.sleep(1)
            if os.path.exists(early):
                colours, top, size = screen_stats(early)
                check(f"the boot splash shows at {args.splash_at} s", top >= 0.85 and colours >= 12,
                      f"{colours} colours, commonest {top:.0%}")
            time.sleep(max(0, args.wait - args.splash_at - 1))

        shot = f"{tmp}/screen.ppm"
        monitor(m, f"screendump {shot}")
        time.sleep(1)
        if os.path.exists(shot):
            colours, top, size = screen_stats(shot)
            check("the screen shows a picture", colours > 200 and top < 0.9,
                  f"{size[0]}x{size[1]}, {colours} colours, commonest {top:.0%}")
            if args.keep:
                shutil.copy(shot, args.keep)
        else:
            check("the screen shows a picture", False, "no screendump")
    finally:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(tmp, ignore_errors=True)

    ok = all(results)
    print("PASS" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
