#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Run the original drivers and ours in a small ARM interpreter and compare what they do to the hardware.

  compare_drivers.py stock.json VMLINUX   with the recorded results of the original kernel
  compare_drivers.py STOCK.elf VMLINUX    with the original kernel itself, wrapped by make_elf.py

Recorded are pins, I2C, power chip and register writes, and delays. Reads are answered with all zeros, then with
all ones, so that every changed bit shows up in a write. Needs llvm-objdump on PATH.
"""

import argparse
import hashlib
import json
import re
import struct
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

OBJDUMP = "llvm-objdump"
STACK_TOP = 0x7F000000
STOP = 0xDEAD0000
SCRATCH = 0x70000000
MASK = 0xFFFFFFFF
CONDITIONS = ("eq", "ne", "hs", "lo", "hi", "ls", "ge", "lt", "gt", "le", "mi", "pl")
REGS = {f"r{i}": i for i in range(16)} | {"r11": 11, "r12": 12, "sp": 13, "lr": 14, "pc": 15}
Event = tuple[str | int, ...]


@dataclass
class Elf:
    data: bytes
    sections: list[tuple[int, int, int]] = field(default_factory=list)
    symbols: dict[str, int] = field(default_factory=dict)
    names: dict[int, list[str]] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> "Elf":
        data = path.read_bytes()
        elf = cls(data)
        shoff = struct.unpack_from("<I", data, 32)[0]
        count = struct.unpack_from("<H", data, 48)[0]
        headers = [struct.unpack_from("<10I", data, shoff + 40 * i) for i in range(count)]
        for _, kind, flags, addr, off, size, link, *_ in headers:
            if kind == 1 and flags & 2:
                elf.sections.append((addr, off, size))
            if kind != 2:
                continue
            strings = headers[link][4]
            for i in range(0, size, 16):
                name, value, _, info, _, _ = struct.unpack_from("<IIIBBH", data, off + i)
                if info & 0xF > 2:
                    continue
                start = strings + name
                text = data[start : data.index(b"\0", start)].decode()
                elf.symbols.setdefault(text, value)
                elf.names.setdefault(value, []).append(text)
        return elf

    def read(self, address: int) -> int:
        for start, off, size in self.sections:
            if start <= address < start + size:
                return self.data[off + address - start]
        return 0


class Machine:
    """Enough ARM to run straight-line driver code; anything unknown raises."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.elf = Elf.load(path)
        self.code: dict[int, tuple[str, str]] = {}
        self.reset()

    def reset(self) -> None:
        self.memory: dict[int, int] = {}
        self.regs = [0] * 16
        self.events: list[Event] = []
        self.i2c: dict[int, int] = {}
        self.less = self.equal = self.carry = self.negative = False

    def _decode(self, address: int) -> tuple[str, str]:
        if address not in self.code:
            end = address + 4096
            command = [OBJDUMP, "-d", "--no-show-raw-insn", "--triple=armv7", f"--start-address={address}"]
            output = subprocess.run([*command, f"--stop-address={end}", str(self.path)], capture_output=True, text=True, check=True).stdout
            for line in output.splitlines():
                match = re.match(r"\s*([0-9a-f]+):\s+(\S+)\s*(.*)", line)
                if match:
                    self.code.setdefault(int(match[1], 16), (match[2], match[3].split("@")[0].split("<")[0].strip()))
        return self.code[address]

    def load(self, address: int, size: int) -> int:
        return sum(self.memory.get(address + i, self.elf.read(address + i) if address + i not in self.memory else 0) << 8 * i for i in range(size))

    def store(self, address: int, value: int, size: int) -> None:
        if 0xF0000000 <= address < 0xF9000000:
            self.events.append(("mmio", address, value & (1 << 8 * size) - 1))
        for i in range(size):
            self.memory[address + i] = value >> 8 * i & 0xFF

    def value(self, text: str) -> int:
        """Second operand: immediate, register, or register with a constant or register shift."""
        parts = [p.strip() for p in text.split(",")]
        base = int(parts[0][1:], 0) & MASK if parts[0].startswith("#") else self.regs[REGS[parts[0]]]
        if len(parts) == 1:
            return base
        kind, amount_text = parts[1].split()
        amount = int(amount_text[1:], 0) if amount_text.startswith("#") else self.regs[REGS[amount_text]] & 0xFF
        return self._shift(kind, base, amount)

    @staticmethod
    def _shift(kind: str, base: int, amount: int) -> int:
        if kind == "lsl":
            return base << amount & MASK
        if kind == "lsr":
            return base >> amount
        if kind == "asr":
            return (base - (base >> 31 << 32)) >> amount & MASK
        if kind == "ror":
            return (base >> amount | base << (32 - amount)) & MASK
        raise NotImplementedError(kind)

    def holds(self, condition: str) -> bool:
        table = {
            "eq": self.equal, "ne": not self.equal, "hs": self.carry, "lo": not self.carry,
            "hi": self.carry and not self.equal, "ls": not self.carry or self.equal,
            "ge": not self.less, "lt": self.less, "gt": not self.less and not self.equal,
            "le": self.less or self.equal, "mi": self.negative, "pl": not self.negative,
        }  # fmt: skip
        return table[condition]

    def flags(self, left: int, right: int) -> None:
        signed_left, signed_right = left - (left >> 31 << 32), right - (right >> 31 << 32)
        self.less, self.equal = signed_left < signed_right, left == right
        self.carry, self.negative = left >= right, bool((left - right) & 0x80000000)

    def call(self, name: str, *args: int) -> list[Event]:
        self.regs[:4] = [*args, 0, 0, 0, 0][:4]
        self.regs[13], self.regs[14] = STACK_TOP, STOP
        address = self.elf.symbols[name]
        for _ in range(2_000_000):
            if address == STOP:
                return self.events
            address = self._step(address)
        raise RuntimeError(f"{name} did not return")

    def _step(self, address: int) -> int:
        for name in self.elf.names.get(address, []):
            if name in HOOKS:
                self.regs[0] = HOOKS[name](self) & MASK
                return self.regs[14]
        op, operands = self._decode(address)
        self.regs[15] = address + 8
        base, condition = self._split(op)
        if condition and not self.holds(condition):
            return address + 4
        return self._execute(base, operands, address)

    @staticmethod
    def _split(op: str) -> tuple[str, str]:
        if op in ("bl", "bls", "blt", "ble", "blo", "blx", "bic", "bics", "teq", "movs", "subs", "adds", "ands", "lsls", "lsrs", "mls", "muls", "adcs", "rsbs", "orrs"):
            return ("b", op[1:]) if op in ("bls", "blt", "ble", "blo") else (op, "")
        for condition in CONDITIONS:
            if op.endswith(condition) and len(op) > 2 - (op[0] == "b"):
                return op[: -len(condition)], condition
        return op, ""

    def _execute(self, op: str, operands: str, address: int) -> int:
        following = address + 4
        if op in ("b", "bl"):
            if op == "bl":
                self.regs[14] = following
            return int(operands.split()[0].lstrip("#"), 0) & MASK
        if op in ("bx", "blx"):
            target = self.regs[REGS[operands]]
            if op == "blx":
                self.regs[14] = following
            return target
        if op in ("push", "pop", "ldm", "stm", "stmib", "ldmib"):
            return self._multiple(op, operands, following)
        if op.startswith(("ldr", "str")):
            return self._transfer(op, operands, following)
        if op in ("dsb", "dmb", "isb", "nop", "pld", "mcr"):
            return following
        if op in ("umull", "smull"):
            low, high, left, right = (REGS[p.strip()] for p in operands.split(","))
            product = self._wide(op, self.regs[left]) * self._wide(op, self.regs[right])
            self.regs[low], self.regs[high] = product & MASK, product >> 32 & MASK
            return following
        return self._arithmetic(op, operands, following)

    def _multiple(self, op: str, operands: str, following: int) -> int:
        listing = operands[operands.index("{") + 1 : operands.index("}")]
        numbers = sorted(n for part in listing.split(",") for n in self._range(part.strip()))
        base_text = "sp!" if op in ("push", "pop") else operands.split(",")[0]
        base = REGS[base_text.rstrip("!")]
        start = self.regs[base] - 4 * len(numbers) if op == "push" else self.regs[base] + 4 * op.endswith("ib")
        final = self.regs[base] + (4 * len(numbers) if op != "push" else -4 * len(numbers))
        if op == "push" or op.startswith("stm"):
            for i, number in enumerate(numbers):
                self.store(start + 4 * i, self.regs[number], 4)
            self.regs[base] = final if base_text.endswith("!") else self.regs[base]
            return following
        loaded = [self.load(start + 4 * i, 4) for i in range(len(numbers))]
        if base_text.endswith("!"):
            self.regs[base] = final
        for number, value in zip(numbers, loaded, strict=True):
            self.regs[number] = value
        return self.regs[15] if 15 in numbers else following

    @staticmethod
    def _wide(op: str, value: int) -> int:
        return value - (value >> 31 << 32) if op == "smull" else value

    @staticmethod
    def _range(part: str) -> range:
        first, _, last = part.partition("-")
        return range(REGS[first], REGS[last or first] + 1)

    def _transfer(self, op: str, operands: str, following: int) -> int:
        match = re.match(r"(\w+), (?:(\w+), )?\[(\w+)(?:, (.+?))?\](!?)(?:, (.+))?$", operands)
        if not match:
            raise NotImplementedError(f"{op} {operands}")
        target, second, base, offset, writeback, post = match.groups()
        delta = self._offset(offset)
        address = self.regs[REGS[base]] + delta & MASK
        if REGS[base] == 15:
            address &= ~3
        size = {"b": 1, "h": 2, "d": 8}.get(op[3:].removeprefix("s"), 4)
        number = REGS[target]
        if op.startswith("str"):
            if size == 8:
                self.store(address, self.regs[number], 4)
                self.store(address + 4, self.regs[number + 1], 4)
            else:
                self.store(address, self.regs[number], size)
        elif size == 8:
            self.regs[number], self.regs[number + 1] = self.load(address, 4), self.load(address + 4, 4)
        else:
            value = self.load(address, size)
            if op[3:].startswith("s") and value >> 8 * size - 1:
                value |= MASK << 8 * size & MASK
            self.regs[number] = value
        if writeback:
            self.regs[REGS[base]] = address
        elif post:
            self.regs[REGS[base]] = address + self._offset(post) & MASK
        return self.regs[15] if number == 15 and op.startswith("ldr") else following

    def _offset(self, text: str | None) -> int:
        if not text:
            return 0
        return -self.value(text[1:]) if text.startswith("-") else self.value(text)

    def _arithmetic(self, op: str, operands: str, following: int) -> int:
        parts = [p.strip() for p in operands.split(",", 1)]
        if op in ("cmp", "cmn", "tst"):
            left, right = self.regs[REGS[parts[0]]], self.value(parts[1])
            if op == "tst":
                self.equal, self.negative = not left & right, bool(left & right & 0x80000000)
            else:
                self.flags(left, right if op == "cmp" else -right & MASK)
            return following
        number = REGS[parts[0]]
        result = self._compute(op.removesuffix("s") if op not in ("mls",) else op, number, parts[1])
        if op.endswith("s") and op != "mls":
            first = parts[1].split(",")[0].strip()
            if op in ("subs", "rsbs"):
                pair = self.regs[REGS[first]], self.value(parts[1].split(",", 1)[1].strip())
                self.flags(*(pair if op == "subs" else pair[::-1]))
            else:
                self.equal, self.negative = result == 0, bool(result & 0x80000000)
        self.regs[number] = result
        return result if number == 15 else following

    def _compute(self, op: str, number: int, rest: str) -> int:
        if op in ("mov", "movw"):
            return self.value(rest)
        if op == "mvn":
            return ~self.value(rest) & MASK
        if op == "movt":
            return self.regs[number] & 0xFFFF | self.value(rest) << 16
        parts = [p.strip() for p in rest.split(",")]
        if op == "bfc":
            return self.regs[number] & ~((1 << int(parts[1][1:], 0)) - 1 << int(parts[0][1:], 0))
        first = self.regs[REGS[parts[0]]]
        if op == "ubfx":
            return first >> int(parts[1][1:], 0) & (1 << int(parts[2][1:], 0)) - 1
        if op == "bfi":
            low, width = int(parts[1][1:], 0), int(parts[2][1:], 0)
            field_mask = (1 << width) - 1 << low
            return self.regs[number] & ~field_mask | first << low & field_mask
        if op == "clz":
            return 32 - first.bit_length()
        if op == "sxtb":
            return (first & 0xFF ^ 0x80) - 0x80 & MASK
        if op == "sxth":
            return (first & 0xFFFF ^ 0x8000) - 0x8000 & MASK
        if op in ("uxtb", "uxth"):
            return first & (0xFF if op == "uxtb" else 0xFFFF)
        if op in ("mul", "mla"):
            return first * self.regs[REGS[parts[1]]] + (self.regs[REGS[parts[2]]] if op == "mla" else 0) & MASK
        if op in ("lsl", "lsr", "asr", "ror"):
            return self._shift(op, first, self.value(parts[1]) & 0xFF)
        second = self.value(rest.split(",", 1)[1].strip()) if len(parts) > 1 else self.value(parts[0])
        results = {
            "add": first + second, "sub": first - second, "rsb": second - first,
            "adc": first + second + self.carry, "orr": first | second, "and": first & second, "bic": first & ~second, "eor": first ^ second,
        }  # fmt: skip
        if op not in results:
            raise NotImplementedError(f"{op} {rest}")
        return results[op] & MASK


def record(kind: str, count: int, *masks: int) -> Callable[[Machine], int]:
    def hook(machine: Machine) -> int:
        args = machine.regs[:count]
        machine.events.append((kind, *(a & (masks[i] if i < len(masks) else MASK) for i, a in enumerate(args))))
        return 0

    return hook


def bridge_read(machine: Machine) -> int:
    register, pointer = machine.regs[0], machine.regs[1]
    machine.store(pointer, machine.i2c.get(register, READBACK), 4)
    return 0


def bridge_write(machine: Machine) -> int:
    machine.i2c[machine.regs[0]] = machine.regs[1]
    machine.events.append(("write", machine.regs[0], machine.regs[1]))
    return 0


def smbus_write(machine: Machine) -> int:
    register, length, pointer = machine.regs[1:4]
    machine.events.append(("touch", register & 0xFF, bytes(machine.load(pointer + i, 1) for i in range(length)).hex()))
    return 0


def memzero(machine: Machine) -> int:
    pointer, length = machine.regs[0], machine.regs[1]
    for i in range(length):
        machine.memory[pointer + i] = 0
    return pointer


def memset(machine: Machine) -> int:
    pointer, byte, length = machine.regs[:3]
    for i in range(length):
        machine.memory[pointer + i] = byte & 0xFF
    return pointer


def silent(_: Machine) -> int:
    return 0


def text(machine: Machine, address: int) -> bytes:
    letters = bytearray()
    while letter := machine.load(address + len(letters), 1):
        letters.append(letter)
    return bytes(letters)


def compare_text(machine: Machine) -> int:
    return int(text(machine, machine.regs[0]) != text(machine, machine.regs[1]))


def supply(kind: str, count: int) -> Callable[[Machine], int]:
    def hook(machine: Machine) -> int:
        machine.events.append((kind, *machine.regs[:count]))
        return 1

    return hook


def busy_wait(machine: Machine) -> int:
    """Waits in a row count as one, whatever loop they come from."""
    microseconds = machine.regs[0] // UNITS_PER_MICROSECOND
    if machine.events and machine.events[-1][0] == "wait":
        microseconds += int(machine.events.pop()[1])
    machine.events.append(("wait", microseconds))
    return 0


def sensor_write(machine: Machine) -> int:
    pointer, length, address = machine.regs[:3]
    machine.events.append(("sensor", address, bytes(machine.load(pointer + i, 1) for i in range(length)).hex()))
    return 0


# What the camera chips answer: the registers with their identity; every other one reads 0.
SENSOR_REGISTERS = {(0x78, 0xF0): 0x20, (0x78, 0xF1): 0x35, (0x62, 0x00): 0xC0}


def sensor_read(machine: Machine) -> int:
    register, answer, address = machine.load(machine.regs[0], 1), machine.regs[2], machine.load(machine.regs[13], 4)
    machine.store(answer, SENSOR_REGISTERS.get((address & 0xFE, register), 0), 1)
    return 0


def charger_command(machine: Machine) -> int:
    command, pointer = machine.regs[:2]
    machine.events.append(("charger chip", command, machine.load(pointer, 4) if pointer else 0))
    return 0


READBACK = 0xFFFFFFFF
UNITS_PER_MICROSECOND = 107374  # of __const_udelay with HZ=100
UDELAY, MDELAY = SCRATCH + 0x1000, SCRATCH + 0x1010
CHARGER_CHIP = SCRATCH + 0x1020
CHARGER_TYPE = 0x4C  # inside BMT_status
GPIO_PIN = 0x7FFFFFFF
HOOKS: dict[str, Callable[[Machine], int]] = {
    "mt_set_gpio_mode": record("mode", 2, GPIO_PIN),
    "mt_set_gpio_dir": record("dir", 2, GPIO_PIN),
    "mt_set_gpio_out": record("out", 2, GPIO_PIN),
    "mt_set_gpio_pull_enable": record("pull", 2, GPIO_PIN),
    "mt_set_gpio_pull_select": record("pull-to", 2, GPIO_PIN),
    "pmic_config_interface": record("pmic", 4),
    "mt8193_i2c_read": bridge_read,
    "mt8193_i2c_write": bridge_write,
    "i2c_smbus_write_i2c_block_data": smbus_write,
    "i2c_smbus_read_i2c_block_data": silent,
    "msleep": record("msleep", 1),
    "printk": silent,
    "_raw_spin_lock": silent,
    "_raw_spin_unlock": silent,
    "gsl_DataInit": silent,
    "strcmp": compare_text,
    "hwPowerOn": supply("supply", 2),
    "hwPowerDown": supply("supply-off", 1),
    "__const_udelay": busy_wait,
    "__loop_const_udelay": busy_wait,
    "__xlog_printk": silent,
    "iWriteRegI2C": sensor_write,
    "iReadRegI2C": sensor_read,
    "__memzero": memzero,
    "memset": memset,
    "test_charger": charger_command,
}


def run(machine: Machine, name: str, *args: int, utilities: str | None = None, readback: int = MASK) -> list[Event]:
    global READBACK
    READBACK = readback
    machine.reset()
    if utilities:
        machine.elf.names[UDELAY], machine.elf.names[MDELAY] = ["test_udelay"], ["test_mdelay"]
        machine.memory.clear()
        for offset, target in ((0xC, UDELAY), (0x10, MDELAY)):
            machine.store(SCRATCH + offset, target, 4)
        table = machine.elf.symbols[utilities] if utilities in machine.elf.symbols else int(utilities, 0)
        for i in range(80):
            machine.memory[table + i] = machine.memory.get(SCRATCH + i, 0)
    return list(machine.call(name, *args))


HOOKS["test_udelay"] = record("udelay", 1)
HOOKS["test_mdelay"] = record("mdelay", 1)


def panel_parameters(machine: Machine) -> list[Event]:
    run(machine, "lcm_get_params", SCRATCH)
    # Offset 4 is the control link: stock names one it never uses, the port says none.
    return [("param", offset, value) for offset in range(0, 536, 4)
            if offset != 4 and (value := machine.load(SCRATCH + offset, 4))]


def camera_power(machine: Machine, sensor: str, position: int, on: bool) -> list[Event]:
    machine.reset()
    for i, letter in enumerate(sensor.encode() + b"\0"):
        machine.memory[SCRATCH + i] = letter
    return list(machine.call("kdCISModulePowerOn", position, SCRATCH, on, SCRATCH))


# Where MediaTek's description of a camera moved to between iBall's kernel and ours: (stock offset, ours, bytes).
CAMERA_INFO = ((0, 0, 17), (0x18, 0x18, 0x20), (0x38, 0x40, 8), (0x40, 0x5C, 6), (0x46, 0x62, 10))


def camera(machine: Machine, name: str, ours: bool) -> list[Event]:
    """Every register a camera driver writes and every value it reports, over all its functions and settings."""
    night = {"GC2035": "GC2035_night_mode", "GC0329": "GC0329NightMode"}[name]
    prefix = "GC2035MIPI" if ours and name == "GC2035" else name
    window, config, result = SCRATCH, SCRATCH + 0x100, SCRATCH + 0x400
    calls: list[tuple[str, tuple[int, ...]]] = [("Open", ()), ("Preview", (window, config)), ("Capture", (window, config))]
    calls += [(night.removeprefix(name), (on,)) for on in (0, 1)]
    calls += [(f"_set_param_{kind}", (value,)) for kind in ("wb", "effect", "banding", "exposure") for value in range(16)]
    steps: list[Event] = []
    for function, args in calls:
        machine.reset()
        found = list(machine.call(prefix + function, *args))
        steps += [(function, *args[: len(args) if len(args) == 1 else 0]), *found, ("returns", machine.regs[0])]
    machine.reset()
    machine.call(prefix + "GetResolution", result)
    steps += [("size", i, machine.load(result + 2 * i, 2)) for i in range(6)]
    for scenario in range(3):
        machine.reset()
        machine.call(prefix + "GetInfo", scenario, result, result + 0x400)
        steps += [("info", scenario, there + i, machine.load(result + (here if ours else there) + i, 1))
                  for there, here, length in CAMERA_INFO for i in range(length)]
    return steps


def charging(machine: Machine, status: int, control: int) -> list[Event]:
    """Current and highest voltage for every kind of charger. Too high a voltage harms the battery."""
    steps: list[Event] = []
    for charger in range(8):
        machine.reset()
        machine.elf.names[CHARGER_CHIP] = ["test_charger"]
        machine.store(control, CHARGER_CHIP, 4)
        machine.store(status + CHARGER_TYPE, charger, 4)
        steps += [("charger", charger), *machine.call("pchr_turn_on_charging")]
    return steps


def battery(machine: Machine) -> list[Event]:
    """What the battery holds, and which voltage and resistance mean how much of it is used."""
    steps: list[Event] = []
    for name in ("fgauge_get_Q_max", "fgauge_get_Q_max_high_current"):
        for degrees in (-20, -10, 0, 10, 25, 40, 50, 60):
            machine.reset()
            machine.call(name, degrees & MASK)
            steps.append((name, degrees, machine.regs[0]))
    for name, count in (("fgauge_get_profile", "fgauge_get_saddles"), ("fgauge_get_profile_r_table", "fgauge_get_saddles_r_table")):
        machine.reset()
        machine.call(count)
        rows = machine.regs[0]
        for degrees in (110, 0, 25, 50):
            machine.reset()
            machine.call(name, degrees)
            steps += [(name, degrees, row, machine.load(machine.regs[0] + 8 * row, 4), machine.load(machine.regs[0] + 8 * row + 4, 4)) for row in range(rows)]
    return steps


def speeds(machine: Machine) -> list[Event]:
    """The processor's tables of speeds and voltages."""
    tables = []
    for name in ("mt6582_freqs_e1", *(f"mt6582_freqs_e1_{i}" for i in range(1, 7))):
        start, size = machine.elf.symbols[name], 32 if name[-2:] in ("_5", "_6") else 40
        tables.append((name, bytes(machine.elf.read(start + i) for i in range(size)).hex()))
    return tables


def measure(machine: Machine, ours: bool) -> dict[str, list[Event]]:
    """Everything a kernel does, by title. The original kernel and ours name a few functions differently."""
    symbols = machine.elf.symbols
    found = {"panel parameters": panel_parameters(machine)}
    # Ours uses one function for both power-up paths.
    for name in ("lcm_init", "lcm_suspend", "lcm_resume"):
        target = "lcm_init" if ours and name == "lcm_resume" else name
        for readback in (0, MASK):
            found[f"{name}, registers reading {readback:#x}"] = run(
                machine, target, utilities="lcm_util" if ours else "0xc0cfa508", readback=readback)
    found["pixel clock setup"] = run(machine, "DPI_Init_PLL", 0x20000000, 0, 0)
    found["touch start-up and firmware"] = run(machine, "gsl_chip_init" if ours else "init_chip")
    for sensor in ("ov5648mipi", "gc0329yuv", "gc2035mipiyuv", "sp2529mipiyuv"):
        # Main and front position, each switched on and off.
        found[f"camera power, {sensor}"] = [
            step for position in (1, 2) for on in (True, False) for step in camera_power(machine, sensor, position, on)]
    for sensor in ("GC2035", "GC0329"):
        found[f"camera driver, {sensor}"] = camera(machine, sensor, ours)
    status, control = (symbols["BMT_status"], symbols["battery_charging_control"]) if ours else (0xC0C96880, 0xC0C969EC)
    found["charging current and voltage"] = charging(machine, status, control)
    found["battery size and voltages"] = battery(machine)
    return found


def digest(steps: list[Event]) -> dict[str, str | int]:
    return {"steps": len(steps), "sha256": hashlib.sha256(repr(steps).encode()).hexdigest()}


def compare(title: str, stock: list[Event], ported: list[Event]) -> bool:
    if stock == ported:
        print(f"PASS  {title}: {len(stock)} identical steps")
        return True
    print(f"DIFF  {title}: stock {len(stock)} steps, ported {len(ported)}")
    for i in range(max(len(stock), len(ported))):
        left = stock[i] if i < len(stock) else None
        right = ported[i] if i < len(ported) else None
        if left != right:
            print(f"      first difference at step {i}: stock {left}, ported {right}")
            break
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stock", type=Path)
    parser.add_argument("ported", type=Path)
    parser.add_argument("--record", type=Path, help="when all is equal, write the recorded results")
    args = parser.parse_args()
    machine = Machine(args.ported)
    ported, tables = measure(machine, True), speeds(machine)
    title = "processor speeds and voltages"
    if args.stock.suffix == ".json":
        recorded = json.loads(args.stock.read_text())
        # Different on purpose: {"name of the check": {"ours": "checksum", "reason": "..."}}
        known: dict[str, dict[str, str]] = json.loads(args.stock.with_name("known.json").read_text())
        results = []
        for name, steps in (ported | {title: tables}).items():
            ours = digest(steps)
            checksum = str(ours["sha256"])
            same = recorded.get(name) == ours
            meant = known.get(name, {}).get("ours") == checksum
            print(f"{'PASS' if same else 'KNOWN' if meant else 'DIFF'}  {name}: {len(steps)} steps, {'as' if same else 'not as'} in the original kernel"
                  + ("" if same else f", on purpose: {known[name]['reason']}" if meant else f" (ours: {checksum})"))
            results.append(same or meant)
        if not all(results):
            print("Run it with the original boot.img to see where they differ.")
        return 0 if all(results) else 1
    original = Machine(args.stock)
    stock = measure(original, False)
    results = [compare(name, stock[name], ported[name]) for name in ported]
    # The original kernel has no names for its tables, so look for ours in it.
    missing = [name for name, data in tables if bytes.fromhex(str(data)) not in original.elf.data]
    print(f"DIFF  {title}: not in the original kernel: {', '.join(map(str, missing))}" if missing
          else f"PASS  {title}: {len(tables)} identical tables")
    if missing or not all(results):
        return 1
    if args.record:
        args.record.write_text(json.dumps({name: digest(steps) for name, steps in (ported | {title: tables}).items()}, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
