# Agent guide

The kernel for one tablet, the iBall Slide 3G 7271-HD70 (MediaTek MT8312), for Android 8.1. [`.github/README.md`](.github/README.md) says what works and whose work this is, [`.github/TESTED.md`](.github/TESTED.md) how it was tested. This repository is public.

## Before you change something

- Our part starts after `0098cf45` on the branch `android-8.1`. The other branches are DeVviL's: leave them as they are.
- Configuration: `arch/arm/configs/iball_7271hd70_defconfig`. Compiler: GCC 4.9.3. `sh tools/iball-7271hd70/check.sh` builds the last commit in a container and compares the drivers with the original kernel.
- [`drivers.md`](Documentation/iball-7271hd70/drivers.md) lists every chip, its pins and its driver, [`faults.md`](Documentation/iball-7271hd70/faults.md) what went wrong before. A new driver or a repaired fault gets its lines there in the same change.
- Our tools and tests are only in [`tools/iball-7271hd70/`](tools/iball-7271hd70/README.md), our pages in `Documentation/iball-7271hd70/` and `.github/`. The rest is Linux's own order: a driver goes where Linux keeps its kind.
- Pins, voltages, addresses and timings are the ones the tablet's official kernel uses. Don't guess one: a wrong one can damage the hardware.
- Nothing may write to a raw eMMC address before the partition table in the kernel's log is known to be right. A wrong start value once moved every access by 8 MB.
- Some files in `include/uapi/linux/netfilter` and `net/netfilter` have names that differ only in upper and lower case. On a Mac they always look changed: never add them. Name the files you commit, don't use `git add -A`.

## Checks

| When | Run | Must hold |
|---|---|---|
| Once per clone | `sh tools/iball-7271hd70/hooks/install.sh` | The two git hooks are on. Where git takes its hooks from another place it changes nothing: run `check.sh` by hand before a push |
| After a commit that changes code | `sh tools/iball-7271hd70/check.sh`. It builds the last commit, not what is still open | Every line says PASS, or KNOWN for a difference that is there on purpose: it needs a reason in `compare/known.json` and the owner's yes. **Never edit `stock.json`:** it is what the original kernel does |
| A tablet is connected | `python3 tools/iball-7271hd70/tablet.py test`, a minute, no restart. It tests the kernel that runs, so nothing has to be built | No FAIL |
| A new kernel | On a tablet, before anyone else installs it: see below | No FAIL |

**A kernel change, from start to end:**

1. Change it here and commit. `check.sh` has to pass.
2. Put it on a tablet. **With a clone of the [Android system](https://github.com/prateek11rai/android_device_iball_7271hd70)** whose `local/kernel` is this clone: `sh rom/build.sh --kernel --try` there builds, installs and tests it. This is the way every version was made. **Without it:** `python3 tools/iball-7271hd70/tablet.py try out/zImage` starts the kernel once from the recovery slot; writing and restoring the slot were tested, starting a kernel this way was not. Both restart the tablet: ask its owner first.
3. Say in the commit or pull request what was measured, and update `TESTED.md` and the two pages in `Documentation/iball-7271hd70/` if they say something else now.

## Never in a commit, a message, an issue or a release

- Anything from a tablet's own storage: IMEI, serial number, calibration, Wi-Fi or Bluetooth address, `/data/nvram`, SIM and operator details, Wi-Fi names. `dmesg` and `logcat` can hold them, so read a log before you quote it.
- Anything about the people and computers behind the work: real names, private e-mail addresses, employers, home folders, computer names, keys, passwords. Commits use the GitHub noreply address. Authors of code from elsewhere keep their credit.
- Pictures from the tablet's cameras, complete firmware, backups, build output.

The owner runs a check for all of this before every push. It is in the [repository of the Android system](https://github.com/prateek11rai/android_device_iball_7271hd70) for this tablet:

```sh
python3 tests/privacy.py path/to/this/clone     # must say "nothing private"
```

If something private was committed, tell the owner before anything else and don't push. What was pushed counts as known to others, even after it is removed.

## Commits

- One topic each, the area first: `imgsensor: gc2035: values of this tablet`. `UPSTREAM:` means that the change is in Linux already.
- Code from elsewhere keeps its author, its licence and a line that says where it came from. The kernel is GPL 2.0.
- Say what was tested and on what. "Compiles", "same values as the official kernel" and "works on the tablet" are different claims. The front page and `.github/TESTED.md` have to stay true: change them in the same pull request. The table "By a script" is written by `tests/tested.py` of the other repository, never by hand.
- The pages here are about the kernel. The Android system around it has its own repository.
- Push only when the owner has said so.
- Every version gets a tag **and a release**, with the same number as the Android system's. The steps for both are in that repository's [releasing.md](https://github.com/prateek11rai/android_device_iball_7271hd70/blob/lineage-15.1/docs/releasing.md).
