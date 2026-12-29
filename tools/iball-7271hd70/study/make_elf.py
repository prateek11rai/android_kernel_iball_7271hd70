#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Wrap a stock kernel image in an ELF with its symbols, so objdump and gdb can read it."""

import argparse
import struct
import sys
from pathlib import Path

from kallsyms import LOAD_ADDR, read_kernel, symbols

EHDR = "<16sHHIIIIIHHHHHH"
SHDR = "<10I"


def build_elf(kernel: bytes) -> bytes:
    strtab = bytearray(b"\0")
    symtab = bytearray(16)
    end = LOAD_ADDR + len(kernel)
    for address, kind, name in symbols(kernel):
        if not LOAD_ADDR <= address < end:
            continue
        is_func = kind in "tT"
        symtab += struct.pack("<IIIBBH", len(strtab), address, 0, 0x12 if is_func else 0x11, 0, 1)
        strtab += name.encode() + b"\0"
        if is_func and name in ("stext", "_stext"):
            symtab += struct.pack("<IIIBBH", len(strtab), address, 0, 0, 0, 1)
            strtab += b"$a\0"
    shstr = b"\0.kernel\0.symtab\0.strtab\0.shstrtab\0"
    text_off = 52
    sym_off = text_off + len(kernel) + (-(text_off + len(kernel)) % 4)
    str_off = sym_off + len(symtab)
    shs_off = str_off + len(strtab)
    shdr_off = shs_off + len(shstr) + (-(shs_off + len(shstr)) % 4)
    sections = [
        (0,) * 10,
        (1, 1, 7, LOAD_ADDR, text_off, len(kernel), 0, 0, 4, 0),
        (9, 2, 0, 0, sym_off, len(symtab), 3, 1, 4, 16),
        (17, 3, 0, 0, str_off, len(strtab), 0, 0, 1, 0),
        (25, 3, 0, 0, shs_off, len(shstr), 0, 0, 1, 0),
    ]
    ident = b"\x7fELF\x01\x01\x01" + bytes(9)
    out = bytearray(struct.pack(EHDR, ident, 2, 40, 1, LOAD_ADDR, 0, shdr_off, 0x05000000, 52, 0, 0, 40, 5, 4))
    out += kernel
    out += bytes(sym_off - len(out)) + symtab + strtab + shstr
    out += bytes(shdr_off - len(out))
    for section in sections:
        out += struct.pack(SHDR, *section)
    return bytes(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_bytes(build_elf(read_kernel(args.image)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
