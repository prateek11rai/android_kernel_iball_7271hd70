# How to help

Everything here was tested on a single tablet. Whatever you find out with yours is new.

## Without writing code

- **You have this tablet:** open an issue with the form **"I tried it on my tablet"**. "Everything works" is useful too.
- **Something is broken:** use the form **"Problem"**.
- **You have an adapter for USB sticks, a wall charger, or a compass to compare with:** those are the parts nobody has checked. [What was tested](TESTED.md) lists them.

## Send a change

1. **Bigger than a small fix? Open an issue first,** so we agree on the direction.
2. Fork this repository and make a branch from `android-8.1`. That is the branch we work on.
3. Turn on the checks, once: `sh tools/iball-7271hd70/hooks/install.sh`. [What you need to install](../tools/iball-7271hd70/README.md#what-you-need).
4. Commit, then run `sh tools/iball-7271hd70/check.sh`. It builds your commit and compares the drivers with the original kernel. Every line has to say PASS, or your pull request says why not.
   With a tablet, also `tablet.py try out/zImage`, see [the tools](../tools/iball-7271hd70/README.md).
5. Open a pull request against `android-8.1` **of this repository**. GitHub may suggest the one it was forked from: change that at the top of the page. GitHub then builds and compares your change too.

**A good change**

- does one thing, and its title starts with the area: `gslx680: report the finger's size`;
- says what was tested, and on what. "It compiles" and "it works on my tablet" are both fine, as long as we know which one it is;
- doesn't guess voltages, pins or timings. A wrong one can damage a tablet. Say where the number comes from: a data sheet, or the tablet's original kernel;
- describes a repaired fault in [faults.md](../Documentation/iball-7271hd70/faults.md): what was seen, how to make it happen again, the cause;
- keeps the name of the author and the source, if the code comes from somewhere else. If it is already in Linux, start the title with `UPSTREAM:` and give the commit.

Your change will be under GPL 2.0, like the rest of Linux. Made with an AI tool? That's fine: say so, and be ready to answer questions about it.

## Before you post a log

Logs (`dmesg`, `logcat`) can contain your IMEI, serial number, phone number and Wi-Fi name. Read them first and take those out. Please never post a backup or a file from one.

Be kind, and assume the other person means well.
