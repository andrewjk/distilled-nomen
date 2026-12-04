#!/usr/bin/env python3
"""Write test/smoke_*.test.nm: one scripted smoke test per generated provider.

    python3 scripts/smoke_tests.py

For each provider under src/Distilled/<Provider>/ the test picks a simple GET operation
(fewest labels, no required query or body members) from its first service, sets every
required option (and every option the base URL or headers name) to a test value, sends
the operation against a scripted 200 and checks the request line and the auth header.
This exercises what the provider spec decides (base URL, auth, headers); the runtime
itself is covered by the hand-written tests.

Providers are grouped into a few files, because every test file compiles the whole
library once (about a minute each).
"""
import base64
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "Distilled"
RUNTIME = {p.stem for p in SRC.glob("*.nm")}
GROUPS = [("a", "c"), ("d", "h"), ("i", "m"), ("n", "r"), ("s", "z")]
# Providers whose smoke test is hand-written elsewhere, or that need more set-up.
SKIP = {"Neon", "Github"}

OPTION = re.compile(r'c\.config\.option\("([^"]*)", "((?:[^"\\]|\\.)*)", "([^"]*)", (true|false), (true|false)\)')
OP = re.compile(
    r'func (\w+) = \(out Operation\) \{\n\tvar op = Operation\("[^"]*", "(\w+)", "((?:[^"\\]|\\.)*)"\)\n(.*?)\treturn op\n',
    re.S,
)
MEMBER = re.compile(r'op\.member\("([^"]*)", "([^"]*)", Bind\.(\w+), (true|false), (true|false)\)')
CHOICE = re.compile(r'c\.config\.choice\("([^"]*)", "((?:[^"\\]|\\.)*)", "((?:[^"\\]|\\.)*)"\)')
METHOD = re.compile(r'pub func (\w+) = \(ref self, ref Value input, out Value ! CallError\) \{\n\t\treturn self\.client\.call\(ref input, (\w+)\(\)\)')
STRUCT = re.compile(r"^pub mv struct (\w+) \{", re.M)
NAMESPACE_OF = lambda path: "::".join(path.relative_to(SRC.parent).parent.parts)


def config_value(text, field):
    m = re.search(r"c\.config\." + field + r' = "((?:[^"\\]|\\.)*)"', text)
    return m.group(1) if m else ""


def services(provider_dir):
    files = sorted(provider_dir.glob("*.nm")) or sorted(provider_dir.glob("*/*.nm"))
    return files


def pick_operation(text):
    methods = {fn: name for name, fn in METHOD.findall(text)}
    best = None
    for fn, method, uri, body in OP.findall(text):
        static_query = uri.split("?", 1)[1] if "?" in uri else ""
        if method != "GET" or fn not in methods or (static_query and not static_query.startswith("api-version=")):
            continue
        members = MEMBER.findall(body)
        if any(req == "true" and bind not in ("label",) for _, _, bind, req, _ in members):
            continue
        labels = [(name, wire) for name, wire, bind, _, _ in members if bind == "label"]
        if "+}" in uri:
            continue
        key = (len(labels), len(uri), uri)
        if best is None or key < best[0]:
            best = (key, methods[fn], uri, labels)
    return best


# Options a provider's glue needs before it will sign a request (keys are throwaway).
GLUE_VALUES = {
    "AWS": {"access_key_id": "AKIDEXAMPLE", "secret_access_key": "test_secret_access_key"},
    "S3": {"access_key_id": "AKIDEXAMPLE", "secret_access_key": "test_secret_access_key"},
    "Coinbase": {
        "api_key_id": "test_api_key_id",
        # `openssl ecparam -genkey -name prime256v1`, as the glue test's key.
        "api_key_secret": "-----BEGIN EC PRIVATE KEY-----\\nMHcCAQEEIKKbTFnZmondyo+ZyHkyqv5V9DyCC38UGm7WSnRnVU8woAoGCCqGSM49\\nAwEHoUQDQgAE7uC8Vk9AhzVi/QVI0GueOwxtDzqBF2rN54lb+gHVKliGkqGNJGlp\\nh9eSjQ6vfkWvAOCM4HasOSar28bCvf7Zgw==\\n-----END EC PRIVATE KEY-----\\n",
    },
}


# The URL a provider's glue or an operation's own server sends to, where the spec's base
# URL doesn't say (regional AWS hosts, base paths a glue hook adds, per-operation servers).
EXPECTED_URL = {
    "AWS": "https://abuse.us-east-1.amazonaws.com/v1/abusestatuses",
    "DigitalOcean": "https://actions.do-ai.run/tools",
    "Forgejo": "https://smoke.test/api/v1/activitypub/actor",
    "Grafana": "http://localhost:3000/api/org",
    "Proxmox": "https://smoke.test/api2/json/access",
    "Iceberg": "https://smoke.test/v1/config",
    "S3": "https://s3.us-east-1.amazonaws.com/l1",
}


def test_for(provider, path):
    text = path.read_text()
    struct = STRUCT.search(text).group(1)
    options = OPTION.findall(text)
    base_option = config_value(text, "base_url_option") or "base_url"
    auth = re.search(r"c\.config\.auth = AuthKind\.(\w+)", text)
    auth = auth.group(1) if auth else "none"
    picked = pick_operation(text)
    if picked is None:
        return None, f"{provider}: no simple GET operation"
    _, method, uri, labels = picked

    values = dict(GLUE_VALUES.get(provider, {}))
    for name, default, env, required, secret in options:
        if required == "true":
            values[name] = f"test_{name}"
    headers = re.findall(r'c\.config\.headers\.add\("([^"]*)", "((?:[^"\\]|\\.)*)"\)', text)
    for _, template in headers:
        for name in re.findall(r"\{(\w+)\}", template):
            if not any(o[0] == name and o[1] for o in options):
                values.setdefault(name, f"test_{name}")
    defaults = {name: default for name, default, *_ in options}
    choices = {}
    for name, key, value in CHOICE.findall(text):
        choices.setdefault(name, {})[key] = value
    base = defaults.get(base_option, "")
    if not base.startswith("http") or "{" in base:
        names = re.findall(r"\{(\w+)\}", base)
        if base.startswith("{") and len(names) == 1 and base == "{" + names[0] + "}":
            if names[0] not in choices:
                values[names[0]] = "https://smoke.test"
        elif names:
            for name in names:
                if name not in choices:
                    values.setdefault(name, defaults.get(name) or "smoke")
        else:
            values[base_option] = "https://smoke.test"
    resolved = {**defaults, **values}
    for name, table in choices.items():
        if resolved.get(name) in table:
            resolved[name] = table[resolved[name]]
    base = resolved.get(base_option, "")
    for name in re.findall(r"\{(\w+)\}", base):
        base = base.replace("{" + name + "}", resolved.get(name, ""))
    base = base.rstrip("/")

    path_part = uri
    label_values = {}
    for i, (name, wire) in enumerate(labels):
        label_values[name] = f"l{i + 1}"
        path_part = path_part.replace("{" + wire + "}", f"l{i + 1}")
    if not path_part.startswith("/"):
        path_part = "/" + path_part
    url = EXPECTED_URL.get(provider, base + path_part)

    auth_line = None
    if auth in ("bearer", "header"):
        option = config_value(text, "auth_option")
        values.setdefault(option, f"test_{option}")
        if auth == "bearer":
            auth_line = f"authorization: Bearer {values[option]}"
        else:
            header = config_value(text, "auth_header").lower()
            prefix = config_value(text, "auth_prefix") or ""
            auth_line = f"{header}: {prefix}{values[option]}"
    elif auth == "basic":
        user = config_value(text, "auth_user_option")
        password = config_value(text, "auth_password_option")
        values.setdefault(user, f"test_{user}")
        values.setdefault(password, f"test_{password}")
        token = base64.b64encode(f"{values[user]}:{values[password]}".encode()).decode()
        auth_line = f"authorization: Basic {token}"

    lines = [
        f"pub func test_smoke_{provider.lower()} = (ref Tester t) {{",
        f"\tvar c = {struct}()",
        "\tc.client.read_process_env = false",
        "\tc.client.retry = RetryPolicy.none()",
        "\tc.client.scripted = true",
    ]
    for name, value in sorted(values.items()):
        lines.append(f'\tc.set("{name}", "{value}")')
    lines += [
        '\tc.client.script.reply(200, "{\\"ok\\":true}")',
        "\tvar input = Value.object()",
    ]
    for name, value in label_values.items():
        lines.append(f'\tinput.set("{name}", Value.str("{value}"))')
    lines += [
        f"\tconst got = outcome(c.{method}(ref input))",
        '\tt.expect(got == "{\\"ok\\":true}", got)',
        "\tconst req = last_request()",
        f'\tt.expect(first_line(req) == "GET {nomen_escape(url)}", first_line(req))',
    ]
    if auth_line:
        lines.append(f'\tt.expect(req.contains("{nomen_escape(auth_line)}\\n"), "auth")')
    lines.append("}")
    return (NAMESPACE_OF(path), "\n".join(lines)), None


def nomen_escape(s):
    return s.replace("\\", "\\\\").replace('"', '\\"')


HELPERS = """func last_request = (out string) {
	if scripted_requests.length == 0 {
		return "".copy()
	}
	return scripted_requests.at_or_panic(scripted_requests.length - 1).copy()
}

func first_line = (view string s, out string) {
	const t = s.to_string()
	const nl = t.index_of("\\n")
	if nl < 0 {
		return t
	}
	return t.substring(0, nl)
}

func outcome = (Value ! CallError r, out string) {
	return match r {
		case .ok(v) -> v.to_debug_string()
		case .fail(e) -> match e {
			case .failed(info) -> info.tag + " \\{info.status}: " + info.message
		}
	}
}
"""


def main():
    providers = sorted(
        p.name for p in SRC.iterdir() if p.is_dir() and p.name not in SKIP and services(p)
    )
    groups = {g: [] for g in GROUPS}
    problems = []
    for provider in providers:
        made, problem = test_for(provider, services(SRC / provider)[0])
        if problem:
            problems.append(problem)
            continue
        first = provider[0].lower()
        for g in GROUPS:
            if g[0] <= first <= g[1]:
                groups[g].append(made)
    for (lo, hi), tests in groups.items():
        out = ROOT / "test" / f"smoke_{lo}_{hi}.test.nm"
        if not tests:
            if out.exists():
                out.unlink()
            continue
        head = "// Generated by scripts/smoke_tests.py: one smoke test per provider. Do not edit.\n\n"
        head += "import System\nimport System::Test\nimport Distilled\n"
        head += "".join(f"import {ns}\n" for ns, _ in tests)
        out.write_text(head + "\n" + HELPERS + "\n" + "\n\n".join(t for _, t in tests) + "\n")
        print(f"{out.relative_to(ROOT)}: {len(tests)} provider(s)")
    for problem in problems:
        print("skip " + problem, file=sys.stderr)


if __name__ == "__main__":
    main()
