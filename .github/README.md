![Linux 3.10 for the iBall Slide 3G 7271-HD70. The main chip, MT8312, joined to the parts this kernel drives.](banner.svg)

# Linux for the iBall Slide 3G 7271-HD70

![Linux 3.10.108](https://img.shields.io/badge/Linux-3.10.108-333333?logo=linux&logoColor=white)
![MediaTek MT8312](https://img.shields.io/badge/chip-MediaTek%20MT8312-ec9430)
![Licence: GPL 2.0](https://img.shields.io/badge/licence-GPL%202.0-4a5f5a)

A Linux 3.10.108 kernel with the drivers of this 2014 tablet, for Android 8.1. We found no published source of the tablet's own kernel, so this one starts from the kernel of a phone with nearly the same chip (MT6582). The missing drivers were written from what the original kernel does, and compared with it step by step.

## Drivers

| | Part | Chip | Origin |
|---|---|---|---|
| ✅ | Screen, bridge | KD070D23-40NA-A16, MT8193 | written for this tablet |
| ✅ | Touch | Silead GSLx680 | written for this tablet, Silead's firmware |
| ✅ | Cameras, light | GC2035, GC0329 | published by others, values of this tablet |
| ✅ | Motion sensor | BMA222E | base kernel, fitted |
| ✅ | Storage, sleep, keys | MT8312, MT6323 | base kernel, corrected |
| 🟡 | Battery, charging | MT6323 | base kernel, values of this tablet; no full charge seen yet |
| 🟡 | Compass | S62x | base kernel, fitted; north not checked |
| ⚪ | USB host, memory card, headphones | MT8312 | nobody has plugged one in |
| ⚪ | Cameras of other batches | OV5648, SP2529 | not in our tablet |
| ❌ | Sensors of other batches | MC3xxx, BMA222, ST480 | not included |

✅ works · 🟡 runs, partly checked · ⚪ built, never tried · ❌ missing

| Read more | |
|---|---|
| **[Drivers](../Documentation/iball-7271hd70/drivers.md)** | Pins, addresses, files, what is missing, and how to get at a driver that nobody published |
| **[Faults](../Documentation/iball-7271hd70/faults.md)** | What went wrong, how to make it happen again, the cause and the fix |
| **[Tests](TESTED.md)** | What was tested, how, and with which version |

> [!WARNING]
> - **Only for this model.** Other iBall Slide tablets have a different screen and touch chip.
> - **Don't use a version older than [`7eb27919`](https://github.com/prateek11rai/android_kernel_iball_7271hd70/commit/7eb279193a24fff81dd737c47533816db129c0ae).** Older ones, the tag `v0.1.0` too, charge the battery too high.

## Build and check it, without a tablet

This needs only Docker. It builds the last commit with GCC 4.9.3, then runs the drivers in a small ARM interpreter and compares every pin, register, value and delay with the original kernel's:

```sh
git clone --depth 1 https://github.com/prateek11rai/android_kernel_iball_7271hd70
cd android_kernel_iball_7271hd70
sh tools/iball-7271hd70/check.sh
```

## Try it on a tablet

This needs `adb`, Python 3.10 or newer ([uv](https://docs.astral.sh/uv/) finds one for you), and a tablet with [our Android 8.1 port](https://github.com/prateek11rai/android_device_iball_7271hd70). It starts the new kernel once from the recovery slot, tests it over USB, and puts the slot back. Android isn't touched:

```sh
uv run tools/iball-7271hd70/tablet.py try out/zImage
```

`tablet.py test` tests the kernel that is already running, without a restart. [What to install, and more about the tools](../tools/iball-7271hd70/README.md). Do you have this tablet? [Tell us what works on yours](CONTRIBUTING.md), or send a change.

## Whose work this is

Nearly everything here was written by other people:

| Who | What |
|---|---|
| [Linus Torvalds and thousands of Linux developers](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/log/?h=v3.10.108) | Linux 3.10.108 itself: 384,190 changes by about 11,500 people. 97 of 100 of its files are here unchanged. Many of the people are named in [`CREDITS`](../CREDITS) and [`MAINTAINERS`](../MAINTAINERS) |
| Google, with Daniel Rosenberg, Daniel Campello and others | What Android adds to Linux |
| MediaTek | The support for this family of chips |
| [DeVviL](https://github.com/DeVviL/android_kernel_mediatek_giraffe) | The kernel for the Highscreen Zera F phone, which this is a fork of |
| Christoph Lameter, Andy Lutomirski, Jorge Lucangeli Obes | Ambient capabilities, which Android 8 needs |
| [bq](https://github.com/bq/aquaris-5) with GalaxyCore, [assusdan](https://github.com/assusdan/cyanogenmod_kernel_hs_zerasrs) with SuperPix, Silead | The drivers for the cameras GC2035 and SP2529, and the touch filter and firmware |

GitHub lists only the people whose commits are in this history. Linux came into it as one big commit, so its authors are missing there. Our own part is [everything after `0098cf45`](https://github.com/prateek11rai/android_kernel_iball_7271hd70/compare/0098cf45910887acf06610755c672937a84bde31...android-8.1).

**Licence:** GPL 2.0, like Linux: see [`COPYING`](../COPYING). The touch firmware belongs to Silead. This is a hobby project, not made or supported by iBall or MediaTek.
