#!/bin/sh
# Type-check every generated client namespace of the given providers (all if none):
# writes a throwaway program that imports each one and builds its struct, then runs
# `nomen check` on it. Tests only compile the namespaces they import.
#
#   scripts/check_clients.sh Github Anthropic
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"
prog=src/check_clients.nm
trap 'rm -f "$prog"' EXIT
if [ $# -gt 0 ]; then providers="$*"; else providers=$(cd src/Distilled && ls -d */ | tr -d /); fi
{
	echo "import System"
	echo "import Distilled"
	for p in $providers; do
		for f in src/Distilled/"$p"/*.nm src/Distilled/"$p"/*/*.nm; do
			[ -e "$f" ] || continue
			[ "$(basename "$f")" = Descriptors.nm ] && continue
			ns=$(dirname "${f#src/}" | sed 's|/|::|g')
			echo "import $ns"
		done
	done
	echo
	echo "pub func main = () {"
	for p in $providers; do
		for f in src/Distilled/"$p"/*.nm src/Distilled/"$p"/*/*.nm; do
			[ -e "$f" ] || continue
			struct=$(sed -n 's/^pub mv struct \([A-Za-z0-9_]*\) {.*/\1/p' "$f" | head -1)
			[ -n "$struct" ] || continue
			echo "	var v_$struct = $struct()"
			echo "	v_$struct.set(\"base_url\", \"https://smoke.test\")"
		done
	done
	echo "}"
} > "$prog"
out=$(nomen check --in "$prog" 2>&1 || true)
if echo "$out" | grep -q "^Error"; then
	echo "$out" | grep -A6 "^Error" | head -60
	exit 1
fi
echo "ok: $providers"
