"""Write a minimal static documentation site. Expanded in later milestones."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from .urls import realm_endpoints


def write_docs(config: dict[str, Any], out_dir: Path) -> None:
    docs_dir = out_dir / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    settings = config["settings"]
    pages = []
    for realm in config["realms"]:
        pages.append(_realm_page(settings, realm))
        (docs_dir / f"{realm['name']}.html").write_text(pages[-1], encoding="utf-8")
    (docs_dir / "index.html").write_text(_index_page(settings, config["realms"]), encoding="utf-8")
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
                "clients": [
                    {
                        "client_id": client["client_id"],
                        "type": client["type"],
                        "secret": client["secret"],
                    }
                    for client in realm["clients"]
                ],
                "users": [
                    {"username": user["username"], "password": user["password"]}
                    for user in realm["users"]
                ],
            }
            for realm in config["realms"]
        ],
    }


def _index_page(settings: dict[str, Any], realms: list[dict[str, Any]]) -> str:
    items = "\n".join(
        f'<li><a href="{html.escape(realm["name"])}.html">{html.escape(realm["display_name"])}</a> '
        f'(<code>{html.escape(realm["name"])}</code>)</li>'
        for realm in realms
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Keycloak development stack</title>
  <style>
    body {{ font-family: sans-serif; max-width: 52rem; margin: 2rem auto; padding: 0 1rem; line-height: 1.45; }}
    code {{ background: #f3f3f3; padding: 0.1rem 0.3rem; }}
    .note {{ background: #fff6d8; padding: 0.75rem 1rem; }}
  </style>
</head>
<body>
  <h1>Keycloak development stack</h1>
  <p class="note">Local development and testing only. Do not use these credentials in production.</p>
  <p>Public Keycloak URL: <code>{html.escape(settings["public_url"])}</code></p>
  <p>Admin console: <a href="{html.escape(settings["public_url"])}/admin/">{html.escape(settings["public_url"])}/admin/</a></p>
  <p>Admin user: <code>{html.escape(settings["admin"]["username"])}</code></p>
  <h2>Realms</h2>
  <ul>
    {items}
  </ul>
</body>
</html>
"""


def _realm_page(settings: dict[str, Any], realm: dict[str, Any]) -> str:
    endpoints = realm_endpoints(settings["public_url"], realm["name"])
    endpoint_rows = "\n".join(
        f"<tr><th>{html.escape(name)}</th><td><code>{html.escape(url)}</code></td></tr>"
        for name, url in endpoints.items()
    )
    client_rows = "\n".join(
        "<tr>"
        f"<td><code>{html.escape(client['client_id'])}</code></td>"
        f"<td>{html.escape(client['type'])}</td>"
        f"<td><code>{html.escape(client['secret'] or '—')}</code></td>"
        "</tr>"
        for client in realm["clients"]
    )
    user_rows = "\n".join(
        "<tr>"
        f"<td><code>{html.escape(user['username'])}</code></td>"
        f"<td><code>{html.escape(user['password'])}</code></td>"
        f"<td>{html.escape(', '.join(user['realm_roles']) or '—')}</td>"
        "</tr>"
        for user in realm["users"]
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(realm["display_name"])}</title>
  <style>
    body {{ font-family: sans-serif; max-width: 60rem; margin: 2rem auto; padding: 0 1rem; line-height: 1.45; }}
    table {{ border-collapse: collapse; width: 100%; margin-bottom: 1.5rem; }}
    th, td {{ border: 1px solid #ccc; padding: 0.4rem 0.5rem; text-align: left; vertical-align: top; }}
    code {{ background: #f3f3f3; padding: 0.1rem 0.3rem; }}
  </style>
</head>
<body>
  <p><a href="index.html">All realms</a></p>
  <h1>{html.escape(realm["display_name"])}</h1>
  <p>Realm <code>{html.escape(realm["name"])}</code></p>
  <h2>Endpoints</h2>
  <table>{endpoint_rows}</table>
  <h2>Clients</h2>
  <table>
    <tr><th>Client ID</th><th>Type</th><th>Secret</th></tr>
    {client_rows}
  </table>
  <h2>Users</h2>
  <table>
    <tr><th>Username</th><th>Password</th><th>Realm roles</th></tr>
    {user_rows}
  </table>
</body>
</html>
"""
