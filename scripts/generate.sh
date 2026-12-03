#!/bin/sh
# Regenerate clients from models/ and providers/.
#
#   scripts/generate.sh            # every package that has models
#   scripts/generate.sh neon       # one package
#
# One model: src/Distilled/<Title>/<Title>.nm (struct <Title>). Several models (Hetzner,
# Posthog, ...): src/Distilled/<Title>/<Model>/<Model>.nm (struct <Title><Model>), one
# namespace per model so a program compiles only the services it imports.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"
nomen build --release >/dev/null
gen="$root/build/main"
pascal() { echo "$1" | awk -F'[-_.]' '{ s=""; for (i=1;i<=NF;i++) s = s toupper(substr($i,1,1)) substr($i,2); print s }'; }
if [ $# -gt 0 ]; then pkgs="$*"; else pkgs=$(ls models); fi
for pkg in $pkgs; do
	provider="providers/$pkg.json"
	[ -f "$provider" ] || { echo "skip $pkg: no $provider"; continue; }
	title=$(sed -n 's/^\t"title": "\(.*\)",*$/\1/p' "$provider" | head -1)
	type=$(pascal "$title")
	set -- models/"$pkg"/*.json
	if [ $# -eq 1 ]; then
		"$gen" "$1" "$provider" "$type" "src/Distilled/$type"
	else
		for model in "$@"; do
			name=$(pascal "$(basename "$model" .json)")
			"$gen" "$model" "$provider" "$type$name" "src/Distilled/$type/$name"
		done
	fi
done
