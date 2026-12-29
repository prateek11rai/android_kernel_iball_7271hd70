#!/bin/sh
# Builds the last commit in a container, then compares its drivers with the tablet's original kernel. Needs only Docker.
#   check.sh                 build and compare; the kernel ends up in out/zImage
#   check.sh --only-compare  compare out/vmlinux again
#   check.sh --last-commit   the same as check.sh, also when some changes aren't committed yet: they are not in it
#   check.sh STOCK.img       compare with iBall's own boot.img (Android 4.4): shows where the first difference is
set -e
cd "$(dirname "$0")/../.."
T=tools/iball-7271hd70
image() { docker build -q -t "iball-kernel-$1" --target "$1" $T/compare > out/image.log 2>&1 || { cat out/image.log >&2; exit 1; }; }
mkdir -p out && echo '*' > out/.gitignore
if [ "$1" = --only-compare ]; then shift; else
	if [ "$1" = --last-commit ]; then shift; else
		# netfilter: names that differ only in case, which always look changed on a Mac
		open=$({ git diff --name-only HEAD; git ls-files --others --exclude-standard -- '*.[chS]' '*Kconfig' '*Makefile'; } | grep -vE 'netfilter|\.md$|^\.github/' || true)
		[ -z "$open" ] || { echo "FAIL  not committed, so it would not be tested:"; echo "$open" | head -20; exit 1; }
	fi
	image build
	echo "building $(git log -1 --format='%h %s'); the log is out/build.log"
	# From git, not from the folder: a Mac mixes up files whose names differ only in upper and lower case.
	git archive HEAD | docker run --rm -i iball-kernel-build sh -c "mkdir /src && cd /src && tar xf - && \
		OUT=/out sh $T/compare/build.sh >&2 && tar cf - -C /out zImage vmlinux .config" > out/kernel.tar 2> out/build.log ||
		{ grep -nE 'error:|\*\*\*|undefined reference' out/build.log | head -20; echo "FAIL  the build"; exit 1; }
	tar xf out/kernel.tar -C out && rm out/kernel.tar
	echo "PASS  the build: out/zImage"
fi
image study
[ -n "$1" ] && cp "$1" out/stock.img || rm -f out/stock.img
tar --no-xattrs -cf - -C "$PWD/$T/compare" compare_drivers.py stock.json known.json -C "$PWD/$T/study" make_elf.py kallsyms.py -C "$PWD/out" vmlinux $([ -n "$1" ] && echo stock.img) |
	docker run --rm -i -w /work iball-kernel-study sh -c 'tar xf - && if [ -f stock.img ]; then
		python3 make_elf.py stock.img stock.elf && python3 compare_drivers.py stock.elf vmlinux; else
		python3 compare_drivers.py stock.json vmlinux; fi'
