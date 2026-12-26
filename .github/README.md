# Linux 3.10 for the iBall Slide 3G 7271-HD70

![Linux 3.10.108](https://img.shields.io/badge/Linux-3.10.108-333333?logo=linux&logoColor=white)
![Android 8.1](https://img.shields.io/badge/Android-8.1-34a853?logo=android&logoColor=white)
![MediaTek MT8312](https://img.shields.io/badge/MediaTek-MT8312-ec9430?logo=mediatek&logoColor=white)
![Licence: GPL 2.0](https://img.shields.io/badge/licence-GPL%202.0-4a5f5a)

The kernel of an unofficial LineageOS 15.1 (Android 8.1) port for a 7 inch tablet from 2014 with a MediaTek MT8312 (MT6582 family).

**This is a fork** of [DeVviL's kernel for the Highscreen Zera F](https://github.com/DeVviL/android_kernel_mediatek_giraffe), a phone with nearly the same chip. Most of what is in here is that work, and the work of MediaTek, Google and the Linux developers before it. Our part is everything after [`0098cf45`](https://github.com/prateek11rai/android_kernel_iball_7271hd70/commit/0098cf45910887acf06610755c672937a84bde31) on the branch `lineage-15.1`. The other branches are DeVviL's, unchanged.

It runs on one tablet every day. Don't put it on another model: even other iBall Slide tablets have a different screen and touch chip.

## What we added

Last changed on 26 December 2026. All of it was tested on one tablet, with the LineageOS 15.1 port. If you test more, or the same on another one, please open an issue: the last column says where our testing ends.

✅ works, checked on the tablet · 🟡 runs, part of it is unchecked · ⚪ in the build, nobody could try it yet

| | Part | How it was tested | Not tested |
|---|---|---|---|
| ✅ | Screen KD070D23-40NA-A16 behind an MT8193 bridge | In use every day. Colours checked by eye, registers and delays equal the official kernel's | |
| ✅ | Touch: Silead GSLx680 | Swipes of a real finger in four directions, typing, menus | Several fingers at once |
| ✅ | Back camera GC2035, front camera GC0329, camera light | Preview, photos, video and flash in lamplight | Daylight |
| ✅ | Motion sensor BMA222E | Same values as in the official system, rotation confirmed by hand | |
| ✅ | Power key, volume keys, storage layout, restart | Power key by hand, volume keys by pulling their pins low (the buttons of our tablet are worn out), restart into both systems | |
| ✅ | Android 8 on a 3.10 kernel and a 32-bit chip: 64-bit binder protocol, `sdcardfs` options, ambient capabilities | Android 8.1 starts and runs on it | |
| 🟡 | Compass S62x | The chip identifies itself, Android receives its readings | Whether north is north |
| 🟡 | USB | As a device: connected to a computer for all of this work (adb) | As a host, with a USB stick or keyboard plugged **into the tablet**: needs an adapter cable |
| ⚪ | Camera chips OV5648 and SP2529 | They compile, and pins and supplies equal the official kernel's. **Our tablet has the other two chips, the ones above**; some tablets of this model were made with these | Everything on a real chip |

Most of this is checked by a test bed: one command that runs 26 checks over USB in about a minute, most of them useful on any MT6582 device. It belongs to the port's device repository, which will be public with its first release.

Pins, voltages and timings come from comparing with what the tablet's official kernel does, step by step.

## Build

```sh
export ARCH=arm CROSS_COMPILE=arm-none-eabi-   # GCC 4.9.3, from Ubuntu 16.04
make iball_7271hd70_defconfig
make zImage
```

The tablet's bootloader wants the kernel packed in its own format, together with start-up files. The scripts for that belong to the port's device repository, which will be public with its first release.

## Whose work this is

| What | From |
|---|---|
| The base: kernel 3.10.108 for MT6582 with LineageOS changes | [DeVviL](https://github.com/DeVviL/android_kernel_mediatek_giraffe) |
| Ambient capabilities | Christoph Lameter and Andy Lutomirski, Linux 4.3 (`58319057b784`); for Android 3.10 by Jorge Lucangeli Obes |
| GC2035 driver | MediaTek and GalaxyCore, as published by [bq](https://github.com/bq/aquaris-5) |
| SP2529 driver | MediaTek and SuperPix, as published by [assusdan](https://github.com/assusdan/cyanogenmod_kernel_hs_zerasrs) |
| Touch filter `gsl_point_id.c` and touch firmware | Silead. The filter as other makers published it in their GPL kernels, the firmware from the tablet's official kernel |

Commits keep their first author and say where they come from. `UPSTREAM:` in a title means that the change is in Linux already.

## Giving back

The changes for Android 8 and the MT8193 driver aren't tied to this tablet and can help any device of the MT6582 family. They are kept in separate commits so that they can be picked one by one. If you maintain such a kernel, take them.

Reports and fixes are welcome as issues and pull requests.

## Licence

GPL 2.0, like Linux: see [`COPYING`](../COPYING). The touch firmware belongs to Silead.

This is a hobby project. It is not made or supported by iBall, MediaTek or LineageOS.
