#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""List every GPIO a kernel sets up, and which function does it.

Shows at a glance when a driver still uses another board's pins. Reads the
disassembly only, so a pin number computed at run time is missed.

  pins.py VMLINUX        needs llvm-objdump on PATH
"""
import re
import subprocess
import sys
from collections import defaultdict

CALL = re.compile(r"<mt_set_gpio_(mode|dir|out|pull_\w+)>")
MOVE = re.compile(r"(r\d+), (?:#(-?\w+)|(r\d+))\s*(?:@.*)?$")
READS = ("str", "cmp", "cmn", "tst", "teq", "push", "stm")
SCRATCH = ("r0", "r1", "r2", "r3", "r12")

Uses = dict[int, dict[str, set[str]]]


def scan(listing: str) -> Uses:
    pins: Uses = defaultdict(lambda: defaultdict(set))
    function, regs = "", {}
    for line in listing.splitlines():
        if head := re.match(r"[0-9a-f]+ <(.+)>:", line):
            function, regs = head[1], {}
            continue
        fields = line.split("\t")
        if len(fields) < 2:
            continue
        op, operands = fields[1].strip(), fields[2].strip() if len(fields) > 2 else ""
        move = MOVE.match(operands)
        if op.startswith("bl"):
            call = CALL.search(operands)
            if call and "r0" in regs:
                pins[regs["r0"] & 0xFFFF][function].add(f"{call[1]}={regs.get('r1', '?')}")
            for name in SCRATCH:
                regs.pop(name, None)
        elif op in ("mov", "movw", "mvn", "movt") and move and move[2]:
            value = int(move[2], 0)
            if op == "movt":
                value = regs.get(move[1], 0) & 0xFFFF | value << 16
            regs[move[1]] = (~value if op == "mvn" else value) & 0xFFFFFFFF
        elif op == "mov" and move and move[3] in regs:
            regs[move[1]] = regs[move[3]]
        elif (target := re.match(r"(r\d+),", operands)) and not op.startswith(READS):
            regs.pop(target[1], None)
    return pins


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    listing = subprocess.run(["llvm-objdump", "-d", "--no-show-raw-insn", "--triple=armv7", sys.argv[1]],
                             capture_output=True, text=True, check=True).stdout
    for pin, uses in sorted(scan(listing).items()):
        if pin < 200:
            print(pin, "; ".join(f"{name}: {', '.join(sorted(what))}" for name, what in uses.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
