# What was tested, and how

Everything was tested on one tablet, which has the first camera pair and the sensors named on the [front page](README.md#drivers). [Did you try it on yours?](CONTRIBUTING.md)

## Without a tablet

[`check.sh`](../tools/iball-7271hd70/README.md) builds the kernel in a container and compares 18 things with the original kernel: screen, touch, cameras, charging, battery and processor. **All 18 are equal** for `344785f3`. That is strong evidence, but not a test on a tablet.

## On the tablet, the kernel alone

[`tablet.py test`](../tools/iball-7271hd70/README.md) asks the kernel directly, in about a minute: log, processor, memory, storage, shared files, screen, backlight, inputs, motion sensor, compass, battery, clock and sleep. **All 15 passed** for `344785f3` on 27 December 2026.

## On the tablet, with Android running

A program on a computer runs these checks over USB, in about two minutes. This table comes from its last run, and a new version is only released when the table belongs to its code.

<!-- checks: written by a script, don't edit -->
Kernel [`344785f3`](https://github.com/prateek11rai/android_kernel_iball_7271hd70/commit/344785f3dc18a8c4551cc574c7ab353b61d15837), 27 December 2026: **23 passed, none failed, 6 not in this run.**

| Part | Result |
|---|---|
| Radio: GPS receiver | ⚪ not in this run: this system was built without it |
| Processor | ✅ cores 0-1, 1300 MHz, 46 degrees |
| Graphics | ✅ ARM, Mali-400 MP, OpenGL ES 2.0, 62 pictures a second |
| Radio: Wi-Fi | ✅ 5 networks, strongest -51 dBm |
| Sound: speaker and microphone | ✅ tone 1425690, without it 0 |
| Radio: 3G modem and signal | ⚪ not in this run: SIM card: no answer |
| Storage | ✅ copy is equal, writes 15 MB/s, reads 11 MB/s |
| Shared files | ✅ create, overwrite, extend, rename, remove |
| Radio: Bluetooth | ✅ on after 7.8 seconds |
| Memory | ✅ 961 MB, compressed swap 511 MB |
| Clock | ✅ 1 seconds apart |
| Battery | ✅ 88 %, 3.95 V, 23 degrees |
| Input devices | ✅ touch screen, keys, headphone keys |
| Memory card | ⚪ not in this run: no card in the slot |
| Headphone socket | ⚪ not in this run: nothing plugged in |
| Video: H.264 decoder | ✅ 120 pictures, 66 a second (in software 25), brightness differs by 0 of 255 |
| Video: MPEG-4 decoder | ✅ 120 pictures, 132 a second (in software 152), brightness differs by 1 of 255 |
| Video: H.263 decoder | ✅ 120 pictures, 196 a second (in software 374), brightness differs by 1 of 255 |
| Radio: FM receiver | ✅ 206 channels answered, 0 did not |
| Video: H.264 encoder | ✅ 90 of 90 pictures, 48 a second |
| Motion: sensor and vibration | ✅ gravity 9.8 m/s2, the motor shakes it 8 times above rest |
| Motion: compass | ⚪ not in this run: this system was built without it |
| Video: screen recording | ✅ 29 pictures in 4 seconds |
| Cameras: chips | ✅ back GC2035, front GC0329 |
| Cameras: back camera video | ⚪ not in this run: open the camera app once and answer its questions |
| Screen and backlight | ✅ 1024x600, backlight 20 to 200, off and on |
| Protection: SELinux | ✅ blocks; no service runs without limits |
| Deep sleep | ✅ 12 seconds, and awake again |
| System stays up | ✅ no crash, no kernel error, up 6 minutes |
<!-- end of checks -->

## By hand

| Part | What was done | When |
|---|---|---|
| Touch | Swipes in four directions, typing, menus. Several fingers at once: not tried | December 2026 |
| Screen | Colours looked at. Every step that switches it on equals the original kernel's | December 2026 |
| Cameras | Preview, photos, video and flash in lamplight. Daylight: not tried | December 2026 |
| Power key | Pressed: sleeps, wakes | December 2026 |
| Volume keys | Their pins were pulled low by a program: our tablet's buttons are worn out | December 2026 |
| Sleep | Without the cable for 2 minutes 40 seconds, then awake with the power key. Nights without the cable work too, but use too much: see [faults](../Documentation/iball-7271hd70/faults.md#open-sleep-uses-too-much) | December 2026, [`b0eec352`](https://github.com/prateek11rai/android_kernel_iball_7271hd70/commit/b0eec35299ece3a6a98ee98d00d4cba29f6839bd) |
| Charging | Currents, voltages and battery tables equal the original kernel's. A full charge and a wall charger: not tried | December 2026, [`7eb27919`](https://github.com/prateek11rai/android_kernel_iball_7271hd70/commit/7eb279193a24fff81dd737c47533816db129c0ae) |

## Never tried

USB sticks and keyboards plugged into the tablet, memory cards, headphones, a position from GPS, whether the compass points north, and the camera chips OV5648 and SP2529.

"Equal the original kernel's" means that a program compared both kernels, step by step: pins, voltages, timings and values. It is strong, but it isn't a test on the tablet.
