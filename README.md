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
| `src/Distilled/` | The runtime: JSON values, HTTP/1.1 transport, errors, retries, pagination; REST-JSON, GraphQL, AWS (JSON, query, restXml, SigV4), gRPC-Web (protobuf) and per-provider glue (`Glue.nm`) |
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

107 providers, 96,190 operations.

| Provider | Namespace | Operations |
| --- | --- | --- |
| Adyen | [`Distilled::Adyen`](src/Distilled/Adyen/README.md) | 30 |
| Anthropic | [`Distilled::Anthropic::*`, 22 services](src/Distilled/Anthropic/README.md) | 398 |
| ApacheSuperset | [`Distilled::ApacheSuperset`](src/Distilled/ApacheSuperset/README.md) | 365 |
| Archil | [`Distilled::Archil`](src/Distilled/Archil/README.md) | 49 |
| Argocd | [`Distilled::Argocd`](src/Distilled/Argocd/README.md) | 106 |
| Auth0 | [`Distilled::Auth0`](src/Distilled/Auth0/README.md) | 495 |
| AWS | [`Distilled::AWS::*`, 447 services](src/Distilled/AWS/README.md) | 21,606 |
| Axiom | [`Distilled::Axiom::*`, 3 services](src/Distilled/Axiom/README.md) | 89 |
| Azure | [`Distilled::Azure::*`, 318 services](src/Distilled/Azure/README.md) | 15,692 |
| Boat | [`Distilled::Boat`](src/Distilled/Boat/README.md) | 122 |
| Boxd | [`Distilled::Boxd`](src/Distilled/Boxd/README.md) | 155 |
| Celld | [`Distilled::Celld::*`, 2 services](src/Distilled/Celld/README.md) | 22 |
| Chronosphere | [`Distilled::Chronosphere`](src/Distilled/Chronosphere/README.md) | 149 |
| Clerk | [`Distilled::Clerk::*`, 2 services](src/Distilled/Clerk/README.md) | 324 |
| ClickHouseCloud | [`Distilled::ClickHouseCloud::*`, 16 services](src/Distilled/ClickHouseCloud/README.md) | 197 |
| Cloudflare | [`Distilled::Cloudflare::*`, 130 services](src/Distilled/Cloudflare/README.md) | 3,147 |
| Coinbase | [`Distilled::Coinbase`](src/Distilled/Coinbase/README.md) | 194 |
| Coinflow | [`Distilled::Coinflow::*`, 18 services](src/Distilled/Coinflow/README.md) | 212 |
| Convex | [`Distilled::Convex::*`, 3 services](src/Distilled/Convex/README.md) | 81 |
| Coolify | [`Distilled::Coolify`](src/Distilled/Coolify/README.md) | 330 |
| Customerio | [`Distilled::Customerio`](src/Distilled/Customerio/README.md) | 166 |
| Datadog | [`Distilled::Datadog::*`, 2 services](src/Distilled/Datadog/README.md) | 2,001 |
| Daytona | [`Distilled::Daytona::*`, 30 services](src/Distilled/Daytona/README.md) | 282 |
| DigitalOcean | [`Distilled::DigitalOcean::*`, 2 services](src/Distilled/DigitalOcean/README.md) | 971 |
| Discord | [`Distilled::Discord`](src/Distilled/Discord/README.md) | 250 |
| Docker | [`Distilled::Docker`](src/Distilled/Docker/README.md) | 106 |
| Dokploy | [`Distilled::Dokploy::*`, 64 services](src/Distilled/Dokploy/README.md) | 688 |
| Doppler | [`Distilled::Doppler`](src/Distilled/Doppler/README.md) | 144 |
| Elasticsearch | [`Distilled::Elasticsearch`](src/Distilled/Elasticsearch/README.md) | 848 |
| Entire | [`Distilled::Entire::*`, 46 services](src/Distilled/Entire/README.md) | 490 |
| Exa | [`Distilled::Exa::*`, 2 services](src/Distilled/Exa/README.md) | 72 |
| FlyIo | [`Distilled::FlyIo::*`, 3 services](src/Distilled/FlyIo/README.md) | 176 |
| Forgejo | [`Distilled::Forgejo::*`, 10 services](src/Distilled/Forgejo/README.md) | 496 |
| Github | [`Distilled::Github::*`, 45 services](src/Distilled/Github/README.md) | 1,251 |
| Grafana | [`Distilled::Grafana`](src/Distilled/Grafana/README.md) | 254 |
| GrowthBook | [`Distilled::GrowthBook`](src/Distilled/GrowthBook/README.md) | 467 |
| Gusto | [`Distilled::Gusto`](src/Distilled/Gusto/README.md) | 325 |
| Hetzner | [`Distilled::Hetzner::*`, 30 services](src/Distilled/Hetzner/README.md) | 178 |
| Hostinger | [`Distilled::Hostinger`](src/Distilled/Hostinger/README.md) | 445 |
| HuggingFace | [`Distilled::HuggingFace::*`, 28 services](src/Distilled/HuggingFace/README.md) | 385 |
| HydraDB | [`Distilled::HydraDB`](src/Distilled/HydraDB/README.md) | 45 |
| Iceberg | [`Distilled::Iceberg`](src/Distilled/Iceberg/README.md) | 34 |
| Infisical | [`Distilled::Infisical`](src/Distilled/Infisical/README.md) | 2,639 |
| Inngest | [`Distilled::Inngest::*`, 2 services](src/Distilled/Inngest/README.md) | 92 |
| Intercom | [`Distilled::Intercom`](src/Distilled/Intercom/README.md) | 238 |
| Kubernetes | [`Distilled::Kubernetes::*`, 23 services](src/Distilled/Kubernetes/README.md) | 1,163 |
| LaunchDarkly | [`Distilled::LaunchDarkly`](src/Distilled/LaunchDarkly/README.md) | 395 |
| Mailchimp | [`Distilled::Mailchimp::*`, 2 services](src/Distilled/Mailchimp/README.md) | 393 |
| Meilisearch | [`Distilled::Meilisearch`](src/Distilled/Meilisearch/README.md) | 147 |
| Mercury | [`Distilled::Mercury`](src/Distilled/Mercury/README.md) | 147 |
| Metabase | [`Distilled::Metabase`](src/Distilled/Metabase/README.md) | 728 |
| Modrinth | [`Distilled::Modrinth`](src/Distilled/Modrinth/README.md) | 76 |
| MongodbAtlas | [`Distilled::MongodbAtlas`](src/Distilled/MongodbAtlas/README.md) | 489 |
| NamespaceLabs | [`Distilled::NamespaceLabs::*`, 29 services](src/Distilled/NamespaceLabs/README.md) | 189 |
| Neon | [`Distilled::Neon`](src/Distilled/Neon/README.md) | 178 |
| NetBird | [`Distilled::NetBird`](src/Distilled/NetBird/README.md) | 231 |
| Notion | [`Distilled::Notion::*`, 15 services](src/Distilled/Notion/README.md) | 64 |
| Npm | [`Distilled::Npm::*`, 11 services](src/Distilled/Npm/README.md) | 33 |
| Okta | [`Distilled::Okta`](src/Distilled/Okta/README.md) | 722 |
| Onepassword | [`Distilled::Onepassword::*`, 5 services](src/Distilled/Onepassword/README.md) | 33 |
| Opencode | [`Distilled::Opencode`](src/Distilled/Opencode/README.md) | 199 |
| OpenSearch | [`Distilled::OpenSearch`](src/Distilled/OpenSearch/README.md) | 668 |
| Ovh | [`Distilled::Ovh::*`, 30 services](src/Distilled/Ovh/README.md) | 4,699 |
| Paypal | [`Distilled::Paypal::*`, 13 services](src/Distilled/Paypal/README.md) | 115 |
| Plaid | [`Distilled::Plaid`](src/Distilled/Plaid/README.md) | 303 |
| PlanetScale | [`Distilled::PlanetScale`](src/Distilled/PlanetScale/README.md) | 320 |
| Polar | [`Distilled::Polar`](src/Distilled/Polar/README.md) | 193 |
| Porkbun | [`Distilled::Porkbun`](src/Distilled/Porkbun/README.md) | 196 |
| Posthog | [`Distilled::Posthog::*`, 204 services](src/Distilled/Posthog/README.md) | 2,923 |
| Prisma | [`Distilled::Prisma`](src/Distilled/Prisma/README.md) | 120 |
| Proxmox | [`Distilled::Proxmox::*`, 53 services](src/Distilled/Proxmox/README.md) | 716 |
| Questrade | [`Distilled::Questrade`](src/Distilled/Questrade/README.md) | 25 |
| RedisCloud | [`Distilled::RedisCloud`](src/Distilled/RedisCloud/README.md) | 174 |
| Remote | [`Distilled::Remote`](src/Distilled/Remote/README.md) | 309 |
| Render | [`Distilled::Render`](src/Distilled/Render/README.md) | 258 |
| Resend | [`Distilled::Resend::*`, 1 services](src/Distilled/Resend/README.md) | 140 |
| RevenueCat | [`Distilled::RevenueCat`](src/Distilled/RevenueCat/README.md) | 156 |
| Rivet | [`Distilled::Rivet::*`, 6 services](src/Distilled/Rivet/README.md) | 19 |
| S2 | [`Distilled::S2::*`, 7 services](src/Distilled/S2/README.md) | 28 |
| S3 | [`Distilled::S3`](src/Distilled/S3/README.md) | 115 |
| Scaleway | [`Distilled::Scaleway::*`, 99 services](src/Distilled/Scaleway/README.md) | 1,599 |
| Sentry | [`Distilled::Sentry`](src/Distilled/Sentry/README.md) | 293 |
| SpacetimeDB | [`Distilled::SpacetimeDB`](src/Distilled/SpacetimeDB/README.md) | 21 |
| Squarespace | [`Distilled::Squarespace`](src/Distilled/Squarespace/README.md) | 53 |
| Stackit | [`Distilled::Stackit::*`, 52 services](src/Distilled/Stackit/README.md) | 1,040 |
| StarburstGalaxy | [`Distilled::StarburstGalaxy::*`, 25 services](src/Distilled/StarburstGalaxy/README.md) | 205 |
| Steel | [`Distilled::Steel::*`, 12 services](src/Distilled/Steel/README.md) | 71 |
| Stripe | [`Distilled::Stripe`](src/Distilled/Stripe/README.md) | 651 |
| Supabase | [`Distilled::Supabase`](src/Distilled/Supabase/README.md) | 171 |
| Surrealdb | [`Distilled::Surrealdb`](src/Distilled/Surrealdb/README.md) | 16 |
| Tailscale | [`Distilled::Tailscale`](src/Distilled/Tailscale/README.md) | 93 |
| Technitium | [`Distilled::Technitium::*`, 13 services](src/Distilled/Technitium/README.md) | 127 |
| Temporal | [`Distilled::Temporal`](src/Distilled/Temporal/README.md) | 104 |
| TencentCloud | [`Distilled::TencentCloud::*`, 263 services](src/Distilled/TencentCloud/README.md) | 15,281 |
| TriggerDev | [`Distilled::TriggerDev`](src/Distilled/TriggerDev/README.md) | 88 |
| Turbopuffer | [`Distilled::Turbopuffer`](src/Distilled/Turbopuffer/README.md) | 16 |
| Turso | [`Distilled::Turso`](src/Distilled/Turso/README.md) | 53 |
| Twitch | [`Distilled::Twitch::*`, 29 services](src/Distilled/Twitch/README.md) | 147 |
| Typesense | [`Distilled::Typesense`](src/Distilled/Typesense/README.md) | 79 |
| Unkey | [`Distilled::Unkey`](src/Distilled/Unkey/README.md) | 135 |
| Vanta | [`Distilled::Vanta::*`, 4 services](src/Distilled/Vanta/README.md) | 425 |
| Vercel | [`Distilled::Vercel::*`, 43 services](src/Distilled/Vercel/README.md) | 478 |
| Whop | [`Distilled::Whop::*`, 93 services](src/Distilled/Whop/README.md) | 518 |
| Workos | [`Distilled::Workos`](src/Distilled/Workos/README.md) | 285 |
| Xata | [`Distilled::Xata`](src/Distilled/Xata/README.md) | 80 |
| Zendesk | [`Distilled::Zendesk`](src/Distilled/Zendesk/README.md) | 680 |
| ZeroSsl | [`Distilled::ZeroSsl`](src/Distilled/ZeroSsl/README.md) | 11 |

Coinbase signs its JWTs with EC (ES256) API keys only: Distilled also takes Ed25519
(EdDSA) keys, which Nomen's `System::Crypto` does not have yet.

## Development

```sh
nomen test            # runtime and client tests (no network)
nomen check           # type-check
```

The Nomen issues found while porting are recorded in Nomen's `FOLLOWUP.md`; workarounds
in this code point there.

## License

Apache-2.0. See `LICENSE` and `NOTICE`.
