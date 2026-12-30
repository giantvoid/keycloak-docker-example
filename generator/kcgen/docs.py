"""Write the static documentation website from a validated init.yaml."""

from __future__ import annotations

import html
import json
import shutil
from pathlib import Path
from typing import Any

from .examples import write_examples
from .urls import realm_endpoints

STATIC_DIR = Path(__file__).resolve().parent / "static"


def write_docs(config: dict[str, Any], out_dir: Path) -> None:
    docs_dir = out_dir / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    for name in ("style.css", "app.js"):
        shutil.copyfile(STATIC_DIR / name, docs_dir / name)

    examples = write_examples(config, out_dir)
    settings = config["settings"]
    (docs_dir / "index.html").write_text(_index_page(config), encoding="utf-8")
    (docs_dir / "callback.html").write_text(_callback_page(settings), encoding="utf-8")
    for realm in config["realms"]:
        (docs_dir / f"{realm['name']}.html").write_text(
            _realm_page(config, realm, examples.get(realm["name"], [])),
            encoding="utf-8",
        )
    (docs_dir / "stack.json").write_text(
        json.dumps(_stack_summary(config), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _stack_summary(config: dict[str, Any]) -> dict[str, Any]:
    settings = config["settings"]
    return {
        "public_url": settings["public_url"],
        "docs_url": settings["docs_url"],
        "realms": [
            {
                "name": realm["name"],
                "display_name": realm["display_name"],
                "endpoints": realm_endpoints(settings["public_url"], realm["name"]),
            }
            for realm in config["realms"]
        ],
    }


def _layout(title: str, body: str, settings: dict[str, Any], discovery_realm: str | None) -> str:
    discovery = "/keycloak/realms/master/.well-known/openid-configuration"
    if discovery_realm:
        discovery = f"/keycloak/realms/{discovery_realm}/.well-known/openid-configuration"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <div class="wrap">
    <header class="site">
      <div>
        <p class="muted"><a href="index.html">Keycloak development stack</a></p>
        <h1>{html.escape(title)}</h1>
      </div>
      <div id="kc-status" class="status wait" data-discovery="{html.escape(discovery)}">Checking Keycloak…</div>
    </header>
    {body}
    <footer class="site">
      Development and testing only. Example passwords and client secrets are public development values.
      Public Keycloak URL: <code>{html.escape(settings["public_url"])}</code>.
      If a reverse proxy terminates TLS, keep this URL equal to the address users open.
    </footer>
  </div>
  <script src="app.js"></script>
</body>
</html>
"""


def _copy_value(value: str) -> str:
    escaped = html.escape(value)
    return (
        f'<div class="copy-line"><code>{escaped}</code>'
        f'<button type="button" class="secondary" data-copy-text="{html.escape(value, quote=True)}">Copy</button></div>'
    )


def _code_block(block_id: str, text: str) -> str:
    return (
        f'<div class="row-actions"><button type="button" class="secondary" data-copy="#{html.escape(block_id)}">Copy</button></div>'
        f'<pre id="{html.escape(block_id)}">{html.escape(text)}</pre>'
    )


def _index_page(config: dict[str, Any]) -> str:
    settings = config["settings"]
    first_realm = config["realms"][0]["name"]
    realm_links = "\n".join(
        f'<a href="{html.escape(realm["name"])}.html">{html.escape(realm["display_name"])} '
        f'<span class="muted">({html.escape(realm["name"])})</span></a>'
        for realm in config["realms"]
    )
    cards = "\n".join(_realm_card(settings, realm) for realm in config["realms"])
    body = f"""
    <p class="note">Local development and testing only. Do not use these credentials in production.</p>
    <div class="grid">
      <div class="card">
        <h2>Keycloak</h2>
        <p>Public URL</p>
        {_copy_value(settings["public_url"])}
        <p>Admin console</p>
        {_copy_value(settings["public_url"] + "/admin/")}
        <p>Admin user / password</p>
        {_copy_value(settings["admin"]["username"])}
        {_copy_value(settings["admin"]["password"])}
      </div>
      <div class="card">
        <h2>This docs site</h2>
        <p>Docs URL</p>
        {_copy_value(settings["docs_url"])}
        <p class="muted">The status indicator asks Keycloak through this site, so the browser does not need cross-origin access to Keycloak.</p>
      </div>
    </div>
    <h2>Realms</h2>
    <nav class="realms">{realm_links}</nav>
    <div class="grid">{cards}</div>
    <p>Each realm page includes generated Spring Boot, Quarkus, Node.js, REST Client, Postman, and Bruno examples with the values from <code>init.yaml</code>.</p>
    <h2>HTTP and HTTPS</h2>
    <p>The containers speak HTTP. For local work, <code>http://localhost:8080</code> is enough.
    On a test server, set <code>public_url</code> and <code>docs_url</code> in <code>init.yaml</code> to the addresses people actually open.
    If TLS ends at a reverse proxy, leave Keycloak on HTTP behind the proxy and set <code>public_url</code> to the public <code>https://…</code> address so tokens carry the correct issuer.</p>
    """
    return _layout("Keycloak development stack", body, settings, first_realm)


def _realm_card(settings: dict[str, Any], realm: dict[str, Any]) -> str:
    clients = ", ".join(client["client_id"] for client in realm["clients"]) or "—"
    users = ", ".join(user["username"] for user in realm["users"]) or "—"
    discovery = realm_endpoints(settings["public_url"], realm["name"])["discovery"]
    return f"""
    <div class="card">
      <h3><a href="{html.escape(realm["name"])}.html">{html.escape(realm["display_name"])}</a></h3>
      <p>Realm <code>{html.escape(realm["name"])}</code></p>
      <p>Clients: {html.escape(clients)}</p>
      <p>Users: {html.escape(users)}</p>
      <p>Discovery</p>
      {_copy_value(discovery)}
    </div>
    """


def _realm_page(config: dict[str, Any], realm: dict[str, Any], examples: list[dict[str, Any]]) -> str:
    settings = config["settings"]
    endpoints = realm_endpoints(settings["public_url"], realm["name"])
    endpoint_rows = "\n".join(
        "<tr>"
        f"<th>{html.escape(_endpoint_label(name))}</th>"
        f"<td>{_copy_value(url)}</td>"
        "</tr>"
        for name, url in endpoints.items()
    )
    body = f"""
    <p class="note">Development credentials for realm <code>{html.escape(realm["name"])}</code>. Reload the stack after editing <code>init.yaml</code>.</p>
    <nav class="realms">
      <a href="index.html">All realms</a>
      <a href="{html.escape(settings["public_url"])}/admin/{html.escape(realm["name"])}/console/">Admin console</a>
      <a href="{html.escape(endpoints["account"])}">Account console</a>
    </nav>
    {_login_section(settings, realm, endpoints)}
    <h2>Endpoints</h2>
    <table>{endpoint_rows}</table>
    <h2>Roles</h2>
    {_roles_table(realm)}
    <h2>Clients</h2>
    {_clients_table(realm)}
    <h2>Users</h2>
    {_users_table(realm)}
    <h2>Groups</h2>
    {_groups_table(realm)}
    <h2>curl examples</h2>
    {_curl_sections(realm, endpoints)}
    <h2>Authorization code + PKCE</h2>
    {_pkce_help(settings, realm, endpoints)}
    <h2>Example configurations</h2>
    {_examples_section(realm, examples)}
    """
    return _layout(realm["display_name"], body, settings, realm["name"])


def _endpoint_label(name: str) -> str:
    labels = {
        "issuer": "Issuer",
        "discovery": "Discovery (.well-known)",
        "authorization": "Authorization",
        "token": "Token",
        "userinfo": "Userinfo",
        "introspection": "Introspection",
        "logout": "Logout",
        "jwks": "JWKS",
        "account": "Account console",
        "admin_console": "Admin console",
    }
    return labels.get(name, name)


def _login_section(settings: dict[str, Any], realm: dict[str, Any], endpoints: dict[str, str]) -> str:
    client = _pkce_client(realm)
    if not client:
        return "<p class=\"muted\">No public PKCE client is configured for a browser login test.</p>"
    redirect = settings["docs_url"] + "/callback.html"
    return f"""
    <div class="card">
      <h2>Browser login test</h2>
      <p>Uses public client <code>{html.escape(client["client_id"])}</code> with authorization code and PKCE.
      After login, the callback page shows the decoded tokens.</p>
      <button type="button" data-login
        data-realm="{html.escape(realm["name"])}"
        data-client-id="{html.escape(client["client_id"])}"
        data-auth="{html.escape(endpoints["authorization"])}"
        data-token="{html.escape(endpoints["token"])}"
        data-redirect="{html.escape(redirect)}">Login with PKCE</button>
    </div>
    """


def _pkce_client(realm: dict[str, Any]) -> dict[str, Any] | None:
    for client in realm["clients"]:
        if client["type"] == "public" and client["pkce"] and client["standard_flow"]:
            return client
    return None


def _roles_table(realm: dict[str, Any]) -> str:
    rows = []
    for role in realm["roles"]["realm"]:
        rows.append(
            "<tr><td>realm</td><td>—</td>"
            f"<td><code>{html.escape(role['name'])}</code></td>"
            f"<td>{html.escape(role.get('description') or '—')}</td></tr>"
        )
    for client_id, roles in realm["roles"]["clients"].items():
        for role in roles:
            rows.append(
                "<tr><td>client</td>"
                f"<td><code>{html.escape(client_id)}</code></td>"
                f"<td><code>{html.escape(role['name'])}</code></td>"
                f"<td>{html.escape(role.get('description') or '—')}</td></tr>"
            )
    if not rows:
        return "<p class=\"muted\">No roles defined.</p>"
    return (
        "<table><tr><th>Kind</th><th>Client</th><th>Role</th><th>Description</th></tr>"
        + "\n".join(rows)
        + "</table>"
    )


def _clients_table(realm: dict[str, Any]) -> str:
    rows = []
    for client in realm["clients"]:
        rows.append(
            "<tr>"
            f"<td>{_copy_value(client['client_id'])}</td>"
            f"<td>{html.escape(client['type'])}</td>"
            f"<td>{_copy_value(client['secret']) if client['secret'] else '—'}</td>"
            f"<td>{html.escape(', '.join(_grant_types(client)))}</td>"
            f"<td>{html.escape('yes' if client['pkce'] else 'no')}</td>"
            f"<td>{'<br>'.join(html.escape(uri) for uri in client['redirect_uris']) or '—'}</td>"
            f"<td>{'<br>'.join(html.escape(uri) for uri in client['web_origins']) or '—'}</td>"
            "</tr>"
        )
    return (
        "<table><tr><th>Client ID</th><th>Type</th><th>Secret</th><th>Grants</th>"
        "<th>PKCE</th><th>Redirect URIs</th><th>Web origins</th></tr>"
        + "\n".join(rows)
        + "</table>"
    )


def _grant_types(client: dict[str, Any]) -> list[str]:
    grants = []
    if client["standard_flow"]:
        grants.append("authorization_code")
    if client["direct_access_grants"]:
        grants.append("password")
    if client["service_accounts"]:
        grants.append("client_credentials")
    if client["type"] == "bearer-only":
        grants.append("none (resource server)")
    return grants or ["none"]


def _users_table(realm: dict[str, Any]) -> str:
    rows = []
    for user in realm["users"]:
        name = " ".join(part for part in (user["first_name"], user["last_name"]) if part) or "—"
        client_roles = []
        for client_id, roles in user["client_roles"].items():
            client_roles.append(f"{client_id}: {', '.join(roles)}")
        rows.append(
            "<tr>"
            f"<td>{_copy_value(user['username'])}</td>"
            f"<td>{_copy_value(user['password'])}</td>"
            f"<td>{html.escape(user['email'] or '—')}</td>"
            f"<td>{html.escape(name)}</td>"
            f"<td>{html.escape(', '.join(user['realm_roles']) or '—')}</td>"
            f"<td>{html.escape('; '.join(client_roles) or '—')}</td>"
            f"<td>{html.escape(', '.join(user['groups']) or '—')}</td>"
            "</tr>"
        )
    return (
        "<table><tr><th>Username</th><th>Password</th><th>Email</th><th>Name</th>"
        "<th>Realm roles</th><th>Client roles</th><th>Groups</th></tr>"
        + "\n".join(rows)
        + "</table>"
    )


def _groups_table(realm: dict[str, Any]) -> str:
    if not realm["groups"]:
        return "<p class=\"muted\">No groups defined.</p>"
    rows = []
    for group in realm["groups"]:
        rows.append(
            "<tr>"
            f"<td><code>{html.escape(group['path'])}</code></td>"
            f"<td>{html.escape(', '.join(group['realm_roles']) or '—')}</td>"
            "</tr>"
        )
    return "<table><tr><th>Group</th><th>Realm roles</th></tr>" + "\n".join(rows) + "</table>"


def _curl_sections(realm: dict[str, Any], endpoints: dict[str, str]) -> str:
    parts = []
    service = next((client for client in realm["clients"] if client["service_accounts"] and client["secret"]), None)
    password_client = next((client for client in realm["clients"] if client["direct_access_grants"] and client["secret"]), None)
    user = realm["users"][0] if realm["users"] else None
    introspect_client = service or password_client or next((client for client in realm["clients"] if client["secret"]), None)

    if service:
        command = (
            f"curl -sS -X POST '{endpoints['token']}' \\\n"
            f"  -H 'Content-Type: application/x-www-form-urlencoded' \\\n"
            f"  --data-urlencode 'grant_type=client_credentials' \\\n"
            f"  --data-urlencode 'client_id={service['client_id']}' \\\n"
            f"  --data-urlencode 'client_secret={service['secret']}'"
        )
        parts.append("<h3>Client credentials</h3>")
        parts.append("<p>Service-to-service token. No user login.</p>")
        parts.append(_code_block(f"{realm['name']}-cc", command))

    if password_client and user:
        command = (
            f"curl -sS -X POST '{endpoints['token']}' \\\n"
            f"  -H 'Content-Type: application/x-www-form-urlencoded' \\\n"
            f"  --data-urlencode 'grant_type=password' \\\n"
            f"  --data-urlencode 'client_id={password_client['client_id']}' \\\n"
            f"  --data-urlencode 'client_secret={password_client['secret']}' \\\n"
            f"  --data-urlencode 'username={user['username']}' \\\n"
            f"  --data-urlencode 'password={user['password']}'"
        )
        parts.append("<h3>Password grant (tests only)</h3>")
        parts.append("<p>Direct access grants are enabled only for local tests. Do not use this grant in real applications.</p>")
        parts.append(_code_block(f"{realm['name']}-pw", command))

    if introspect_client:
        command = (
            f"TOKEN=$(curl -sS -X POST '{endpoints['token']}' \\\n"
            f"  -H 'Content-Type: application/x-www-form-urlencoded' \\\n"
            f"  --data-urlencode 'grant_type=client_credentials' \\\n"
            f"  --data-urlencode 'client_id={introspect_client['client_id']}' \\\n"
            f"  --data-urlencode 'client_secret={introspect_client['secret']}' \\\n"
            f"  | sed -n 's/.*\"access_token\":\"\\([^\"]*\\)\".*/\\1/p')\n\n"
            f"curl -sS -X POST '{endpoints['introspection']}' \\\n"
            f"  -H 'Content-Type: application/x-www-form-urlencoded' \\\n"
            f"  --data-urlencode \"token=$TOKEN\" \\\n"
            f"  --data-urlencode 'client_id={introspect_client['client_id']}' \\\n"
            f"  --data-urlencode 'client_secret={introspect_client['secret']}'"
        )
        if not introspect_client["service_accounts"] and password_client and user:
            command = (
                f"TOKEN=$(curl -sS -X POST '{endpoints['token']}' \\\n"
                f"  -H 'Content-Type: application/x-www-form-urlencoded' \\\n"
                f"  --data-urlencode 'grant_type=password' \\\n"
                f"  --data-urlencode 'client_id={password_client['client_id']}' \\\n"
                f"  --data-urlencode 'client_secret={password_client['secret']}' \\\n"
                f"  --data-urlencode 'username={user['username']}' \\\n"
                f"  --data-urlencode 'password={user['password']}' \\\n"
                f"  | sed -n 's/.*\"access_token\":\"\\([^\"]*\\)\".*/\\1/p')\n\n"
                f"curl -sS -X POST '{endpoints['introspection']}' \\\n"
                f"  -H 'Content-Type: application/x-www-form-urlencoded' \\\n"
                f"  --data-urlencode \"token=$TOKEN\" \\\n"
                f"  --data-urlencode 'client_id={introspect_client['client_id']}' \\\n"
                f"  --data-urlencode 'client_secret={introspect_client['secret']}'"
            )
        parts.append("<h3>Token introspection</h3>")
        parts.append("<p>Asks Keycloak whether an access token is active. Confidential clients authenticate with their secret.</p>")
        parts.append(_code_block(f"{realm['name']}-introspect", command))

    return "\n".join(parts) if parts else "<p class=\"muted\">No curl examples for this realm.</p>"


def _pkce_help(settings: dict[str, Any], realm: dict[str, Any], endpoints: dict[str, str]) -> str:
    client = _pkce_client(realm)
    if not client:
        return "<p class=\"muted\">Add a public client with PKCE to try the browser flow.</p>"
    redirect = settings["docs_url"] + "/callback.html"
    return f"""
    <p>A browser app must not use the password grant. It sends the user to the authorization endpoint,
    Keycloak authenticates the user, and the app exchanges the returned code for tokens.
    PKCE binds that code to a one-time verifier created by the app.</p>
    <ol>
      <li>Create a random <code>code_verifier</code> and its S256 <code>code_challenge</code>.</li>
      <li>Open the authorization URL with <code>response_type=code</code>, the client ID, redirect URI, state, and challenge.</li>
      <li>After login, Keycloak redirects to <code>{html.escape(redirect)}</code> with <code>code</code> and <code>state</code>.</li>
      <li>POST the code and the original verifier to the token endpoint. No client secret is used for a public client.</li>
    </ol>
    <p>Authorization endpoint: <code>{html.escape(endpoints["authorization"])}</code><br>
    Token endpoint: <code>{html.escape(endpoints["token"])}</code><br>
    Client: <code>{html.escape(client["client_id"])}</code></p>
    <p>The login button on this page performs exactly that flow.</p>
    """


def _examples_section(realm: dict[str, Any], examples: list[dict[str, Any]]) -> str:
    if not examples:
        return "<p class=\"muted\">No example configurations were generated for this realm.</p>"
    rows = []
    previews = []
    for index, item in enumerate(examples):
        href = html.escape(item["href"])
        rows.append(
            "<tr>"
            f"<td>{html.escape(item['group'])}</td>"
            f"<td><a href=\"{href}\">{html.escape(item['title'])}</a></td>"
            f"<td>{html.escape(item['description'])}</td>"
            f"<td><a class=\"button secondary\" href=\"{href}\" download>Download</a></td>"
            "</tr>"
        )
        if item.get("content"):
            block_id = f"{realm['name']}-example-{index}"
            previews.append(f"<h3>{html.escape(item['group'])}: {html.escape(item['title'])}</h3>")
            previews.append(_code_block(block_id, item["content"]))
    return (
        "<p>These files are generated from <code>init.yaml</code> with the current issuer, "
        "client IDs, secrets, and a sample user. The same files are written to "
        f"<code>generated/examples/{html.escape(realm['name'])}/</code>.</p>"
        "<table><tr><th>Tool</th><th>File</th><th>What it is for</th><th></th></tr>"
        + "\n".join(rows)
        + "</table>"
        + "\n".join(previews)
    )


def _callback_page(settings: dict[str, Any]) -> str:
    body = """
    <div id="callback-root">
      <p id="callback-status" class="note">Waiting for the authorization response…</p>
      <div class="token-box">
        <h2>Access token</h2>
        <pre id="access-token"></pre>
        <h3>Decoded payload</h3>
        <pre id="access-decoded"></pre>
      </div>
      <div class="token-box">
        <h2>ID token</h2>
        <pre id="id-token"></pre>
        <h3>Decoded payload</h3>
        <pre id="id-decoded"></pre>
      </div>
      <div class="token-box">
        <h2>Refresh token</h2>
        <pre id="refresh-token"></pre>
      </div>
      <div class="token-box">
        <h2>Raw token response</h2>
        <pre id="token-raw"></pre>
      </div>
      <p><a href="index.html">Back to the docs</a></p>
    </div>
    """
    return _layout("Login callback", body, settings, None)
