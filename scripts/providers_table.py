#!/usr/bin/env python3
"""Rewrite README.md's Providers table from the generated clients in src/Distilled."""
import json
import pathlib
import re

root = pathlib.Path(__file__).resolve().parent.parent
dist = root / "src" / "Distilled"
titles = {}
for spec in (root / "providers").glob("*.json"):
    p = json.loads(spec.read_text())
    if "title" in p:
        titles[re.sub(r"[^A-Za-z0-9]", "", "".join(w[:1].upper() + w[1:] for w in re.split(r"[-_.]", p["title"])))] = p["title"]
rows = []
total = 0
for d in sorted(dist.iterdir(), key=lambda x: x.name.lower()):
    if not d.is_dir():
        continue
    files = list(d.glob("*.nm")) + list(d.glob("*/*.nm"))
    ops = sum(len(re.findall(r"^func \w+_op_\w+ = \(out Operation\)", f.read_text(), re.M)) for f in files)
    if ops == 0:
        continue
    total += ops
    services = len([x for x in d.iterdir() if x.is_dir()])
    ns = f"`Distilled::{d.name}`" if services == 0 else f"`Distilled::{d.name}::*`, {services} services"
    rows.append(f"| {titles.get(d.name, d.name)} | [{ns}](src/Distilled/{d.name}/README.md) | {ops:,} |")
table = "| Provider | Namespace | Operations |\n| --- | --- | --- |\n" + "\n".join(rows)
readme = root / "README.md"
text = readme.read_text()
start = text.index("## Providers")
end = text.index("## Development")
section = (
    "## Providers\n\n"
    f"{len(rows)} providers, {total:,} operations.\n\n"
    f"{table}\n\n"
    "Coinbase signs its JWTs with EC (ES256) API keys only: Distilled also takes Ed25519\n"
    "(EdDSA) keys, which Nomen's `System::Crypto` does not have yet.\n\n"
)
readme.write_text(text[:start] + section + text[end:])
print(f"{len(rows)} providers, {total} operations")
