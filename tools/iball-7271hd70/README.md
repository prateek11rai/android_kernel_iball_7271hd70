# Tools for the iBall Slide 3G 7271-HD70

| Path | What it is |
|---|---|
| `check.sh` | Tests your last commit without a tablet |
| `tablet.py` | Tests a kernel on a connected tablet |
| `hooks/` | Makes git run the checks by itself |
| `compare/` | What `check.sh` is made of: containers, build, comparison, and the results of the original kernel |
| `study/` | Reads a kernel without source: its functions, its pins |

## What you need

| For | Install | Version |
|---|---|---|
| `check.sh` | [Docker](https://docs.docker.com/get-started/get-docker/) | Any current one. The compiler (GCC 4.9.3) and Python are inside the containers, so the versions on your computer don't matter |
| `tablet.py` | `adb`: `brew install --cask android-platform-tools` on a Mac, `sudo apt install adb` on Debian and Ubuntu | Any current one |
| `tablet.py` and the tools for studying | Python | 3.10 or newer. Nothing else: no packages, no virtual environment |

**Python, the easy way:** install [uv](https://docs.astral.sh/uv/getting-started/installation/) (`brew install uv`) and put `uv run` in front. Each script says which Python it needs, and uv fetches one if yours is too old. It doesn't touch the Python of your system:

```sh
uv run tools/iball-7271hd70/tablet.py test
uv run --python 3.12 tools/iball-7271hd70/tablet.py test     # one certain version
```

**Without uv:** `python3 --version` has to say 3.10 or newer, then `python3 tools/iball-7271hd70/tablet.py test`.

## Without a tablet: `check.sh`

`sh tools/iball-7271hd70/check.sh` needs only Docker. It builds your **last commit** and stops when a changed file isn't in it, so commit first. It leaves `zImage`, `vmlinux` and the log in `out/`. Then it compares 18 things with the original kernel: the steps that switch on the screen, touch and cameras, the camera registers, the charging limits, the battery tables and the processor's voltages.

The original kernel isn't needed for that: `stock.json` holds the number of steps and a checksum of each. It says that something differs, not where. If you have iBall's `boot.img` of Android 4.4, `check.sh boot.img` shows the first step that differs. [Where it is from](../../Documentation/iball-7271hd70/drivers.md#how-to-get-at-a-missing-driver).

A changed driver may differ for a good reason. Then put a line into `compare/known.json`, in the same commit, with the checksum from the `DIFF` line and the reason: `{"camera power, sp2529mipiyuv": {"ours": "...", "reason": "..."}}`. The check then says `KNOWN` instead, until that driver changes again. `stock.json` is only written from the original kernel, with `compare/compare_drivers.py STOCK.elf VMLINUX --record stock.json`; never change it to make a check pass.

## With a tablet: `tablet.py`

| Command | What it does |
|---|---|
| `tablet.py test` | Tests the kernel that is running, in about a minute, without a restart. `tablet.py test storage battery` runs only these |
| `tablet.py try out/zImage` | Puts your kernel into the recovery slot, starts it once, tests it, goes back to Android and restores the slot |
| `tablet.py undo` | Restores the slot, if `try` was cut short |

It runs on your computer, not in a container: Docker on a Mac or on Windows can't reach USB devices.

**`try` needs** Android 8.1 on the tablet, a small rescue system with adb in the recovery slot, and root over adb (Settings, Developer options, Root access). [Our Android port for this tablet](https://github.com/prateek11rai/android_device_iball_7271hd70) has all three. `try` keeps that rescue system's files and changes only the kernel next to them, so no part of Android runs and nothing hides a kernel fault. The tablet's normal start is never changed: a kernel that crashes leads back to Android with the next restart.

**State on 29 December 2026:** `test` passed all 15 checks on our tablet. Of `try`, writing the slot and restoring it were tried; starting a kernel this way was not.

**Not tested by it:** a finger, the keys, the picture itself, and everything that only Android starts: Wi-Fi, Bluetooth, 3G, FM, GPS, cameras, sound, graphics and video.

A new check is one small function in `tablet.py`. It returns what it measured, or raises `AssertionError`.

## Checks that run by themselves

`sh tools/iball-7271hd70/hooks/install.sh` turns on two git hooks, once per clone:

| When | What |
|---|---|
| Before a commit | A quick look: no firmware, no build results, no files that a Mac mixed up |
| Before a push | `check.sh`, a few minutes. Skipped when only texts changed |

Git doesn't let a repository turn hooks on by itself. So GitHub runs `check.sh` for every pull request as well, see [`check.yml`](../../.github/workflows/check.yml).

## For studying a kernel

| Tool | What it does |
|---|---|
| `study/make_elf.py boot.img stock.elf` | Gives a kernel without source its function names back, for `objdump` and `gdb` |
| `study/kallsyms.py boot.img --grep lcm` | Lists its functions |
| `study/pins.py vmlinux` | Every pin that a kernel sets up, and which function does it |
| `compare/compare_drivers.py` | The comparison behind `check.sh` |
| `compare/build.sh` | The build behind `check.sh`, for a computer that has the compiler |

`pins.py` and `compare_drivers.py` need `llvm-objdump`.
