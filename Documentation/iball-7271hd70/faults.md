# Faults, how they were found, and what fixed them

For everyone who meets one of these on a similar device. Each entry says what was seen, how it can be made to happen again, and why it happened. "Now checked by" names the test that would notice it today: `check.sh` runs in a container, `tablet.py` on a tablet, both in [`tools/iball-7271hd70/`](../../tools/iball-7271hd70).

| Fault | Seen as | Fix |
|---|---|---|
| [Storage lost in sleep](#restart-instead-of-sleep) | Restarts when the screen goes off | `ac98f447`, `b0eec352` |
| [Battery charged too high](#battery-charged-too-high) | Nothing: that was the problem | `7eb27919` |
| [Battery level far too high](#the-battery-level-is-far-too-high) | 37 % shown, empty in truth | `337ad8f4` |
| [Overwriting shared files](#shared-files-cant-be-overwritten) | Apps can't save | `344785f3` |
| [No view of shared storage](#apps-dont-see-the-shared-storage) | Apps find no files | `1f32c141` |
| [Black screen, no log](#a-black-screen-and-no-log) | Nothing at all | `4a661f6f`, `9eea64f8`, `d9db5edb` |
| [Raw access 8 MB off](#raw-storage-access-8-mb-off) | Nothing yet: found before it wrote | `f195f2dc`, `01b62bd9` |
| [Swipes go the wrong way](#swipes-go-the-wrong-way) | Touch turned by a quarter | `6cb0efb4` |
| [A million pictures a second](#movement-stutters) | Movement stutters | `44b20816` |
| [SELinux can't be switched on](#selinux-cant-be-switched-on) | It says yes and does nothing | `e8a07b58` |
| [Restart hangs](#a-restart-hangs) | Stays off for good | `34f3a52d` |

## Restart instead of sleep

- **Seen:** the tablet restarted a few seconds after the screen went off, but only without a cable.
- **Make it happen:** a cable keeps the tablet awake, so it never happened while testing over USB. `echo 5 > /sys/module/mt_sleep/parameters/slp_pwake_time; echo 1 > /sys/module/mt_sleep/parameters/slp_now` sleeps at once, cable or not, and a timer ends it.
- **Cause:** boards with the MT8193 cut the storage's power on the way into sleep, but woke it with the command for a chip that had only slept (CMD5). It didn't answer, and `mmc_resume()` ended in a `BUG`.
- **Fix:** the power function that both original kernels use on this board. It leaves the storage powered.
- **Now checked by:** `tablet.py test sleep`.

## Battery charged too high

- **Seen:** nothing. It charged and showed a level.
- **Make it happen:** read the numbers in both kernels instead. The base phone's battery is for 4.35 V, this one for 4.20 V; from a USB port it took 1100 mA instead of 500.
- **Cause:** a port inherits its base board's numbers, not only its drivers.
- **How it was found:** the constant tables of our kernel were searched for, byte by byte, in the original one. The battery's weren't there.
- **Fix:** voltage, currents and tables of the original kernel. The processor's lowest voltage was wrong in the same way (`e531a7e5`).
- **Now checked by:** `check.sh`, "charging", "battery" and "processor"; `tablet.py test battery`.

## The battery level is far too high

- **Seen:** 77 % when the tablet was put away, still 77 % after a night. Later it showed 37 % at 3.49 V at rest, which is empty, and fell to 0 within moments on a charger. While charging, it said 100 % at a true 90 %.
- **Make it happen:** without a cable, let it sleep for more than half an hour, and compare the level with the voltage in `/sys/class/power_supply/battery/batt_vol` and the battery's table.
- **Cause, sleep:** the driver doesn't count while asleep. It corrects itself with a voltage that the power chip takes by itself when it wakes, but on this tablet that reading never changes.
- **Cause, charging:** a limit of 99 % while charging was there, and the next function undid it.
- **Fix:** after half an hour of sleep, measure the battery and look its level up in the table; only downwards, as it can't have gained anything. 100 % only once charging has ended.
- **Now checked by:** nothing. It takes half an hour without a cable; the log then has a line with `[rest]`.

## Shared files can't be overwritten

- **Seen:** an app's backup failed with "Invalid argument". A first file was fine, a second one with the same name wasn't.
- **Make it happen:** mount `sdcardfs` over any folder, then `echo one > a; echo two > a`.
- **Cause:** `sdcardfs` changes a file only when it is told the mount (`setattr2`). `handle_truncate()` in `fs/namei.c`, used by `open(O_TRUNC)`, was the one caller that still didn't pass it.
- **Fix:** one line, `do_truncate2()`.
- **Now checked by:** `tablet.py test shared`.

## Apps don't see the shared storage

- **Seen:** Android 8 ran, but no app could read or write `/sdcard`.
- **Cause:** Android changes the mount's options for each app's namespace. The loop that hands them on stopped one copy early, so with a single copy nobody got them.
- **Fix:** `fs/pnode.c`.
- **Now checked by:** nothing in this repository. It shows only with Android's namespaces.

## A black screen and no log

There were three faults behind it, and at first no way to see any of them.

- **Getting a log without a serial port:** the original Android 4.2 kernel keeps its log in on-chip memory at `0x0010dc00` and shows the last one as `/proc/last_kmsg`. Ours now writes there in the same format, from the unpacker on. Start the new kernel from the recovery slot, let it fail, and read its log from the old system.
- **It stopped early:** the panel said that it has a serial control link, as the original driver does. This kernel sets that link up before the display registers are mapped.
- **It ran, but stayed black:** `mtkfb_set_par()` left the first layer's alpha at 0 while the 32-bit format turns blending on.
- **How that was found without looking:** the display controller counts pixels by brightness. `/sys/kernel/debug/dispsys` reads its registers; `regw:f400d04c=41` makes it draw its own colour bars, which tells the panel's side from the picture's.
- **Now checked by:** `check.sh` for the panel's and bridge's steps, `tablet.py test screen` for the pictures a second. That the picture is right needs eyes.

## Raw storage access 8 MB off

- **Seen:** the partition table in the log didn't match the original one.
- **Cause:** MediaTek counts from its own start of the user area. The base phone's value is another one (`MBR_START_ADDRESS_BYTE`, here `0x1400000`). Code that writes to raw addresses, like MediaTek's crash reporter, would have hit the wrong partition.
- **Fix:** this tablet's value, and the crash reporter is off.
- **Now checked by:** `tablet.py test layout`.

## Swipes go the wrong way

- **Seen:** taps and pictures looked right, a swipe up went sideways.
- **Cause:** the driver of Android 4.4 turns positions by a quarter itself, for a system that didn't. Android 8.1 turns them together with the picture, so they were turned twice.
- **Why it was missed at first:** injected taps skip the driver. Only a recording of a real finger from `/dev/input/event*` shows what a driver reports.
- **Fix:** report positions as the chip gives them.
- **Now checked by:** nothing. It needs a finger.

## Movement stutters

- **Cause:** the start-up program passes a refresh rate of 1,000,000. Android believed it and drew without any timing.
- **Fix:** `mtkfb.c` ignores it. The panel runs at 62 Hz, counted by its interrupts.
- **Now checked by:** `tablet.py test screen`.

## SELinux can't be switched on

- **Seen:** `setenforce 1` said yes, `getenforce` still said permissive.
- **Cause:** the base kernel set the wanted value to 0 before using it.
- **Fix:** that line is gone from `security/selinux/selinuxfs.c`.
- **Now checked by:** nothing in this repository; `setenforce 1; getenforce` shows it.

## A restart hangs

- **Cause:** the kernel's own kicker keeps the watchdog quiet, so a driver that is stuck while shutting down left the tablet hanging for good.
- **Fix:** a second hardware timer starts when a restart begins.

## Open: sleep uses too much

- **Seen:** about 62 % of the battery in 19 hours, around 95 mA, estimated from the voltage. The processor slept for more than 99 % of that time.
- **How it was measured:** the tablet has no current sensor. Pause charging, start short sleeps of the same length through `/sys/module/mt_sleep/parameters`, read the battery voltage right after each, and switch one thing on and off between them. That shows differences of about 2 mV; 100 mA are about 20 mV.
- **Not the reason:** the panel's supply, the HDMI part of the MT8193, Wi-Fi, the phone chip.
- **No gain either:** two settings in which the original kernel differs, `CC_SRCLKENA_MASK` before a sleep, and leaving `SMPS_AUTOFF_DIS` alone in the key driver.
- **Ruled out by reading:** the touch chip. Both kernels pull its shutdown pin (GPIO 10) low when the screen goes off, and its data sheet gives less than 30 µA for that state. Its supply (GPIO 112) stays on in both.
- **Ruled out by reading:** the original kernel's sleep program (`pcm_suspend`). Ours is the same plus one routine, which lowers the processor's voltage step on the way into sleep and raises it again on waking. The original has less, not more.
- **Not known:** how much the original system uses in a night, and how much the battery loses with the tablet switched off.

## What this taught us

- **Test the way people use it.** Everything passed over USB, and it never slept there.
- **Something that works can still have the wrong numbers.** Compare limits and tables, not only behaviour.
- **Simulated input proves nothing about a driver.**
- **Write twice.** A storage test that only creates new files misses half of the ways to write.
