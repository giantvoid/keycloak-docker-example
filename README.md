# Keycloak development stack

Local Keycloak + Postgres + documentation website for development and testing.

This stack is **not** meant for production.

## Quick start

Requirements: Docker with Compose v2.

```bash
./kc.sh up
```

Then open the docs site (default: http://localhost:8000). Each realm page lists endpoints, clients, users, copyable curl examples, and a PKCE login test.

`docker compose up -d` also works with the committed defaults. After you change ports, URLs, or credentials in `init.yaml`, use `./kc.sh up` or `./kc.sh reload` so `.env` stays in sync.

On Windows:

```powershell
.\kc.ps1 up
```

## Commands

| Command | What it does |
| --- | --- |
| `./kc.sh up` | Generate from `init.yaml` and start the stack |
| `./kc.sh down` | Stop containers, keep the database volume |
| `./kc.sh reset` / `reload` | `down -v`, regenerate, start again |
| `./kc.sh status` | Show container status |
| `./kc.sh logs` | Follow logs |
| `./kc.sh urls` | Print docs, Keycloak, and admin URLs |
| `./kc.sh generate` | Validate `init.yaml` and write `generated/` |

Equivalent Compose commands:

```bash
docker compose up -d
docker compose down
docker compose down -v
docker compose ps
docker compose logs -f
```

Reset discards realm data. There is no live diff against Keycloak: the next start imports `init.yaml` again.

## Configuration

Edit **`init.yaml`**. It is a slim, commented format (not Keycloak JSON). It defines:

- public Keycloak URL / hostname, docs URL, ports
- admin and Postgres credentials (development defaults)
- realms, realm roles, client roles, groups
- clients: `public`, `confidential`, `bearer-only`, `service-account`
- users with password, email, name, roles, groups, attributes
- client scopes and mappers
- token lifespans
- optional per-realm `keycloak:` or `raw:` block, deep-merged into the generated realm JSON

The generator validates the file and reports `init.yaml:<line>: <field>: <message>`.

Default demo data:

- realm `shop`: public PKCE client `shop-web`, API `shop-api`, client-credentials client `shop-service`, password-grant test client `shop-cli`, users `alice` / `bob` / `vera` / `tess`
- realm `internal`: second realm for multi-realm tests

## HTTP vs HTTPS

The containers speak HTTP. For local work, `public_url: http://localhost:8080` is enough.

On a test server, set `public_url` (and `docs_url`) to the URL people actually open. If TLS is terminated by a reverse proxy, keep Keycloak on HTTP behind the proxy and set `public_url` to the public `https://…` address. Tokens then carry the correct issuer.

## Troubleshooting

- **Port already in use:** change `settings.ports` in `init.yaml` and run `./kc.sh reload`.
- **Login or token issuer is wrong:** `public_url` must match the URL in the browser or client.
- **Import did not pick up edits:** Keycloak imports a realm only when it is first created. Run `./kc.sh reload`.
- **Generator failed:** read the Compose logs for `generator`. Validation errors include the YAML line and field.
- **Keycloak stays unhealthy:** `docker compose logs keycloak`. First start can take a minute while realms are imported.

## Security

Use this stack only for development and testing. Example passwords and client secrets are public development values. Do not expose the stack to an untrusted network, and do not reuse the sample credentials anywhere else.
