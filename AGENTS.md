# Agent guide

The kernel of an unofficial LineageOS 15.1 port for one tablet, the iBall Slide 3G 7271-HD70 (MediaTek MT8312). [`.github/README.md`](.github/README.md) says what was added, how it was tested and whose work the rest is. This repository is public.

## Before you change something

- Our part starts after `0098cf45` on the branch `lineage-15.1`. The other branches are DeVviL's: leave them as they are.
- Configuration: `arch/arm/configs/iball_7271hd70_defconfig`. Compiler: GCC 4.9.3. The front page has the commands.
- Pins, voltages, addresses and timings are the ones the tablet's official kernel uses. Don't guess one: a wrong one can damage the hardware.
- Nothing may write to a raw eMMC address before the partition table in the kernel's log is known to be right. A wrong start value once moved every access by 8 MB.
- Some files in `include/uapi/linux/netfilter` and `net/netfilter` have names that differ only in upper and lower case. On a Mac they always look changed: never add them. Name the files you commit, don't use `git add -A`.

## Never in a commit, a message, an issue or a release

- Anything from a tablet's own storage: IMEI, serial number, calibration, Wi-Fi or Bluetooth address, `/data/nvram`, SIM and operator details, Wi-Fi names. `dmesg` and `logcat` can hold them, so read a log before you quote it.
- Anything about the people and computers behind the work: real names, private e-mail addresses, employers, home folders, computer names, keys, passwords. Commits use the GitHub noreply address. Authors of code from elsewhere keep their credit.
- Pictures from the tablet's cameras, complete firmware, backups, build output.

Before every push, run the port's check on your clone. It lives in the device repository, which will be public with its first release:

```sh
python3 rom/privacy.py path/to/this/clone     # must say "nothing private"
```

If something private was committed, tell the owner before anything else and don't push. What was pushed counts as known to others, even after it is removed.

## Commits

- One topic each, the area first: `imgsensor: gc2035: values of this tablet`. `UPSTREAM:` means that the change is in Linux already.
- Code from elsewhere keeps its author, its licence and a line that says where it came from. The kernel is GPL 2.0.
- Say what was tested and on what. "Compiles", "same values as the official kernel" and "works on the tablet" are different claims. The table on the front page has to stay true.
- Push only when the owner has said so.
