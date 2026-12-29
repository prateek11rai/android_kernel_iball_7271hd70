# Drivers of the iBall Slide 3G 7271-HD70

Which chip needs which driver, where each driver came from, what is missing, and how to get at a driver that nobody published.

Board name in the original firmware: `iball82_6122`. Main chip: MediaTek MT8312, the tablet version of the MT6582. Everything about the board is in [`iball_7271hd70_defconfig`](../../arch/arm/configs/iball_7271hd70_defconfig) and in `arch/arm/mach-mt6582/alps/`, which is called `alps/` below.

## In this kernel

**Written for this tablet**, from what the original kernel does, because no source was published:

| Part | Chip | Connection | Driver |
|---|---|---|---|
| Screen | KD070D23-40NA-A16, 1024x600 LVDS | DPI, power on GPIO 48, 57, 118, reset 119 | [`alps/lcm/kd070d23_wsvga_lvds_mt8193.c`](../../arch/arm/mach-mt6582/alps/lcm/kd070d23_wsvga_lvds_mt8193.c) |
| Screen bridge | MediaTek MT8193, DPI to LVDS | I2C 0, 0x1d, clock on GPIO 147 | [`multibridge/mt8193_bridge.c`](../../drivers/misc/mediatek/multibridge/mt8193_bridge.c) |
| Touch | Silead GSLx680 | I2C 0, 0x40, interrupt GPIO 9, reset 10, power 112 | [`gslx680/`](../../drivers/input/touchscreen/mediatek/gslx680). The chip has no storage, so the driver sends it 4,917 values of firmware at every start |

**Published by others, fitted to this tablet:**

| Part | Chip | Connection | Driver, and what was changed |
|---|---|---|---|
| Back camera | GalaxyCore GC2035, MIPI | I2C 1, 0x78, reset GPIO 80, power-down 83 | [`gc2035mipi_yuv/`](../../arch/arm/mach-mt6582/alps/imgsensor/gc2035mipi_yuv) from [bq/aquaris-5](https://github.com/bq/aquaris-5); registers, sizes and delays of this tablet |
| Front camera | GalaxyCore GC0329, parallel | I2C 1, 0x62, reset GPIO 82, power-down 81 | [`gc0329_yuv/`](../../arch/arm/mach-mt6582/alps/imgsensor/gc0329_yuv), was in the base kernel; registers of this tablet |
| Camera light | one LED | GPIO 65 | [`flashlight/iball_7271hd70/`](../../arch/arm/mach-mt6582/alps/flashlight/iball_7271hd70) |
| Motion | Bosch BMA222E, ID 0xF8 | I2C 2, 0x18 | [`bma250e/`](../../drivers/misc/mediatek/accelerometer/bma250e), was in the base kernel; one more chip ID, direction 5 |
| Compass | S62x, two axes | I2C 2, 0x0e | [`s62x/`](../../drivers/misc/mediatek/magnetometer/s62x), was in the base kernel but not built |
| Battery, power, keys | MediaTek MT6323 | in the chip set | Base kernel; 4.20 V, currents and tables of this tablet in [`alps/power/`](../../arch/arm/mach-mt6582/alps/power). Volume keys on GPIO 75 and 167 |
| USB host | in the MT8312 | cable detection GPIO 17, 5 V on GPIO 116 | Base kernel; pins |
| Headphone detection | in the MT8312 | GPIO 15 | Base kernel; pin |
| Wi-Fi, Bluetooth, GPS, FM | MT6627 | in the chip set, GPS amplifier GPIO 8 | Base kernel, unchanged |
| Graphics, video, 3G modem link | in the MT8312 | | Base kernel, unchanged |

## In this kernel, but never tried

| Part | Why |
|---|---|
| Cameras OV5648 ([`ov5648_mipi_raw/`](../../arch/arm/mach-mt6582/alps/imgsensor/ov5648_mipi_raw)) with the FM50AF lens, and SP2529 ([`sp2529_mipi_yuv/`](../../arch/arm/mach-mt6582/alps/imgsensor/sp2529_mipi_yuv), from [assusdan](https://github.com/assusdan/cyanogenmod_kernel_hs_zerasrs)) | iBall's kernel knows them, so some tablets of this model may have them. Ours doesn't. Power-up equals the original kernel's; the chips' own registers were not compared |
| Memory card, USB sticks, headphones | Nobody has plugged one in |

## Not in this kernel

| Missing | What is known | How to get there |
|---|---|---|
| Motion sensors MC3xxx and BMA222 | iBall's 4.4 kernel can drive them too, probably for other batches of the tablet | BMA222: [`bma222E/`](../../drivers/misc/mediatek/accelerometer/bma222E) is a close relative. MC3xxx: not in this tree, see below |
| Compass ST480 | The same | The source is here, [`st480_auto/`](../../drivers/misc/mediatek/magnetometer/st480_auto), but not built and without this tablet's settings |
| HDMI | The MT8193 can do it, and [`hdmi/mt8193/`](../../drivers/misc/mediatek/hdmi/mt8193) has a driver, which isn't built. Nobody has looked for a socket on the board | Switch it on in the configuration, then compare with the original kernel |
| MediaTek's crash reporter (AEE) | Switched off on purpose: on a crash it starts the storage by itself and writes to a raw partition | Not planned |
| Serial console | No test points are known | Open the tablet and look. Until then the log survives a restart, see [faults.md](faults.md#a-black-screen-and-no-log) |

**Not a matter of the kernel:** the programs that go with these drivers are closed and belong to the Android system: graphics and video libraries, the modem's firmware, camera tuning, and the firmware of Wi-Fi and Bluetooth.

## How to get at a missing driver

This is how screen, bridge and touch were made. The tools are in [`tools/iball-7271hd70/`](../../tools/iball-7271hd70).

1. **Look here first.** `drivers/misc/mediatek` holds many drivers that this tablet's configuration doesn't build.
2. **Look in other published MediaTek kernels.** Phones share chips: both cameras' drivers were found that way. Keep the author and the source in the commit.
3. **Get the original kernel.** It is in `boot.img` of iBall's Android 4.4 firmware (`KK V07` of 4 September 2014, Linux 3.4.67). iBall no longer offers it; copies are on firmware sites, for example under the name `iBall_Slide_3G_7271_HD70_KK_V07_MT6582_V2.11_20140904.zip`, SHA-256 `0293624dc332f190954d73bfb134a832a8b42fa3f6270b9873983a61695cb326`. Don't add firmware to this repository.
4. **Give it its function names back.** `study/make_elf.py boot.img stock.elf` finds the kernel's own symbol table and makes a file that `objdump` and `gdb` understand.
5. **Read what the driver does,** not how it is written: which pins, which registers, which values, which waits. Then write a new one that does the same.
6. **Prove it.** `compare_drivers.py stock.elf vmlinux` runs both drivers in a small ARM interpreter and compares every step. Add your driver to `measure()`.
7. **Try it on a tablet** with `tablet.py try`. Equal steps are strong evidence, not a test.

Don't guess a pin, a voltage or a time. The base phone uses GPIO 118 for its loudspeaker; here it powers the screen.
