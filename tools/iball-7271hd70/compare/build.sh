#!/bin/sh
# Builds the kernel: zImage, vmlinux and .config end up in OUT (default: out/). Needs GCC 4.9.3, see Dockerfile.
set -e
cd "$(dirname "$0")/../../.."
OUT=${OUT:-$PWD/out}
export ARCH=arm CROSS_COMPILE="${CROSS_COMPILE:-arm-none-eabi-}"
mkdir -p "$OUT/build" && echo '*' > "$OUT/.gitignore"
make O="$OUT/build" iball_7271hd70_defconfig
make O="$OUT/build" -j"$(nproc)" zImage
"${CROSS_COMPILE}strip" -g -o "$OUT/vmlinux" "$OUT/build/vmlinux"
cp "$OUT/build/arch/arm/boot/zImage" "$OUT/build/.config" "$OUT/"
