#!/bin/sh
# Refresh models/<pkg>/*.json from Distilled (the vendor/distilled submodule).
#
#   scripts/models.sh neon hetzner     # convert and copy these packages
#   scripts/models.sh --no-convert neon  # copy what .generated-specs already has
#
# Converting needs Node and pnpm: the package's dependencies are installed in the
# submodule, its spec mirror is fetched (a git submodule of Distilled), and its
# scripts/convert.ts writes packages/<pkg>/.generated-specs/*.json.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
distilled="$root/vendor/distilled"
convert=1
if [ "${1:-}" = "--no-convert" ]; then
	convert=0
	shift
fi
[ $# -gt 0 ] || { echo "usage: $0 [--no-convert] <package> ..." >&2; exit 2; }
git -C "$root" submodule update --init --depth 1 vendor/distilled
for pkg in "$@"; do
	dir="$distilled/packages/$pkg"
	[ -d "$dir" ] || { echo "skip $pkg: no package $dir" >&2; continue; }
	if [ "$convert" = 1 ]; then
		(cd "$distilled" && pnpm install --filter "@distilled.cloud/$pkg...")
		(cd "$dir" && pnpm run specs:fetch && pnpm run convert)
	fi
	out="$root/models/$(echo "$pkg" | tr - _)"
	mkdir -p "$out"
	count=0
	for f in "$dir"/.generated-specs/*.json; do
		[ -e "$f" ] || continue
		cp "$f" "$out/"
		count=$((count + 1))
	done
	# S3 ships no spec of its own: its model is the AWS package's s3.json.
	if [ "$pkg" = s3 ] && [ "$count" = 0 ] && [ -e "$distilled/packages/aws/.generated-specs/s3.json" ]; then
		cp "$distilled/packages/aws/.generated-specs/s3.json" "$out/"
		count=1
	fi
	# GraphQL providers (linear, railway, expo-eas): scripts/graphql_gen.py reads this.
	for f in "$dir"/.generated-graphql/*.json; do
		[ -e "$f" ] || continue
		cp "$f" "$out/$(basename "$out").graphql.json"
		count=$((count + 1))
	done
	echo "$pkg: $count model(s) -> ${out#$root/}"
done
