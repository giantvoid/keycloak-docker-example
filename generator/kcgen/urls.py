"""URL helpers derived from init.yaml settings."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse


def normalize_url(value: str) -> str:
    return value.rstrip("/")


def origin_of(url: str) -> str:
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        return url.rstrip("/")
    return f"{parsed.scheme}://{parsed.netloc}"


def expand_placeholders(value: str, settings: dict[str, Any]) -> str:
    public_url = normalize_url(str(settings["public_url"]))
    docs_url = normalize_url(str(settings["docs_url"]))
    replacements = {
        "{public_url}": public_url,
        "{docs_url}": docs_url,
        "{public_origin}": origin_of(public_url),
        "{docs_origin}": origin_of(docs_url),
    }
    expanded = value
    for needle, replacement in replacements.items():
        expanded = expanded.replace(needle, replacement)
    return expanded


def realm_endpoints(public_url: str, realm: str) -> dict[str, str]:
    base = f"{normalize_url(public_url)}/realms/{realm}"
    oidc = f"{base}/protocol/openid-connect"
    return {
        "issuer": base,
        "discovery": f"{base}/.well-known/openid-configuration",
        "authorization": f"{oidc}/auth",
        "token": f"{oidc}/token",
        "userinfo": f"{oidc}/userinfo",
        "introspection": f"{oidc}/token/introspect",
        "logout": f"{oidc}/logout",
        "jwks": f"{oidc}/certs",
        "account": f"{base}/account",
        "admin_console": f"{normalize_url(public_url)}/admin/{realm}/console/",
    }
