# distilled-nomen

[Nomen](https://github.com/andrewjk/nomen) API clients generated from the Smithy models
that [Distilled](https://github.com/alchemy-run/distilled) produces for each cloud and
SaaS provider, following the design of [distilled-lua](https://github.com/dmmulroy/distilled-lua).
Each operation has a known input, a known output and the list of errors it can return.

- **Errors are values.** Every operation returns `Value ! CallError`. The `ApiError`
  inside has a `tag` (`"NotFound"`, `"TooManyRequests"`, `"UnknownNeonError"`, ...), a
  set of categories (`AUTH_ERROR`, `THROTTLING_ERROR`, ...), the HTTP status, and the
  code and message from the response body.
- **Retries.** Transient failures retry with full-jitter backoff (Distilled's policy:
  2 retries, 50 ms base, 1 s for throttling, 20 s cap), waiting at least as long as
  `Retry-After` asks, and stopping at an optional deadline.
- **Pagination.** Paginated operations have `<op>_pages`, advanced with `next_page`
  or drained with `collect`.
- **Redacted secrets.** Output members the model marks sensitive print as `<redacted>`
  in `to_debug_string`.

## Layout

| Path | What it holds |
| --- | --- |
| `src/Distilled/` | The runtime: JSON values, HTTP/1.1 transport, errors, retries, pagination, the REST-JSON protocol |
| `src/Distilled/<Provider>/` | Generated clients: one namespace per provider, or per service for multi-model providers (`Distilled::Github::Repos`) |
| `src/Gen/`, `src/main.nm` | The generator (`nomen run -- ...`) |
| `providers/` | One spec per provider: what the model does not say (auth, base URL, error envelope) |
| `models/` | Smithy models from Distilled (only `models/neon` is committed) |
| `vendor/distilled` | Distilled itself, as a git submodule, for refreshing models |
| `test/` | Tests (`nomen test`); `test/Distilled` is a symlink so tests can import the runtime |

## Example

```nomen
import System
import Distilled
import Distilled::Neon

pub func main = (Init init) {
	var neon = Neon()              // NEON_API_KEY from the environment
	var input = Value.object()
	input.set("project_id", Value.str("quiet-sun"))
	match neon.get_project(ref input) {
		case .ok(project) -> Console.write_line(project.to_debug_string())
		case .fail(e) -> match e {
			case .failed(info) -> Console.write_line(info.to_string())
		}
	}
}
```

## Providers

| Provider | Namespace | Operations |
| --- | --- | --- |
| Neon | [`Distilled::Neon`](src/Distilled/Neon/README.md) | 178 |
| GitHub (REST) | [`Distilled::Github::*`](src/Distilled/Github/README.md), 45 services | 1,251 |

The other provider specs in `providers/` are converted but not generated yet: each needs
its models (`scripts/models.sh <pkg>`) and then `scripts/generate.sh <pkg>`.

## Development

```sh
nomen test            # runtime and client tests (no network)
nomen check           # type-check
```

The Nomen issues found while porting are recorded in Nomen's `FOLLOWUP.md`; workarounds
in this code point there.

## License

Apache-2.0. See `LICENSE` and `NOTICE`.
