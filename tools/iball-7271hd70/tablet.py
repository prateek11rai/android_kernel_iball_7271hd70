#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Start a kernel on the tablet and test it over USB, without touching Android.

  tablet.py try out/zImage   start this kernel once from the recovery slot, test it, then put everything back
  tablet.py test [WORD...]   only test the kernel that runs now, or only the checks with these words in their name
  tablet.py undo             put the recovery slot back, if "try" was cut short

"try" keeps the start-up files that are in the recovery slot and changes only the kernel next to them. Android's own
slot is never written, and a restart always leads back to Android. It needs adb, and root over adb in Android
(Settings, Developer options, Root access). A copy of the slot stays in out/recovery-slot.img until it is back.
"""
import argparse
import hashlib
import re
import struct
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

SAVED = Path(__file__).resolve().parents[2] / "out/recovery-slot.img"
DISK, SECTOR = "/dev/block/mmcblk0", 512
BOOT, RECOVERY, SLOT = 0x1D80000, 0x2380000, 6 << 20
PAGE, MTK_HEADER = 2048, struct.pack("<I", 0x58881688)


NO_ROOT = "no root over adb: Settings, Developer options, Root access, ADB only"


class Skip(Exception):
    """Something this check needs is not there."""


CHECKS: list[tuple[str, Callable[[], str]]] = []


def check(name: str) -> Callable[[Callable[[], str]], Callable[[], str]]:
    """Register a check. It returns what it measured, or raises AssertionError or Skip."""
    def add(run: Callable[[], str]) -> Callable[[], str]:
        CHECKS.append((name, run))
        return run
    return add


def adb(*args: str, seconds: int = 60) -> bytes:
    return subprocess.run(["adb", *args], capture_output=True, timeout=seconds, check=False).stdout


def shell(command: str, seconds: int = 30) -> str:
    """The marker shows that the command ran to its end; adb's own exit code can't be trusted here."""
    out = adb("shell", f"{command}\necho end-of-test", seconds=seconds).decode(errors="replace").replace("\r", "")
    assert "end-of-test" in out, f"no answer from the tablet to: {command.splitlines()[0][:60]}"
    return out.rpartition("end-of-test")[0]


def number(pattern: str, text: str) -> float:
    found = re.search(pattern, text, re.M)
    assert found, f"no {pattern!r} in {text.strip()[-80:]!r}"
    return float(found[1])


def answers(command: str) -> bool:
    try:
        return "yes" in adb("shell", f"{command} && echo yes", seconds=8).decode(errors="replace")
    except subprocess.TimeoutExpired:
        return False


def wait(command: str, seconds: int, what: str) -> bool:
    start = nudged = time.monotonic()
    while time.monotonic() - start < seconds:
        if answers(command):
            print(f"{what} after {time.monotonic() - start:.0f} s", flush=True)
            return True
        if time.monotonic() - nudged > 10:  # a computer can miss that the tablet came back
            subprocess.run(["adb", "kill-server"], capture_output=True, timeout=20, check=False)
            nudged = time.monotonic()
        time.sleep(2)
    print(f"{what}: not within {seconds} s", flush=True)
    return False


# What a kernel can show without Android.

@check("log")
def log() -> str:
    """Looks for errors that the kernel reports about itself."""
    text = shell("dmesg")
    found = [line for line in text.splitlines() if re.search(r"Oops|BUG:|Unable to handle|Internal error|Call trace", line)]
    assert not found, f"{len(found)} errors, the first: {found[0][:100]}"
    assert len(text.splitlines()) > 50, "the log can't be read"
    return f"{len(text.splitlines())} lines without an error"


@check("processor")
def processor() -> str:
    """Counts the cores, reads the speeds and the temperature."""
    base = "/sys/devices/system/cpu"
    cores, fastest, heat = shell(f"cat {base}/present {base}/cpu0/cpufreq/cpuinfo_max_freq; for z in /sys/class/thermal/thermal_zone*; do "
                                 "grep -q mtktscpu $z/type && cat $z/temp; done").split()
    assert cores == "0-1" and fastest == "1300000", f"cores {cores}, {fastest} kHz"
    assert 10 < int(heat) / 1000 < 90, f"{int(heat) / 1000:.0f} degrees"
    return f"cores {cores}, up to 1300 MHz, {int(heat) / 1000:.0f} degrees"


@check("memory")
def memory() -> str:
    total = number(r"MemTotal: +(\d+)", shell("cat /proc/meminfo")) / 1024
    assert total > 900, f"only {total:.0f} MB"
    return f"{total:.0f} MB"


@check("storage: layout")
def layout() -> str:
    """Both start-up slots have to be where they belong. With a wrong start value every raw access goes astray."""
    for name, offset in (("boot", BOOT), ("recovery", RECOVERY)):
        head = shell(f"dd if={DISK} bs={SECTOR} skip={offset // SECTOR} count=1 2>/dev/null | head -c 8")
        assert head == "ANDROID!", f"the {name} slot isn't at {offset:#x}"
    return "both start-up slots are where they belong"


@check("storage: reading")
def reading() -> str:
    """Reads 48 MB twice from the chip itself and compares. Never writes."""
    one = (f"echo 3 > /proc/sys/vm/drop_caches; cut -d' ' -f1 /proc/uptime; dd if={DISK} bs=1048576 skip=64 count=48 2>/dev/null | md5sum; "
           "cut -d' ' -f1 /proc/uptime; ")
    out = [word for word in shell(one * 2, 60).split() if word != "-"]
    assert out[1] != hashlib.md5(b"", usedforsecurity=False).hexdigest(), "nothing can be read"
    assert out[1] == out[4], "the same place reads differently"
    return f"equal twice, {48 / (float(out[2]) - float(out[0])):.0f} MB/s"


@check("shared files (sdcardfs)")
def shared_files() -> str:
    """Creates, overwrites, extends and renames a file through sdcardfs. It needs ext4 below: a folder of Android's,
    or, in the rescue system, a small image in memory."""
    out = shell("""B=/sbin/busybox; L=/dev/block/loop7; R=/data/local/tmp/kernel-test
[ -d /data/local/tmp ] || { R=/tmp/kernel-test; IMAGE=yes; }
mkdir -p $R/below $R/shared; cd $R
if [ $IMAGE ]; then
	dd if=/dev/zero of=image bs=1048576 count=8 2>/dev/null; mke2fs -q -F -t ext4 -O ^64bit,^metadata_csum image > /dev/null 2>&1
	$B losetup $L image && $B mount -t ext4 $L below || echo no-ext4
fi
$B mount -t sdcardfs -o fsuid=0,fsgid=0,gid=0,mask=0 $R/below $R/shared || echo no-sdcardfs
cd shared; (echo first-and-longer > a; echo second > a; echo third >> a; mv a b; cat b; ls) 2>&1 | grep -v lost+found; rm -f b
cd /; $B umount $R/shared; [ $IMAGE ] && { $B umount $R/below; $B losetup -d $L; rm $R/image; }
rmdir $R/below $R/shared $R""").split()
    assert out == ["second", "third", "b"], f"overwriting or renaming fails: {' '.join(out)[-120:]}"
    return "create, overwrite, extend, rename"


@check("what Android 8 needs")
def interfaces() -> str:
    """Ambient capabilities, binder's 64-bit protocol, and the devices of graphics, video and picture converter."""
    assert "CapAmb" in shell("cat /proc/self/status"), "no ambient capabilities"
    missing = shell("for d in binder ion mali Vcodec M4U_device MTK_SMI kd_camera_hw stpwmt; do [ -e /dev/$d ] || echo $d; done").split()
    assert not missing, f"no /dev/{', /dev/'.join(missing)}"
    return "capabilities and devices are there"


@check("screen")
def screen() -> str:
    """Size, and how often the display controller really sends a picture, counted by its interrupts."""
    size = shell("cat /sys/class/graphics/fb0/virtual_size").strip()
    assert size.startswith("1024,"), size
    before, after = (dict(re.findall(r"^ *(\d+): +(\d+)", part, re.M)) for part in shell(
        "cat /proc/interrupts; echo cut; sleep 4; cat /proc/interrupts").split("cut"))
    names = dict(re.findall(r"^ *(\d+):.*?(\S+)$", shell("cat /proc/interrupts"), re.M))
    rates = [(int(after[n]) - int(before[n])) / 4 for n in before if n in after and re.search("disp|dpi", names.get(n, ""), re.I)]
    good = [rate for rate in rates if 55 < rate < 70]
    assert good, f"display interrupts a second: {rates}"
    return f"1024 wide, {good[0]:.0f} pictures a second"


@check("backlight")
def backlight() -> str:
    """Sets two levels, reads them back, and puts the old one back."""
    light = "/sys/class/leds/lcd-backlight/brightness"
    old, low, high = shell(f"cat {light}; old=$(cat {light}); for l in 20 200; do echo $l > {light}; sleep 1; cat {light}; done; "
                           f"echo $old > {light}").split()
    assert (low, high) == ("20", "200"), f"{low} and {high}"
    return f"20 and 200, back to {old}"


@check("input devices")
def inputs() -> str:
    """Looks for the drivers. Whether a finger or a key arrives needs a finger."""
    text = shell("cat /proc/bus/input/devices")
    missing = [what for name, what in (("mtk-tpd", "touch screen"), ("mtk-kpd", "keys"), ("ACCDET", "headphone keys")) if name not in text]
    assert not missing, f"missing: {', '.join(missing)}"
    return "touch screen, keys, headphone keys"


@check("motion sensor")
def motion() -> str:
    """Reads the chip five times. Lying still, the three directions together are the earth's pull."""
    base = "/sys/bus/platform/drivers/gsensor"
    chip = shell(f"cat {base}/chipinfo").strip()
    rows = [[struct.unpack(">i", int(word, 16).to_bytes(4, "big"))[0] for word in line.split()]
            for line in shell(f"for i in 1 2 3 4 5; do cat {base}/sensordata; sleep 0.2; done").splitlines() if len(line.split()) == 3]
    assert rows, f"{chip}: no values"
    pull = sum(sum(value ** 2 for value in row) ** 0.5 for row in rows) / len(rows) / 1000
    assert 8.5 < pull < 11.2, f"{chip}: {pull:.1f} m/s2"
    return f"{chip}, {pull:.1f} m/s2"


@check("compass")
def compass() -> str:
    """Asks for the chip only: its values need a program that turns it on."""
    chip = shell("cat /sys/bus/platform/drivers/msensor/chipinfo").strip()
    assert chip.startswith("S62"), chip or "no answer"
    return chip


@check("battery")
def battery() -> str:
    """Level, voltage and temperature. It is a 4.20 V battery: above that, charging harms it."""
    base = "/sys/class/power_supply/battery"
    level, voltage, heat = map(int, shell(f"cat {base}/capacity {base}/batt_vol {base}/batt_temp").split())
    assert 0 <= level <= 100 and 3000 < voltage <= 4250 and 0 < heat < 600, f"{level} %, {voltage} mV, {heat / 10} degrees"
    return f"{level} %, {voltage / 1000:.2f} V, {heat / 10:.0f} degrees"


@check("clock")
def clock() -> str:
    first, second = map(int, shell("cat /sys/class/rtc/rtc0/since_epoch; sleep 2; cat /sys/class/rtc/rtc0/since_epoch").split())
    assert 1 <= second - first <= 3, f"{second - first} seconds passed in 2"
    return "counts seconds"


@check("sleep")
def sleep() -> str:
    """Sleeps for a few seconds, woken by a timer. A cable keeps the tablet awake, so this asks the kernel directly."""
    switches = "/sys/module/mt_sleep/parameters"
    if not answers(f"[ -e {switches}/slp_now ]"):
        raise Skip("this kernel has no slp_now")
    # Screen off first, as Android does it: forced asleep while drawing, the graphics chip can hang and take the kernel along.
    # /proc/uptime counts the time asleep, the timers' clock doesn't. USB is off after a forced sleep: cmode
    # connects it again, more than once if the computer misses it.
    clock_ = "now() { set -- $(cut -d. -f1 /proc/uptime) $(grep -m1 now.at /proc/timer_list); echo $(($1 - $4 / 1000000000)); }"
    script = (f"{clock_}; old=$(now); input keyevent 223; sleep 4; echo 5 > {switches}/slp_pwake_time; "
              f"for i in 1 2 3 4 5 6; do echo 1 > {switches}/slp_now; sleep 1; [ $(($(now) - old)) -ge 4 ] && break; done; "
              f"echo $(($(now) - old)) > /dev/slept; echo -1 > {switches}/slp_pwake_time; input keyevent 224; "
              "for i in 1 2 3 4 5 6; do echo 0 > /sys/devices/platform/mt_usb/cmode; sleep 2; echo 1 > /sys/devices/platform/mt_usb/cmode; sleep 6; "
              "[ $(cat /sys/class/android_usb/android0/state) = CONFIGURED ] && break; done")
    start = shell("cat /proc/sys/kernel/random/boot_id")
    adb("shell", f"rm -f /dev/slept; nohup setsid sh -c '{script}' > /dev/null 2>&1 &")
    time.sleep(20)
    assert wait("[ -s /dev/slept ]", 60, "  answers again"), "no answer after the sleep"
    assert shell("cat /proc/sys/kernel/random/boot_id") == start, "the tablet restarted; /proc/last_kmsg says why"
    seconds = int(shell("cat /dev/slept; rm /dev/slept"))
    assert seconds >= 4, f"only {seconds} seconds in six tries: /sys/kernel/debug/suspend_stats says why"
    return f"{seconds} seconds, and awake again"


def test(words: list[str]) -> int:
    if not answers("[ $(id -u) = 0 ]"):
        adb("root", seconds=20)
        if not wait("[ $(id -u) = 0 ]", 30, "root"):
            raise SystemExit(NO_ROOT)
    print(shell("cat /proc/version").strip(), flush=True)
    failed = 0
    for name, run in CHECKS:
        if words and not any(word.lower() in name for word in words):
            continue
        try:
            state, detail = "PASS", run()
        except Skip as reason:
            state, detail = "SKIP", str(reason)
        except (AssertionError, ValueError, subprocess.TimeoutExpired) as reason:
            state, detail, failed = "FAIL", str(reason), failed + 1
        print(f"{state}  {name}: {detail}", flush=True)
    print("Not checked here: a finger on the screen, the keys, the picture itself, and what only Android can start:\n"
          "Wi-Fi, Bluetooth, 3G, FM, GPS, cameras, sound, graphics and video.")
    return 1 if failed else 0


# Changing the recovery slot.

def pad(data: bytes) -> bytes:
    return data + bytes(-len(data) % PAGE)


def with_kernel(image: bytes, kernel: bytes) -> bytes:
    """The same start-up image with another kernel."""
    magic, old, _, ramdisk = struct.unpack_from("<8s3I", image)
    if magic != b"ANDROID!" or image[PAGE:PAGE + 4] != MTK_HEADER:
        raise SystemExit("the recovery slot holds no start-up image of this tablet")
    if kernel[0x24:0x28] != struct.pack("<I", 0x016F2818):
        raise SystemExit("that file is not a zImage")
    start = PAGE + old + (-old % PAGE)
    files = image[start:start + ramdisk]
    wrapped = MTK_HEADER + struct.pack("<I32s", len(kernel), b"KERNEL")
    kernel = wrapped.ljust(512, b"\xff") + kernel
    digest = hashlib.sha1(b"".join(part + struct.pack("<I", len(part)) for part in (kernel, files, b"")), usedforsecurity=False)
    head = bytearray(image[:PAGE])
    struct.pack_into("<I", head, 8, len(kernel))
    head[576:596] = digest.digest()
    new = bytes(head) + pad(kernel) + pad(files)
    if len(new) > SLOT:
        raise SystemExit(f"too big: {len(new)} bytes, the slot has {SLOT}")
    return new.ljust(SLOT, b"\0")


def read_slot(offset: int) -> bytes:
    data = adb("exec-out", f"dd if={DISK} bs={SECTOR} skip={offset // SECTOR} count={SLOT // SECTOR} 2>/dev/null", seconds=120)
    if len(data) != SLOT:
        raise SystemExit(f"read {len(data)} of {SLOT} bytes from the tablet")
    return data


def write_recovery(image: bytes) -> None:
    """Only ever writes the recovery slot, from running Android, and reads it back."""
    if read_slot(BOOT)[:8] != b"ANDROID!" or read_slot(RECOVERY)[:8] != b"ANDROID!":
        raise SystemExit("the slots aren't where this tablet has them; nothing was written")
    want, there = hashlib.md5(image, usedforsecurity=False).hexdigest(), "/data/local/tmp/slot.img"
    with tempfile.NamedTemporaryFile() as file:
        file.write(image)
        file.flush()
        adb("push", file.name, there, seconds=120)
    if want not in shell(f"md5sum {there}"):
        raise SystemExit("the transfer was damaged; nothing was written")
    shell(f"/sbin/busybox dd if={there} of={DISK} bs={SECTOR} seek={RECOVERY // SECTOR} conv=notrunc,fsync 2>&1; sync; rm {there}; "
          "echo 3 > /proc/sys/vm/drop_caches", 120)
    if read_slot(RECOVERY) != image:
        raise SystemExit("FAIL  the recovery slot differs after writing: run it again before you restart")


def need_android_root() -> None:
    if not answers("[ $(getprop sys.boot_completed) = 1 ]"):
        raise SystemExit("start Android first and connect the cable")
    adb("root", seconds=20)
    if not wait("[ $(id -u) = 0 ]", 30, "root"):
        raise SystemExit(NO_ROOT)


def undo() -> int:
    if not SAVED.exists():
        print("nothing to put back")
        return 0
    need_android_root()
    write_recovery(SAVED.read_bytes())
    SAVED.unlink()
    print("PASS  the recovery slot is as it was", flush=True)
    return 0


def try_kernel(path: Path) -> int:
    if SAVED.exists():
        raise SystemExit("an earlier try wasn't put back: run tablet.py undo first")
    need_android_root()
    slot = read_slot(RECOVERY)
    new = with_kernel(slot, path.read_bytes())
    SAVED.parent.mkdir(exist_ok=True)
    SAVED.write_bytes(slot)
    write_recovery(new)
    print("the kernel is in the recovery slot; restarting into it", flush=True)
    adb("reboot", "recovery")
    time.sleep(15)
    result = 1
    try:
        if wait("[ ! -e /system/build.prop ] && [ $(id -u) = 0 ]", 75, "the new kernel answers"):
            result = test([])
        else:
            print("FAIL  the new kernel doesn't answer. Its last messages may be in /proc/last_kmsg once Android runs.")
    finally:
        # From the rescue system. If the kernel hangs, the watchdog or the power key does it.
        adb("shell", "sync; restart || reboot", seconds=20)
        time.sleep(20)
        if wait("[ $(getprop sys.boot_completed) = 1 ]", 240, "Android runs again"):
            undo()
        else:
            print("When Android runs again: tablet.py undo")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=("try", "test", "undo"))
    parser.add_argument("rest", nargs="*", metavar="ZIMAGE or WORD")
    args = parser.parse_args()
    if args.what == "undo":
        return undo()
    if args.what == "test":
        return test(args.rest)
    if len(args.rest) != 1:
        parser.error("try needs one zImage")
    return try_kernel(Path(args.rest[0]))


if __name__ == "__main__":
    sys.exit(main())
