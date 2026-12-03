#!/usr/bin/env python3
"""Convert distilled-lua provider specs (providers/*.lua, plain Lua tables) to JSON.

Usage: scripts/providers_from_lua.py <distilled-lua>/providers providers/

The specs are data: `return { key = value, ... }` with strings, numbers, booleans and
nested tables. A table with only positional items becomes a JSON array.
"""
import json
import os
import re
import sys

TOKEN = re.compile(r"""
    (?P<ws>\s+|--\[\[.*?\]\]|--[^\n]*)
  | (?P<str>"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')
  | (?P<num>-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)
  | (?P<name>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<punct>[{}\[\]=,;])
""", re.X | re.S)


def tokens(src):
    pos = 0
    while pos < len(src):
        m = TOKEN.match(src, pos)
        if not m:
            raise SyntaxError("unexpected %r at %d" % (src[pos:pos + 20], pos))
        pos = m.end()
        kind = m.lastgroup
        if kind != "ws":
            yield kind, m.group(kind)


def unquote(s):
    body = s[1:-1]
    return bytes(body, "utf-8").decode("unicode_escape").encode("latin-1").decode("utf-8")


class Parser:
    def __init__(self, src):
        self.toks = list(tokens(src))
        self.i = 0

    def peek(self, k=0):
        return self.toks[self.i + k] if self.i + k < len(self.toks) else (None, None)

    def take(self, value=None):
        tok = self.toks[self.i]
        if value is not None and tok[1] != value:
            raise SyntaxError("expected %s, got %s" % (value, tok[1]))
        self.i += 1
        return tok

    def value(self):
        kind, text = self.peek()
        if text == "{":
            return self.table()
        self.take()
        if kind == "str":
            return unquote(text)
        if kind == "num":
            return float(text) if "." in text or "e" in text.lower() else int(text)
        if text in ("true", "false"):
            return text == "true"
        if text == "nil":
            return None
        raise SyntaxError("unsupported value %s" % text)

    def table(self):
        self.take("{")
        items, fields = [], {}
        while self.peek()[1] != "}":
            kind, text = self.peek()
            if kind == "name" and self.peek(1)[1] == "=":
                self.take()
                self.take("=")
                fields[text] = self.value()
            elif text == "[":
                self.take("[")
                key = self.value()
                self.take("]")
                self.take("=")
                fields[str(key)] = self.value()
            else:
                items.append(self.value())
            if self.peek()[1] in (",", ";"):
                self.take()
        self.take("}")
        if items and not fields:
            return items
        if items:
            fields["_items"] = items
        return fields


def convert(path):
    src = open(path).read()
    p = Parser(src)
    p.take("return")
    return p.value()


def main():
    src_dir, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    for name in sorted(os.listdir(src_dir)):
        if not name.endswith(".lua"):
            continue
        try:
            spec = convert(os.path.join(src_dir, name))
        except SyntaxError as e:
            print("skip %s: %s" % (name, e))
            continue
        with open(os.path.join(out_dir, name[:-4] + ".json"), "w") as f:
            json.dump(spec, f, indent="\t", sort_keys=True)
            f.write("\n")


if __name__ == "__main__":
    main()
