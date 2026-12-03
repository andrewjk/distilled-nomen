#!/usr/bin/env python3
"""Generate a GraphQL client (src/Distilled/<Title>/<Title>.nm) from a Distilled GraphQL model.

    python3 scripts/graphql_gen.py linear

Reads models/<pkg>/<pkg>.graphql.json (Distilled's `.generated-graphql/<name>.json`, copied
there by scripts/models.sh) and providers/<pkg>.json (its `graphql` transport block).

Every root field becomes a method that sends a fixed document: its arguments are declared as
variables (the input's keys, as GraphQL names them) and its selection is the type's scalar
fields (connections select `nodes { ... } pageInfo { hasNextPage endCursor }` and get a
`<name>_pages` traversal). Roots that only group other fields (Expo's `account { byName }`)
get one method per grouped field. `run(document, variables)` sends any other document.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CATEGORIES = {
    "auth": "AUTH_ERROR",
    "badRequest": "BAD_REQUEST_ERROR",
    "conflict": "CONFLICT_ERROR",
    "notFound": "NOT_FOUND_ERROR",
    "quota": "QUOTA_ERROR",
    "server": "SERVER_ERROR",
    "throttling": "THROTTLING_ERROR",
}
RESERVED = {
    "and", "as", "break", "case", "const", "continue", "else", "enum", "false", "for", "func",
    "if", "import", "in", "is", "match", "mv", "null", "of", "or", "out", "pub", "ref", "return",
    "self", "struct", "switch", "trait", "true", "type", "var", "view", "while", "run", "set",
    "next_page", "collect", "client",
}
MAX_DEPTH = 2


def snake(name):
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", s)
    s = re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_").lower()
    if s in RESERVED:
        s += "_"
    return s


def pascal(name):
    return "".join(p[:1].upper() + p[1:] for p in re.split(r"[-_.]", name) if p)


def quote(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def comment(text, indent):
    text = (text or "").replace("*/", "* /").strip()
    if not text:
        return ""
    lines = [indent + "/**"]
    for para in text.splitlines():
        lines.append((indent + " * " + para).rstrip())
    lines.append(indent + " **/")
    return "\n".join(lines) + "\n"


def base_type(t):
    return t.replace("!", "").replace("[", "").replace("]", "")


class Model:
    def __init__(self, model):
        self.types = model["types"]

    def kind(self, name):
        return self.types.get(name, {}).get("kind", "SCALAR")

    def is_leaf(self, name):
        return self.kind(name) in ("SCALAR", "ENUM")

    def fields(self, name):
        return self.types.get(name, {}).get("fields") or {}

    def is_connection(self, name):
        f = self.fields(name)
        return "nodes" in f and "pageInfo" in f

    def selection(self, name, depth=0, path="", sensitive=None):
        """The selection set for type `name` (without braces), or "" when nothing selectable."""
        kind = self.kind(name)
        if kind == "UNION":
            parts = ["__typename"]
            for member in self.types[name].get("possibleTypes") or []:
                inner = self.scalars(member, path, sensitive)
                if inner:
                    parts.append(f"... on {member} {{ {inner} }}")
            return " ".join(parts)
        if self.is_connection(name):
            node = base_type(self.fields(name)["nodes"]["type"])
            inner = self.selection(node, depth, path + "nodes.", sensitive)
            if not inner:
                return ""
            return f"nodes {{ {inner} }} pageInfo {{ hasNextPage endCursor }}"
        parts = []
        scal = self.scalars(name, path, sensitive)
        if scal:
            parts.append(scal)
        if kind == "INTERFACE":
            parts.insert(0, "__typename")
        if not scal and depth < MAX_DEPTH:
            # No scalars of its own (a grouping or payload type): one level into its objects.
            for fname, f in self.fields(name).items():
                if f.get("args") or f.get("deprecated"):
                    continue
                t = base_type(f["type"])
                if self.is_leaf(t):
                    continue
                inner = self.selection(t, depth + 1, path + fname + ".", sensitive)
                if inner:
                    parts.append(f"{fname} {{ {inner} }}")
        return " ".join(parts)

    def scalars(self, name, path, sensitive):
        out = []
        for fname, f in self.fields(name).items():
            if f.get("deprecated"):
                continue
            if any(a["type"].endswith("!") for a in (f.get("args") or {}).values()):
                continue
            t = base_type(f["type"])
            if self.is_leaf(t):
                out.append(fname)
                if f.get("sensitive") and sensitive is not None:
                    sensitive.append(path + fname)
            elif self.fields(t).get("id") is not None and self.is_leaf(base_type(self.fields(t)["id"]["type"])) and not self.is_connection(t) and not f.get("args"):
                # A related object: its id, so it can be fetched.
                out.append(f"{fname} {{ id }}")
        return " ".join(out)


def build_ops(model, root_type, keyword, ops, used):
    for fname, f in sorted(model.fields(root_type).items()):
        if f.get("deprecated"):
            continue
        t = base_type(f["type"])
        args = f.get("args") or {}
        grouping = (
            not args
            and model.kind(t) == "OBJECT"
            and not model.is_connection(t)
            and model.fields(t)
            and all(not model.is_leaf(base_type(g["type"])) or g.get("args") for g in model.fields(t).values())
            and any(g.get("args") for g in model.fields(t).values())
        )
        if grouping:
            for gname, g in sorted(model.fields(t).items()):
                if g.get("deprecated"):
                    continue
                add_op(model, keyword, [(fname, {}), (gname, g.get("args") or {})], g, ops, used)
            continue
        add_op(model, keyword, [(fname, args)], f, ops, used)


def add_op(model, keyword, chain, field, ops, used):
    t = base_type(field["type"])
    sensitive = []
    selection = "" if model.is_leaf(t) else model.selection(t, 0, "", sensitive)
    if not model.is_leaf(t) and not selection:
        selection = "__typename"
    variables = []
    parts = []
    for name, args in chain:
        call = name
        if args:
            call += "(" + ", ".join(f"{a}: ${a}" for a in args) + ")"
            variables += [(a, spec["type"]) for a, spec in args.items()]
        parts.append(call)
    decl = ""
    if variables:
        decl = "(" + ", ".join(f"${a}: {ty}" for a, ty in variables) + ")"
    doc = parts[-1] + (f" {{ {selection} }}" if selection else "")
    for part in reversed(parts[:-1]):
        doc = f"{part} {{ {doc} }}"
    document = f"{keyword}{decl} {{ {doc} }}"
    method = snake("_".join(n for n, _ in chain))
    if method in used:
        method = snake(keyword + "_" + "_".join(n for n, _ in chain))
    used.add(method)
    ops.append(
        {
            "method": method,
            "name": ".".join(n for n, _ in chain),
            "document": document,
            "path": ".".join(n for n, _ in chain),
            "description": field.get("description", ""),
            "connection": model.is_connection(t) and any(a == "after" for a, _ in variables),
            "variables": variables,
            "sensitive": sensitive,
            "errors": field.get("errors") or [],
        }
    )


def emit_error(var, tag, e):
    cats = CATEGORIES.get(e.get("category", ""), "0")
    retryable = "true" if e.get("retryable") else "false"
    throttling = "true" if e.get("category") == "throttling" else "false"
    lines = [f"\tvar {var} = error_def({quote(tag)}, {cats}, {retryable}, {throttling})"]
    for i, m in enumerate(e.get("matchers", [])):
        mv = f"{var}_{i}"
        lines.append(f"\tvar {mv} = Matcher()")
        if m.get("code"):
            lines.append(f"\t{mv}.code = {quote(m['code'])}")
        text = m.get("messageIncludes") or m.get("message")
        if text:
            lines.append(f"\t{mv}.message = {quote(text)}")
        lines.append(f"\t{var}.matchers.push(mv {mv})")
    return lines


def main():
    pkg = sys.argv[1]
    provider = json.loads((ROOT / "providers" / f"{pkg}.json").read_text())
    spec = provider["graphql"]
    raw = json.loads((ROOT / "models" / pkg / f"{pkg}.graphql.json").read_text())
    model = Model(raw)
    title = provider["title"]
    type_name = pascal(title)
    prefix = snake(type_name)
    ops = []
    used = set()
    build_ops(model, raw["queryType"], "query", ops, used)
    if raw.get("mutationType"):
        build_ops(model, raw["mutationType"], "mutation", ops, used)

    out = []
    out.append("// Generated by distilled-nomen (scripts/graphql_gen.py) from a Distilled GraphQL model.")
    out.append(f"// Do not edit: regenerate with `python3 scripts/graphql_gen.py {pkg}`. Operations: {len(ops)}.")
    out.append("")
    out.append("import System")
    out.append("import Distilled")
    out.append("")
    out.append(comment(f"The {title} GraphQL API. Each method sends one fixed document; `run` sends any other.", "").rstrip())
    out.append(f"pub mv struct {type_name} {{")
    out.append("\t/** The runtime client: options, retry policy, transport. **/")
    out.append(f"\tpub mv Client client = {prefix}_client()")
    out.append("")
    out.append("\t/** Set a client option (see the README for the list). **/")
    out.append("\tpub func set = (ref self, view string name, view string value) {")
    out.append("\t\tself.client.set(name, value)")
    out.append("\t}")
    out.append("")
    out.append("\t/** Send `document` with `variables`; the result is the response's `data`. **/")
    out.append("\tpub func run = (ref self, view string document, ref Value variables, out Value ! CallError) {")
    out.append(f"\t\treturn self.client.call(ref variables, graphql_operation(\"Run\", self.client.config.graphql_path, document, \"\"))")
    out.append("\t}")
    out.append("")
    out.append("\t/** The next page of a `<op>_pages` traversal. **/")
    out.append("\tpub func next_page = (ref self, ref Pages pages, out Value ! CallError) {")
    out.append("\t\treturn self.client.next_page(ref pages)")
    out.append("\t}")
    out.append("")
    out.append("\t/** Every remaining item of a `<op>_pages` traversal (`limit` 0: all). **/")
    out.append("\tpub func collect = (ref self, ref Pages pages, int limit, out Value ! CallError) {")
    out.append("\t\treturn self.client.collect(ref pages, limit)")
    out.append("\t}")
    for op in ops:
        out.append("")
        desc = op["description"]
        out.append(comment(f"{desc}\n\n`{op['document']}`" if desc else f"`{op['document']}`", "\t").rstrip())
        fn = f"{prefix}_op_{op['method']}"
        out.append(f"\tpub func {op['method']} = (ref self, ref Value input, out Value ! CallError) {{")
        out.append(f"\t\treturn self.client.call(ref input, {fn}(ref self.client))")
        out.append("\t}")
        if op["connection"]:
            out.append("")
            out.append(f"\t/** Pages of `{op['method']}`: advance with `next_page`, or drain with `collect`. **/")
            out.append(f"\tpub func {op['method']}_pages = (ref self, ref Value input, out Pages) {{")
            out.append(f"\t\treturn pages_for({fn}(ref self.client), ref input)")
            out.append("\t}")
    out.append("}")
    out.append("")

    out.append(f"func {prefix}_client = (out Client) {{")
    out.append("\tvar c = Client()")
    out.append(f"\tc.config.title = {quote(title)}")
    url = spec["url"]
    envs = lambda v: (v if isinstance(v, list) else [v]) if v else []
    seen = set()
    for a in spec["auth"]:
        opt = a["option"]
        if opt in seen:
            continue
        seen.add(opt)
        es = envs(a.get("env"))
        out.append(f"\tc.config.option({quote(opt)}, \"\", {quote(','.join(es))}, false, true)")
        out.append(f"\tc.config.graphql_auth_options.push({quote(opt)})")
    out.append(f"\tc.config.option({quote(url['option'])}, {quote(url['default'])}, {quote(url.get('env', ''))}, false, false)")
    out.append(f"\tc.config.base_url_option = {quote(url['option'])}")
    out.append(f"\tc.config.graphql_path = {quote(url.get('path', '/graphql'))}")
    out.append(f"\tc.config.graphql_accept = {quote(spec.get('accept', 'application/json'))}")
    out.append(f"\tc.config.graphql_missing = {quote(spec.get('missing', ''))}")
    for a in spec["auth"]:
        out.append(f"\tc.config.headers.add({quote(a['header'])}, {quote(a.get('prefix', '') + '{' + a['option'] + '}')})")
    out.append(f"\tc.config.unknown_tag = {quote(type_name + 'GraphqlError')}")
    out.append(f"\tc.config.parse_tag = {quote(type_name + 'ParseError')}")
    out.append("\tc.config.message_pointers.push(\"/errors/0/message\")")
    out.append("\tc.config.message_pointers.push(\"/message\")")
    out.append("\tc.config.code_pointers.push(\"/errors/0/extensions/code\")")
    for i, (tag, e) in enumerate(raw.get("errors", {}).items()):
        if tag not in (raw.get("globalErrors") or []):
            continue
        out += emit_error(f"e_{i}", tag, e)
        out.append(f"\tc.config.graphql_errors.push(mv e_{i})")
    out.append("\treturn c")
    out.append("}")

    for op in ops:
        out.append("")
        fn = f"{prefix}_op_{op['method']}"
        out.append(f"func {fn} = (ref Client c, out Operation) {{")
        out.append(
            f"\tvar op = graphql_operation({quote(op['name'])}, c.config.graphql_path, {quote(op['document'])}, {quote(op['path'])})"
        )
        if op["connection"]:
            out.append("\top.paginate(\"after\", \"pageInfo.endCursor\", \"nodes\", \"first\")")
            out.append("\top.pagination.more = \"pageInfo.hasNextPage\".copy()")
        for s in op["sensitive"]:
            out.append(f"\top.sensitive_output.push({quote(s)})")
        for i, tag in enumerate(op["errors"]):
            e = raw["errors"].get(tag)
            if e is None:
                continue
            out += emit_error(f"e_{i}", tag, e)
            out.append(f"\top.error_def(mv e_{i})")
        out.append("\treturn op")
        out.append("}")

    target = ROOT / "src" / "Distilled" / type_name
    target.mkdir(parents=True, exist_ok=True)
    (target / f"{type_name}.nm").write_text("\n".join(out) + "\n")

    readme = [f"# {title}", "", f"Generated by distilled-nomen from Distilled's {title} GraphQL model.", ""]
    readme += [f"```nomen\nimport Distilled\nimport Distilled::{type_name}\n\nvar api = {type_name}()"]
    first = next((o for o in ops if not o["variables"]), ops[0])
    readme += [f"var input = Value.object()\nconst result = api.{first['method']}(ref input)\n```", ""]
    readme += ["`api.run(document, ref variables)` sends any other document; the result is `data`.", ""]
    readme += ["## Options", "", "| Option | Environment |", "|---|---|"]
    for a in spec["auth"]:
        readme.append(f"| `{a['option']}` | {', '.join('`' + e + '`' for e in envs(a.get('env')))} |")
    readme.append(f"| `{url['option']}` | `{url.get('env', '')}` (default `{url['default']}`) |")
    readme += ["", f"## Operations ({len(ops)})", "", "| Method | Document |", "|---|---|"]
    for op in ops:
        shown = op["document"][:120].replace("|", "\\|") + ("…" if len(op["document"]) > 120 else "")
        readme.append(f"| `{op['method']}` | `{shown}` |")
    (target / "README.md").write_text("\n".join(readme) + "\n")
    print(f"{type_name}: {len(ops)} operations")


if __name__ == "__main__":
    main()
