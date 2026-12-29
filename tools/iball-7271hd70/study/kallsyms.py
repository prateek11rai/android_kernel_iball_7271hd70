#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Recover the symbol table from a raw 32-bit ARM Linux 3.x kernel image."""

import argparse
import re
import struct
import sys
import zlib
from pathlib import Path

LOAD_ADDR = 0xC0008000


def read_kernel(path: Path) -> bytes:
    """Return the decompressed kernel from a boot image, zImage or raw Image."""
    data = path.read_bytes()
    pos = data.find(b"\x1f\x8b\x08")
    while pos != -1:
        try:
            out = zlib.decompressobj(31).decompress(data[pos:])
        except zlib.error:
            out = b""
        if b"Linux version " in out:
            return out
        pos = data.find(b"\x1f\x8b\x08", pos + 1)
    if b"Linux version " in data:
        return data
    raise ValueError(f"no Linux kernel found in {path}")


def _find_token_table(kernel: bytes) -> tuple[int, list[bytes]]:
    # The table holds 256 strings; the printable range maps mostly to itself.
    for match in re.finditer(rb"0\x001\x002\x003\x004\x005\x006\x007\x008\x009\x00", kernel):
        for start in range(match.start(), max(match.start() - 2048, 0), -1):
            if start % 4 or kernel[start - 1]:
                continue
            tokens = kernel[start : start + 8192].split(b"\0")[:256]
            if len(tokens) == 256 and tokens[0x30:0x3A] == [b"%d" % n for n in range(10)]:
                return start, tokens
    raise ValueError("kallsyms token table not found")


def _find_addresses(kernel: bytes, limit: int) -> tuple[int, int]:
    """Return the offset of kallsyms_addresses and the symbol count."""
    words = struct.unpack_from(f"<{limit // 4}I", kernel)
    best = (0, 0)
    run_start = 0
    for i in range(1, len(words)):
        rising = words[i] >= words[i - 1] and 0xC0000000 <= words[i - 1] < 0xC4000000
        if not rising:
            if i - run_start > best[1]:
                best = (run_start, i - run_start)
            run_start = i
    return best[0] * 4, best[1]


def symbols(kernel: bytes) -> list[tuple[int, str, str]]:
    """Return (address, type, name) for every symbol, in address order."""
    token_offset, tokens = _find_token_table(kernel)
    addr_offset, run = _find_addresses(kernel, token_offset)
    count_at = next(
        off
        for off in range(addr_offset + run * 4 - 64, addr_offset + run * 4 + 256, 4)
        if abs(struct.unpack_from("<I", kernel, off)[0] - run) < 64
    )
    count = struct.unpack_from("<I", kernel, count_at)[0]
    pos = count_at + 4
    while not kernel[pos]:
        pos += 1
    names: list[str] = []
    for _ in range(count):
        length = kernel[pos]
        names.append(b"".join(tokens[t] for t in kernel[pos + 1 : pos + 1 + length]).decode("ascii"))
        pos += 1 + length
    end = addr_offset + run * 4
    while struct.unpack_from("<I", kernel, end - 4)[0] < 0xC0000000:
        end -= 4
    addresses = struct.unpack_from(f"<{count}I", kernel, end - count * 4)
    return [(a, n[0], n[1:]) for a, n in zip(addresses, names)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--grep", default="", help="only names matching this regular expression")
    args = parser.parse_args()
    for address, kind, name in symbols(read_kernel(args.image)):
        if re.search(args.grep, name):
            print(f"{address:08x} {kind} {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
