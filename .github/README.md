# Linux 3.10 for the iBall Slide 3G 7271-HD70

The kernel of an unofficial LineageOS 15.1 (Android 8.1) port for a 7 inch tablet from 2014 with a MediaTek MT8312 (MT6582 family).

**This is a fork** of [DeVviL's kernel for the Highscreen Zera F](https://github.com/DeVviL/android_kernel_mediatek_giraffe), a phone with nearly the same chip. Most of what is in here is that work, and the work of MediaTek, Google and the Linux developers before it. Our part is everything after [`0098cf45`](https://github.com/prateek11rai/android_kernel_iball_7271hd70/commit/0098cf45910887acf06610755c672937a84bde31) on the branch `lineage-15.1`. The other branches are DeVviL's, unchanged.

It runs on one tablet every day. Don't put it on another model: even other iBall Slide tablets have a different screen and touch chip.

## What we added

| Part | State |
|---|---|
| Screen KD070D23-40NA-A16 behind an MT8193 bridge | Works |
| Touch: Silead GSLx680 | Works |
| Cameras GC2035 (back), GC0329 (front) and their light | Works |
| Cameras OV5648, SP2529, for other tablets of this model | Builds, not tried |
| Motion sensor, power and volume keys, storage layout, restart | Works |
| USB host | Builds, not tried |
| What Android 8 needs from a 3.10 kernel on a 32-bit chip: 64-bit binder protocol, `sdcardfs` options, ambient capabilities | Works |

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
