# Agent guide

The kernel for one tablet, the iBall Slide 3G 7271-HD70 (MediaTek MT8312), for Android 8.1. [`.github/README.md`](.github/README.md) says what works and whose work this is, [`.github/TESTED.md`](.github/TESTED.md) how it was tested. This repository is public.

## Before you change something

- Our part starts after `0098cf45` on the branch `android-8.1`. The other branches are DeVviL's: leave them as they are.
- Configuration: `arch/arm/configs/iball_7271hd70_defconfig`. Compiler: GCC 4.9.3. `sh tools/iball-7271hd70/check.sh` builds the last commit in a container and compares the drivers with the original kernel: every line has to say PASS.
- [`drivers.md`](Documentation/iball-7271hd70/drivers.md) lists every chip, its pins and its driver, [`faults.md`](Documentation/iball-7271hd70/faults.md) what went wrong before. A new driver or a repaired fault gets its lines there in the same change.
- `tools/iball-7271hd70/tablet.py` tests on a tablet. `try` restarts it twice: ask its owner first.
- Pins, voltages, addresses and timings are the ones the tablet's official kernel uses. Don't guess one: a wrong one can damage the hardware.
- Nothing may write to a raw eMMC address before the partition table in the kernel's log is known to be right. A wrong start value once moved every access by 8 MB.
- Some files in `include/uapi/linux/netfilter` and `net/netfilter` have names that differ only in upper and lower case. On a Mac they always look changed: never add them. Name the files you commit, don't use `git add -A`.

## Never in a commit, a message, an issue or a release

- Anything from a tablet's own storage: IMEI, serial number, calibration, Wi-Fi or Bluetooth address, `/data/nvram`, SIM and operator details, Wi-Fi names. `dmesg` and `logcat` can hold them, so read a log before you quote it.
- Anything about the people and computers behind the work: real names, private e-mail addresses, employers, home folders, computer names, keys, passwords. Commits use the GitHub noreply address. Authors of code from elsewhere keep their credit.
- Pictures from the tablet's cameras, complete firmware, backups, build output.

The owner runs a check for all of this before every push. It is in the [repository of the Android system](https://github.com/prateek11rai/android_device_iball_7271hd70) for this tablet:

```sh
python3 rom/privacy.py path/to/this/clone     # must say "nothing private"
```

If something private was committed, tell the owner before anything else and don't push. What was pushed counts as known to others, even after it is removed.

## Commits

- One topic each, the area first: `imgsensor: gc2035: values of this tablet`. `UPSTREAM:` means that the change is in Linux already.
- Code from elsewhere keeps its author, its licence and a line that says where it came from. The kernel is GPL 2.0.
- Say what was tested and on what. "Compiles", "same values as the official kernel" and "works on the tablet" are different claims. The front page and `.github/TESTED.md` have to stay true: change them in the same pull request. The table "By a script" is written by `kernel/tools/tested.py` of the other repository, never by hand.
- The pages here are about the kernel. The Android system around it has its own repository.
- Push only when the owner has said so.
- Every version gets a tag **and a release**, with the same number as the Android system's: what changed, the built kernel, its configuration and `SHA256SUMS`. A tag alone leaves the Releases page empty.
