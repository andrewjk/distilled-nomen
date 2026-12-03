#!/bin/sh
# Port providers one by one: generate, type-check every namespace, refresh and run the
# smoke tests, and commit each provider that passes. SMOKE=0 skips running the smoke
# tests (each run compiles the library, about a minute): run them per group afterwards. A provider that fails is moved to
# $FAILED_DIR (default build/failed/) with its log, and the run goes on.
#
#   scripts/port.sh hetzner posthog ...
#
# Providers already committed (src/Distilled/<Title> tracked by git) are skipped, so a
# run can be restarted.
set -u
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"
failed_dir=${FAILED_DIR:-build/failed}
mkdir -p "$failed_dir"
pascal() { echo "$1" | awk -F'[-_.]' '{ s=""; for (i=1;i<=NF;i++) s = s toupper(substr($i,1,1)) substr($i,2); print s }'; }
nomen build --release >/dev/null 2>&1

for pkg in "$@"; do
	provider="providers/$pkg.json"
	title=$(sed -n 's/^\t"title": "\(.*\)",*$/\1/p' "$provider" | head -1)
	type=$(pascal "$title")
	dir="src/Distilled/$type"
	if [ -n "$(git ls-files "$dir" | head -1)" ]; then
		echo "done $pkg"
		continue
	fi
	log="$failed_dir/$pkg.log"
	rm -rf "$dir"
	scripts/generate.sh "$pkg" > "$log" 2>&1
	if [ -z "$(find "$dir" -name '*.nm' 2>/dev/null | head -1)" ]; then
		rm -rf "$dir"
		echo "FAIL $pkg: generate"
		continue
	fi
	if ! scripts/check_clients.sh "$type" >> "$log" 2>&1; then
		rm -rf "$failed_dir/$type"
		mv "$dir" "$failed_dir/$type"
		python3 scripts/smoke_tests.py > /dev/null 2>&1
		echo "FAIL $pkg: check"
		continue
	fi
	python3 scripts/smoke_tests.py >> "$log" 2>&1
	first=$(echo "$type" | cut -c1 | tr 'A-Z' 'a-z')
	group=$(ls test/smoke_*.test.nm | while read -r f; do
		lo=$(basename "$f" | cut -d_ -f2); hi=$(basename "$f" | cut -d_ -f3 | cut -c1)
		if [ "$first" \> "$lo" ] || [ "$first" = "$lo" ]; then
			if [ "$first" \< "$hi" ] || [ "$first" = "$hi" ]; then echo "$f"; fi
		fi
	done)
	if [ "${SMOKE:-1}" = 1 ] && [ -n "$group" ] && grep -q "test_smoke_$(echo "$type" | tr 'A-Z' 'a-z') " "$group"; then
		if ! nomen test -f "$(basename "$group" .test.nm)" >> "$log" 2>&1; then
			rm -rf "$failed_dir/$type"
			mv "$dir" "$failed_dir/$type"
			python3 scripts/smoke_tests.py > /dev/null 2>&1
			echo "FAIL $pkg: smoke"
			continue
		fi
	fi
	git add "$dir" test/smoke_*.test.nm
	git commit -q -m "Feat: $title client" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
	echo "ok   $pkg ($(find "$dir" -name '*.nm' | wc -l | tr -d ' ') namespaces)"
done
