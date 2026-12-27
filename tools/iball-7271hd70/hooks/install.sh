#!/bin/sh
# Turns the two hooks on for this clone, once.
set -e
cd "$(git rev-parse --show-toplevel)"
if other=$(git config core.hooksPath); then
	echo "your git takes its hooks from $other, so ours would never run. Nothing was changed: run check.sh before you push."; exit 0
fi
mkdir -p .git/hooks
for name in pre-commit pre-push; do
	[ ! -e ".git/hooks/$name" ] || [ -L ".git/hooks/$name" ] || { echo "you already have .git/hooks/$name: nothing was changed"; exit 1; }
	ln -sf "../../tools/iball-7271hd70/hooks/$name" ".git/hooks/$name"
done
echo "hooks are on: a quick look before each commit, the build and comparison before a push"
