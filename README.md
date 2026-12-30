# Keycloak development stack

Local Keycloak + Postgres + documentation website for development and testing.

A German version of this page is in [README.de.md](README.de.md).

This stack is **not** meant for production.

## Quick start

Requirements: Docker with Compose v2.

```bash
./kc.sh up
```

Then open the docs site (default: http://localhost:8000). Each realm page lists endpoints, clients, users, copyable curl examples, a PKCE login test, and downloadable example configs.

`docker compose up -d` also works with the committed defaults. After you change ports, URLs, or credentials in `init.yaml`, use `./kc.sh up` or `./kc.sh reload` so `.env` stays in sync.

On Windows:

```powershell
.\kc.ps1 up
```

## How it looks

These screenshots are from a local run of the default stack.

Edit the commented `init.yaml`. It is the only file you normally change.

![Commented init.yaml open in an editor, showing public URL, docs URL, ports, and admin credentials](docs/screenshots/init-yaml.png)

Start the stack with `./kc.sh up`. When the containers are healthy, the command prints the docs and Keycloak URLs.

![Terminal output of ./kc.sh up ending with healthy containers and the docs, Keycloak, and discovery URLs](docs/screenshots/kc-up.png)

Open the docs site. The status badge turns to **Keycloak is ready**.

![Docs home page with the Keycloak is ready badge, local URLs, and the shop and internal realm cards](docs/screenshots/docs-home.png)

Each realm page lists endpoints, clients, and users, including the development secrets and passwords.

![Shop realm page with the PKCE login button and the endpoint list](docs/screenshots/shop-endpoints.png)

![Shop clients and users, including client secrets and the alice development password](docs/screenshots/shop-clients-users.png)

A client-credentials call returns an access token. The token below is shortened.

![Terminal curl request for a shop-service client-credentials token and a shortened JSON token response](docs/screenshots/curl-client-credentials.png)

**Login with PKCE** opens Keycloak. After login as `alice`, the callback page shows the decoded token.

![Login callback page reporting success and showing the decoded access token with admin and user roles](docs/screenshots/pkce-callback.png)

![Decoded access-token claims for alice, including preferred_username, email, and shop-api client roles](docs/screenshots/pkce-token-claims.png)

The same realm page offers generated example configs for download and shows a preview.

![Example configuration download table for Spring Boot, Quarkus, Node.js, REST Client, Postman, and Bruno](docs/screenshots/example-downloads.png)

![Generated Spring Boot application.yaml preview with the shop issuer and the shop-service development secret](docs/screenshots/spring-boot-preview.png)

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

![Terminal output of ./kc.sh up ending with healthy containers and the docs, Keycloak, and discovery URLs](docs/screenshots/kc-up.png)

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

![Commented init.yaml open in an editor, showing public URL, docs URL, ports, and admin credentials](docs/screenshots/init-yaml.png)

Default demo data:

- realm `shop`: public PKCE client `shop-web`, API `shop-api`, client-credentials client `shop-service`, password-grant test client `shop-cli`, users `alice` / `bob` / `vera` / `tess`
- realm `internal`: second realm for multi-realm tests

Open http://localhost:8000 after `./kc.sh up`. The home page shows whether Keycloak is ready. Each realm page lists endpoints, clients, users, a PKCE login test, and a client-credentials curl example.

![Docs home page with the Keycloak is ready badge, local URLs, and the shop and internal realm cards](docs/screenshots/docs-home.png)

![Shop realm page with the PKCE login button and the endpoint list](docs/screenshots/shop-endpoints.png)

![Shop clients and users, including client secrets and the alice development password](docs/screenshots/shop-clients-users.png)

![Terminal curl request for a shop-service client-credentials token and a shortened JSON token response](docs/screenshots/curl-client-credentials.png)

![Login callback page reporting success and showing the decoded access token with admin and user roles](docs/screenshots/pkce-callback.png)

## Example configurations

`./kc.sh up` and `./kc.sh generate` write example files to `generated/examples/<realm>/`. The docs site shows the same files and offers download links. `generated/` is recreated on every start and is not committed.

Each realm gets:

- Spring Boot: `application.yaml` for JWT resource-server checks, OAuth2 login, and client credentials, plus `SecurityConfig.java` for realm-role and client-role mapping and an outbound `RestClient`
- Quarkus: `application.properties` for an OIDC service and an OIDC client, plus a small `ApiResource.java`
- Node.js: `package.json` and `server.js` (Express, `jose` for JWT checks, `openid-client` for client credentials)
- `<realm>.http` for IntelliJ HTTP Client and VS Code REST Client
- `<realm>.postman_collection.json` (Postman Collection v2.1)
- a Bruno collection under `bruno/`
- `<realm>-examples.zip` with the files above

The Spring Boot login example uses the public client. Its redirect URI is already listed in the default `init.yaml` (`http://localhost:8081/...` for `shop`, `http://localhost:8091/...` for `internal`). If you rename a client, update that redirect URI and reload.

Example app ports stay clear of Keycloak and the docs site: Spring Boot `8081`, Quarkus `8082`, Node.js `3000` for the first realm. Each further realm shifts those ports.

![Example configuration download table for Spring Boot, Quarkus, Node.js, REST Client, Postman, and Bruno](docs/screenshots/example-downloads.png)

![Generated Spring Boot application.yaml preview with the shop issuer and the shop-service development secret](docs/screenshots/spring-boot-preview.png)

## HTTP vs HTTPS

The containers speak HTTP. For local work, `public_url: http://localhost:8080` is enough.

On a test server, set `public_url` (and `docs_url`) to the URL people actually open. If TLS is terminated by a reverse proxy, keep Keycloak on HTTP behind the proxy and set `public_url` to the public `https://…` address. Tokens then carry the correct issuer.

## Troubleshooting

- **Port already in use:** change `settings.ports` in `init.yaml` and run `./kc.sh reload`.
- **Login or token issuer is wrong:** `public_url` must match the URL in the browser or client.
- **Import did not pick up edits:** Keycloak imports a realm only when it is first created. Run `./kc.sh reload`.
- **Example configs still show old values:** they are generated with the docs site. Run `./kc.sh generate` or `./kc.sh reload`.
- **Generator failed:** read the Compose logs for `generator`. Validation errors include the YAML line and field.
- **Keycloak stays unhealthy:** `docker compose logs keycloak`. First start can take a minute while realms are imported.

## Security

Use this stack only for development and testing. Example passwords and client secrets are public development values. Do not expose the stack to an untrusted network, and do not reuse the sample credentials anywhere else.
