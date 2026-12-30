"""Validate the slim init.yaml format and apply defaults."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from .errors import ConfigError
from .load import line_of

REALM_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
CLIENT_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9._@+-]+$")

CLIENT_TYPES = {"public", "confidential", "bearer-only", "service-account"}
MAPPER_TYPES = {"audience", "user-attribute", "hardcoded-claim", "realm-role", "client-role"}

DEFAULT_SETTINGS = {
    "public_url": "http://localhost:8080",
    "docs_url": "http://localhost:8000",
    "http_enabled": True,
    "ports": {"keycloak": 8080, "docs": 8000},
    "admin": {"username": "admin", "password": "admin-dev-only"},
    "postgres": {
        "database": "keycloak",
        "username": "keycloak",
        "password": "keycloak-dev-only",
    },
}

DEFAULT_TOKENS = {
    "access_token_lifespan": 300,
    "sso_session_idle": 1800,
    "sso_session_max": 36000,
    "offline_session_idle": 2592000,
}


class Validator:
    def __init__(self, data: dict[str, Any], lines: dict[str, int], path: str):
        self.data = data
        self.lines = lines
        self.path = path

    def fail(self, field: str, message: str) -> None:
        raise ConfigError(message, path=self.path, line=line_of(self.lines, field), field=field)

    def expect_mapping(self, value: Any, field: str) -> dict[str, Any]:
        if not isinstance(value, dict):
            self.fail(field, "must be a mapping")
        return value

    def expect_list(self, value: Any, field: str) -> list[Any]:
        if value is None:
            return []
        if not isinstance(value, list):
            self.fail(field, "must be a list")
        return value

    def expect_str(self, value: Any, field: str, *, allow_empty: bool = False) -> str:
        if not isinstance(value, str):
            self.fail(field, "must be a string")
        if not allow_empty and not value.strip():
            self.fail(field, "must not be empty")
        return value

    def expect_bool(self, value: Any, field: str) -> bool:
        if not isinstance(value, bool):
            self.fail(field, "must be true or false")
        return value

    def expect_int(self, value: Any, field: str, *, minimum: int | None = None) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            self.fail(field, "must be an integer")
        if minimum is not None and value < minimum:
            self.fail(field, f"must be >= {minimum}")
        return value

    def unknown_keys(self, mapping: dict[str, Any], allowed: set[str], field: str) -> None:
        extra = sorted(set(mapping) - allowed)
        if extra:
            self.fail(field, f"unknown field(s): {', '.join(extra)}")


def validate_config(data: dict[str, Any], lines: dict[str, int], path: str) -> dict[str, Any]:
    v = Validator(data, lines, path)
    v.unknown_keys(data, {"settings", "realms"}, "$")

    settings = _validate_settings(v, data.get("settings", {}), "settings")
    realms_raw = data.get("realms")
    if realms_raw is None:
        v.fail("realms", "at least one realm is required")
    realms_list = v.expect_list(realms_raw, "realms")
    if not realms_list:
        v.fail("realms", "at least one realm is required")

    realms: list[dict[str, Any]] = []
    seen_realms: set[str] = set()
    for index, realm_raw in enumerate(realms_list):
        field = f"realms[{index}]"
        realm = _validate_realm(v, realm_raw, field, settings)
        name = realm["name"]
        if name in seen_realms:
            v.fail(f"{field}.name", f"duplicate realm name '{name}'")
        seen_realms.add(name)
        realms.append(realm)

    return {"settings": settings, "realms": realms}


def _validate_settings(v: Validator, raw: Any, field: str) -> dict[str, Any]:
    if raw is None:
        raw = {}
    mapping = v.expect_mapping(raw, field)
    v.unknown_keys(
        mapping,
        {"public_url", "docs_url", "http_enabled", "ports", "admin", "postgres"},
        field,
    )

    public_url = v.expect_str(mapping.get("public_url", DEFAULT_SETTINGS["public_url"]), f"{field}.public_url")
    docs_url = v.expect_str(mapping.get("docs_url", DEFAULT_SETTINGS["docs_url"]), f"{field}.docs_url")
    _validate_http_url(v, public_url, f"{field}.public_url")
    _validate_http_url(v, docs_url, f"{field}.docs_url")

    http_enabled = mapping.get("http_enabled", DEFAULT_SETTINGS["http_enabled"])
    http_enabled = v.expect_bool(http_enabled, f"{field}.http_enabled")

    ports_raw = mapping.get("ports", {})
    ports_map = v.expect_mapping(ports_raw if ports_raw is not None else {}, f"{field}.ports")
    v.unknown_keys(ports_map, {"keycloak", "docs"}, f"{field}.ports")
    keycloak_port = v.expect_int(ports_map.get("keycloak", DEFAULT_SETTINGS["ports"]["keycloak"]), f"{field}.ports.keycloak", minimum=1)
    docs_port = v.expect_int(ports_map.get("docs", DEFAULT_SETTINGS["ports"]["docs"]), f"{field}.ports.docs", minimum=1)
    if keycloak_port > 65535:
        v.fail(f"{field}.ports.keycloak", "must be <= 65535")
    if docs_port > 65535:
        v.fail(f"{field}.ports.docs", "must be <= 65535")
    if keycloak_port == docs_port:
        v.fail(f"{field}.ports", "keycloak and docs ports must be different")

    admin_raw = mapping.get("admin", {})
    admin_map = v.expect_mapping(admin_raw if admin_raw is not None else {}, f"{field}.admin")
    v.unknown_keys(admin_map, {"username", "password"}, f"{field}.admin")
    admin_user = v.expect_str(admin_map.get("username", DEFAULT_SETTINGS["admin"]["username"]), f"{field}.admin.username")
    admin_password = v.expect_str(admin_map.get("password", DEFAULT_SETTINGS["admin"]["password"]), f"{field}.admin.password")

    pg_raw = mapping.get("postgres", {})
    pg_map = v.expect_mapping(pg_raw if pg_raw is not None else {}, f"{field}.postgres")
    v.unknown_keys(pg_map, {"database", "username", "password"}, f"{field}.postgres")
    pg_db = v.expect_str(pg_map.get("database", DEFAULT_SETTINGS["postgres"]["database"]), f"{field}.postgres.database")
    pg_user = v.expect_str(pg_map.get("username", DEFAULT_SETTINGS["postgres"]["username"]), f"{field}.postgres.username")
    pg_password = v.expect_str(pg_map.get("password", DEFAULT_SETTINGS["postgres"]["password"]), f"{field}.postgres.password")

    public_parsed = urlparse(public_url)
    docs_parsed = urlparse(docs_url)
    if public_parsed.scheme == "http" and not http_enabled:
        v.fail(f"{field}.http_enabled", "must be true when public_url uses http")
    if public_parsed.port and public_parsed.port != keycloak_port and public_parsed.hostname in {"localhost", "127.0.0.1"}:
        v.fail(
            f"{field}.public_url",
            f"port {public_parsed.port} does not match settings.ports.keycloak ({keycloak_port})",
        )
    if docs_parsed.port and docs_parsed.port != docs_port and docs_parsed.hostname in {"localhost", "127.0.0.1"}:
        v.fail(
            f"{field}.docs_url",
            f"port {docs_parsed.port} does not match settings.ports.docs ({docs_port})",
        )

    return {
        "public_url": public_url.rstrip("/"),
        "docs_url": docs_url.rstrip("/"),
        "http_enabled": http_enabled,
        "ports": {"keycloak": keycloak_port, "docs": docs_port},
        "admin": {"username": admin_user, "password": admin_password},
        "postgres": {"database": pg_db, "username": pg_user, "password": pg_password},
    }


def _validate_http_url(v: Validator, value: str, field: str) -> None:
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        v.fail(field, "must be an absolute http or https URL")


def _validate_realm(v: Validator, raw: Any, field: str, settings: dict[str, Any]) -> dict[str, Any]:
    mapping = v.expect_mapping(raw, field)
    v.unknown_keys(
        mapping,
        {
            "name",
            "display_name",
            "enabled",
            "login_with_email",
            "roles",
            "groups",
            "clients",
            "users",
            "client_scopes",
            "tokens",
            "keycloak",
            "raw",
        },
        field,
    )

    name = v.expect_str(mapping.get("name"), f"{field}.name")
    if not REALM_NAME_RE.match(name):
        v.fail(f"{field}.name", "may only contain letters, digits, '.', '_' and '-'")

    display_name = mapping.get("display_name", name)
    display_name = v.expect_str(display_name, f"{field}.display_name")
    enabled = v.expect_bool(mapping.get("enabled", True), f"{field}.enabled")
    login_with_email = v.expect_bool(mapping.get("login_with_email", True), f"{field}.login_with_email")

    roles = _validate_roles(v, mapping.get("roles", {}), f"{field}.roles")
    groups = _validate_groups(v, mapping.get("groups", []), f"{field}.groups", roles)
    clients = _validate_clients(v, mapping.get("clients", []), f"{field}.clients", roles, settings)
    users = _validate_users(v, mapping.get("users", []), f"{field}.users", roles, groups, clients)
    scopes = _validate_scopes(v, mapping.get("client_scopes", []), f"{field}.client_scopes", clients)
    tokens = _validate_tokens(v, mapping.get("tokens", {}), f"{field}.tokens")

    overlay = None
    overlay_field = None
    if "keycloak" in mapping and "raw" in mapping:
        v.fail(field, "use either 'keycloak' or 'raw', not both")
    if "keycloak" in mapping:
        overlay = mapping.get("keycloak")
        overlay_field = f"{field}.keycloak"
    elif "raw" in mapping:
        overlay = mapping.get("raw")
        overlay_field = f"{field}.raw"
    if overlay is not None:
        overlay = v.expect_mapping(overlay, overlay_field or field)

    _assign_scopes_to_clients(clients, scopes)

    return {
        "name": name,
        "display_name": display_name,
        "enabled": enabled,
        "login_with_email": login_with_email,
        "roles": roles,
        "groups": groups,
        "clients": clients,
        "users": users,
        "client_scopes": scopes,
        "tokens": tokens,
        "overlay": overlay,
    }


def _validate_roles(v: Validator, raw: Any, field: str) -> dict[str, Any]:
    if raw is None:
        raw = {}
    mapping = v.expect_mapping(raw, field)
    v.unknown_keys(mapping, {"realm", "clients"}, field)

    realm_roles = []
    seen = set()
    for index, item in enumerate(v.expect_list(mapping.get("realm", []), f"{field}.realm")):
        item_field = f"{field}.realm[{index}]"
        role = _role_entry(v, item, item_field)
        if role["name"] in seen:
            v.fail(f"{item_field}.name" if isinstance(item, dict) else item_field, f"duplicate realm role '{role['name']}'")
        seen.add(role["name"])
        realm_roles.append(role)

    client_roles: dict[str, list[dict[str, str]]] = {}
    clients_raw = mapping.get("clients", {})
    clients_map = v.expect_mapping(clients_raw if clients_raw is not None else {}, f"{field}.clients")
    for client_id, role_list in clients_map.items():
        client_field = f"{field}.clients.{client_id}"
        if not isinstance(client_id, str) or not client_id:
            v.fail(f"{field}.clients", "client role keys must be client IDs")
        seen_client = set()
        entries = []
        for index, item in enumerate(v.expect_list(role_list, client_field)):
            item_field = f"{client_field}[{index}]"
            role = _role_entry(v, item, item_field)
            if role["name"] in seen_client:
                v.fail(item_field, f"duplicate client role '{role['name']}'")
            seen_client.add(role["name"])
            entries.append(role)
        client_roles[client_id] = entries

    return {"realm": realm_roles, "clients": client_roles}


def _role_entry(v: Validator, item: Any, field: str) -> dict[str, str]:
    if isinstance(item, str):
        name = v.expect_str(item, field)
        return {"name": name, "description": ""}
    mapping = v.expect_mapping(item, field)
    v.unknown_keys(mapping, {"name", "description"}, field)
    name = v.expect_str(mapping.get("name"), f"{field}.name")
    description = mapping.get("description", "")
    if description is None:
        description = ""
    description = v.expect_str(description, f"{field}.description", allow_empty=True)
    return {"name": name, "description": description}


def _validate_groups(v: Validator, raw: Any, field: str, roles: dict[str, Any]) -> list[dict[str, Any]]:
    groups = []
    seen = set()
    realm_role_names = {role["name"] for role in roles["realm"]}
    for index, item in enumerate(v.expect_list(raw, field)):
        item_field = f"{field}[{index}]"
        mapping = v.expect_mapping(item, item_field)
        v.unknown_keys(mapping, {"name", "path", "realm_roles", "client_roles", "attributes"}, item_field)
        name = v.expect_str(mapping.get("name"), f"{item_field}.name")
        path = mapping.get("path", f"/{name}")
        path = v.expect_str(path, f"{item_field}.path")
        if not path.startswith("/"):
            v.fail(f"{item_field}.path", "must start with '/'")
        if path in seen or name in seen:
            v.fail(f"{item_field}.name", f"duplicate group '{name}'")
        seen.add(path)
        seen.add(name)
        realm_roles = _string_list(v, mapping.get("realm_roles", []), f"{item_field}.realm_roles")
        for role_index, role_name in enumerate(realm_roles):
            if role_name not in realm_role_names:
                v.fail(f"{item_field}.realm_roles[{role_index}]", f"unknown realm role '{role_name}'")
        client_roles = _client_role_map(v, mapping.get("client_roles", {}), f"{item_field}.client_roles", roles)
        attributes = _attributes(v, mapping.get("attributes", {}), f"{item_field}.attributes")
        groups.append(
            {
                "name": name,
                "path": path,
                "realm_roles": realm_roles,
                "client_roles": client_roles,
                "attributes": attributes,
            }
        )
    return groups


def _validate_clients(
    v: Validator,
    raw: Any,
    field: str,
    roles: dict[str, Any],
    settings: dict[str, Any],
) -> list[dict[str, Any]]:
    clients = []
    seen = set()
    for index, item in enumerate(v.expect_list(raw, field)):
        item_field = f"{field}[{index}]"
        mapping = v.expect_mapping(item, item_field)
        v.unknown_keys(
            mapping,
            {
                "client_id",
                "name",
                "description",
                "type",
                "secret",
                "enabled",
                "standard_flow",
                "direct_access_grants",
                "service_accounts",
                "pkce",
                "redirect_uris",
                "web_origins",
                "post_logout_redirect_uris",
                "default_client_scopes",
                "optional_client_scopes",
                "service_account_roles",
            },
            item_field,
        )
        client_id = v.expect_str(mapping.get("client_id"), f"{item_field}.client_id")
        if not CLIENT_ID_RE.match(client_id):
            v.fail(f"{item_field}.client_id", "may only contain letters, digits, '.', '_' and '-'")
        if client_id in seen:
            v.fail(f"{item_field}.client_id", f"duplicate client_id '{client_id}'")
        seen.add(client_id)

        client_type = v.expect_str(mapping.get("type"), f"{item_field}.type")
        if client_type not in CLIENT_TYPES:
            v.fail(f"{item_field}.type", f"must be one of: {', '.join(sorted(CLIENT_TYPES))}")

        name = v.expect_str(mapping.get("name", client_id), f"{item_field}.name")
        description = mapping.get("description", "")
        description = v.expect_str(description if description is not None else "", f"{item_field}.description", allow_empty=True)
        enabled = v.expect_bool(mapping.get("enabled", True), f"{item_field}.enabled")

        defaults = _client_defaults(client_type)
        standard_flow = v.expect_bool(mapping.get("standard_flow", defaults["standard_flow"]), f"{item_field}.standard_flow")
        direct_access = v.expect_bool(
            mapping.get("direct_access_grants", defaults["direct_access_grants"]),
            f"{item_field}.direct_access_grants",
        )
        service_accounts = v.expect_bool(
            mapping.get("service_accounts", defaults["service_accounts"]),
            f"{item_field}.service_accounts",
        )
        pkce = v.expect_bool(mapping.get("pkce", defaults["pkce"]), f"{item_field}.pkce")

        secret = mapping.get("secret")
        if client_type == "public":
            if secret not in (None, ""):
                v.fail(f"{item_field}.secret", "public clients must not set a secret")
            secret = None
            if service_accounts:
                v.fail(f"{item_field}.service_accounts", "public clients cannot use service accounts")
        else:
            if secret is None:
                v.fail(f"{item_field}.secret", f"{client_type} clients require an explicit secret")
            secret = v.expect_str(secret, f"{item_field}.secret")

        if client_type == "bearer-only":
            if standard_flow or direct_access or service_accounts:
                v.fail(item_field, "bearer-only clients cannot enable login or service-account grants")
        if client_type == "service-account" and not service_accounts:
            v.fail(f"{item_field}.service_accounts", "service-account clients must enable service accounts")

        redirect_uris = [
            _expand_uri(v, uri, f"{item_field}.redirect_uris[{i}]", settings)
            for i, uri in enumerate(_string_list(v, mapping.get("redirect_uris", []), f"{item_field}.redirect_uris"))
        ]
        web_origins = [
            _expand_uri(v, uri, f"{item_field}.web_origins[{i}]", settings)
            for i, uri in enumerate(_string_list(v, mapping.get("web_origins", []), f"{item_field}.web_origins"))
        ]
        post_logout = [
            _expand_uri(v, uri, f"{item_field}.post_logout_redirect_uris[{i}]", settings)
            for i, uri in enumerate(
                _string_list(v, mapping.get("post_logout_redirect_uris", []), f"{item_field}.post_logout_redirect_uris")
            )
        ]

        if standard_flow and not redirect_uris:
            v.fail(f"{item_field}.redirect_uris", "required when the standard/authorization-code flow is enabled")
        if pkce and client_type != "public":
            v.fail(f"{item_field}.pkce", "PKCE is supported for public clients in this format")
        if pkce and not standard_flow:
            v.fail(f"{item_field}.pkce", "requires standard_flow to be enabled")

        default_scopes = _string_list(v, mapping.get("default_client_scopes", []), f"{item_field}.default_client_scopes")
        optional_scopes = _string_list(v, mapping.get("optional_client_scopes", []), f"{item_field}.optional_client_scopes")

        sa_roles_raw = mapping.get("service_account_roles", {})
        sa_field = f"{item_field}.service_account_roles"
        sa_map = v.expect_mapping(sa_roles_raw if sa_roles_raw is not None else {}, sa_field)
        v.unknown_keys(sa_map, {"realm", "clients"}, sa_field)
        sa_realm = _string_list(v, sa_map.get("realm", []), f"{sa_field}.realm")
        realm_role_names = {role["name"] for role in roles["realm"]}
        for role_index, role_name in enumerate(sa_realm):
            if role_name not in realm_role_names:
                v.fail(f"{sa_field}.realm[{role_index}]", f"unknown realm role '{role_name}'")
        sa_clients = _client_role_map(v, sa_map.get("clients", {}), f"{sa_field}.clients", roles)
        if (sa_realm or sa_clients) and not service_accounts:
            v.fail(sa_field, "requires service accounts to be enabled")

        clients.append(
            {
                "client_id": client_id,
                "name": name,
                "description": description,
                "type": client_type,
                "secret": secret,
                "enabled": enabled,
                "standard_flow": standard_flow,
                "direct_access_grants": direct_access,
                "service_accounts": service_accounts,
                "pkce": pkce,
                "redirect_uris": redirect_uris,
                "web_origins": web_origins,
                "post_logout_redirect_uris": post_logout,
                "default_client_scopes": default_scopes,
                "optional_client_scopes": optional_scopes,
                "service_account_roles": {"realm": sa_realm, "clients": sa_clients},
            }
        )

    defined_client_roles = set(roles["clients"])
    known_clients = {client["client_id"] for client in clients}
    for client_id in sorted(defined_client_roles):
        if client_id not in known_clients:
            v.fail("roles.clients", f"client roles defined for unknown client '{client_id}'")
    return clients


def _client_defaults(client_type: str) -> dict[str, bool]:
    if client_type == "public":
        return {"standard_flow": True, "direct_access_grants": False, "service_accounts": False, "pkce": True}
    if client_type == "confidential":
        return {"standard_flow": True, "direct_access_grants": False, "service_accounts": False, "pkce": False}
    if client_type == "bearer-only":
        return {"standard_flow": False, "direct_access_grants": False, "service_accounts": False, "pkce": False}
    return {"standard_flow": False, "direct_access_grants": False, "service_accounts": True, "pkce": False}


def _validate_users(
    v: Validator,
    raw: Any,
    field: str,
    roles: dict[str, Any],
    groups: list[dict[str, Any]],
    clients: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    users = []
    seen = set()
    realm_role_names = {role["name"] for role in roles["realm"]}
    group_names = {group["name"] for group in groups} | {group["path"] for group in groups}
    known_clients = {client["client_id"] for client in clients}

    for index, item in enumerate(v.expect_list(raw, field)):
        item_field = f"{field}[{index}]"
        mapping = v.expect_mapping(item, item_field)
        v.unknown_keys(
            mapping,
            {
                "username",
                "password",
                "email",
                "first_name",
                "last_name",
                "enabled",
                "email_verified",
                "realm_roles",
                "client_roles",
                "groups",
                "attributes",
            },
            item_field,
        )
        username = v.expect_str(mapping.get("username"), f"{item_field}.username")
        if not USERNAME_RE.match(username):
            v.fail(f"{item_field}.username", "contains unsupported characters")
        if username in seen:
            v.fail(f"{item_field}.username", f"duplicate username '{username}'")
        seen.add(username)
        password = v.expect_str(mapping.get("password"), f"{item_field}.password")
        email = mapping.get("email", "")
        email = v.expect_str(email if email is not None else "", f"{item_field}.email", allow_empty=True)
        first_name = mapping.get("first_name", "")
        first_name = v.expect_str(first_name if first_name is not None else "", f"{item_field}.first_name", allow_empty=True)
        last_name = mapping.get("last_name", "")
        last_name = v.expect_str(last_name if last_name is not None else "", f"{item_field}.last_name", allow_empty=True)
        enabled = v.expect_bool(mapping.get("enabled", True), f"{item_field}.enabled")
        email_verified = v.expect_bool(mapping.get("email_verified", True), f"{item_field}.email_verified")

        realm_roles = _string_list(v, mapping.get("realm_roles", []), f"{item_field}.realm_roles")
        for role_index, role_name in enumerate(realm_roles):
            if role_name not in realm_role_names:
                v.fail(f"{item_field}.realm_roles[{role_index}]", f"unknown realm role '{role_name}'")

        client_roles = _client_role_map(v, mapping.get("client_roles", {}), f"{item_field}.client_roles", roles)
        for client_id in client_roles:
            if client_id not in known_clients:
                v.fail(f"{item_field}.client_roles.{client_id}", f"unknown client '{client_id}'")

        user_groups = _string_list(v, mapping.get("groups", []), f"{item_field}.groups")
        resolved_groups = []
        for group_index, group_name in enumerate(user_groups):
            if group_name not in group_names:
                v.fail(f"{item_field}.groups[{group_index}]", f"unknown group '{group_name}'")
            resolved_groups.append(group_name if group_name.startswith("/") else f"/{group_name}")

        attributes = _attributes(v, mapping.get("attributes", {}), f"{item_field}.attributes")
        users.append(
            {
                "username": username,
                "password": password,
                "email": email,
                "first_name": first_name,
                "last_name": last_name,
                "enabled": enabled,
                "email_verified": email_verified,
                "realm_roles": realm_roles,
                "client_roles": client_roles,
                "groups": resolved_groups,
                "attributes": attributes,
            }
        )
    return users


def _validate_scopes(v: Validator, raw: Any, field: str, clients: list[dict[str, Any]]) -> list[dict[str, Any]]:
    scopes = []
    seen = set()
    known_clients = {client["client_id"] for client in clients}
    for index, item in enumerate(v.expect_list(raw, field)):
        item_field = f"{field}[{index}]"
        mapping = v.expect_mapping(item, item_field)
        v.unknown_keys(mapping, {"name", "description", "protocol", "mappers", "default_for", "optional_for"}, item_field)
        name = v.expect_str(mapping.get("name"), f"{item_field}.name")
        if name in seen:
            v.fail(f"{item_field}.name", f"duplicate client scope '{name}'")
        seen.add(name)
        description = mapping.get("description", "")
        description = v.expect_str(description if description is not None else "", f"{item_field}.description", allow_empty=True)
        protocol = v.expect_str(mapping.get("protocol", "openid-connect"), f"{item_field}.protocol")
        mappers = []
        for mapper_index, mapper_raw in enumerate(v.expect_list(mapping.get("mappers", []), f"{item_field}.mappers")):
            mapper_field = f"{item_field}.mappers[{mapper_index}]"
            mapper_map = v.expect_mapping(mapper_raw, mapper_field)
            mapper_type = v.expect_str(mapper_map.get("type"), f"{mapper_field}.type")
            if mapper_type not in MAPPER_TYPES:
                v.fail(f"{mapper_field}.type", f"must be one of: {', '.join(sorted(MAPPER_TYPES))}")
            mapper_name = v.expect_str(mapper_map.get("name", f"{name}-{mapper_type}"), f"{mapper_field}.name")
            mapper = {"name": mapper_name, "type": mapper_type}
            if mapper_type == "audience":
                v.unknown_keys(mapper_map, {"name", "type", "client_id", "custom_audience"}, mapper_field)
                client_id = mapper_map.get("client_id")
                custom = mapper_map.get("custom_audience")
                if not client_id and not custom:
                    v.fail(mapper_field, "audience mapper needs client_id or custom_audience")
                if client_id:
                    client_id = v.expect_str(client_id, f"{mapper_field}.client_id")
                    if client_id not in known_clients:
                        v.fail(f"{mapper_field}.client_id", f"unknown client '{client_id}'")
                    mapper["client_id"] = client_id
                if custom:
                    mapper["custom_audience"] = v.expect_str(custom, f"{mapper_field}.custom_audience")
            elif mapper_type == "user-attribute":
                v.unknown_keys(mapper_map, {"name", "type", "attribute", "claim", "json_type"}, mapper_field)
                mapper["attribute"] = v.expect_str(mapper_map.get("attribute"), f"{mapper_field}.attribute")
                mapper["claim"] = v.expect_str(mapper_map.get("claim", mapper["attribute"]), f"{mapper_field}.claim")
                mapper["json_type"] = v.expect_str(mapper_map.get("json_type", "String"), f"{mapper_field}.json_type")
            elif mapper_type == "hardcoded-claim":
                v.unknown_keys(mapper_map, {"name", "type", "claim", "value", "json_type"}, mapper_field)
                mapper["claim"] = v.expect_str(mapper_map.get("claim"), f"{mapper_field}.claim")
                mapper["value"] = v.expect_str(str(mapper_map.get("value")), f"{mapper_field}.value")
                mapper["json_type"] = v.expect_str(mapper_map.get("json_type", "String"), f"{mapper_field}.json_type")
            elif mapper_type in {"realm-role", "client-role"}:
                allowed = {"name", "type", "claim"}
                if mapper_type == "client-role":
                    allowed.add("client_id")
                v.unknown_keys(mapper_map, allowed, mapper_field)
                mapper["claim"] = v.expect_str(mapper_map.get("claim", "roles"), f"{mapper_field}.claim")
                if mapper_type == "client-role":
                    mapper["client_id"] = v.expect_str(mapper_map.get("client_id"), f"{mapper_field}.client_id")
            mappers.append(mapper)

        default_for = _string_list(v, mapping.get("default_for", []), f"{item_field}.default_for")
        optional_for = _string_list(v, mapping.get("optional_for", []), f"{item_field}.optional_for")
        for client_index, client_id in enumerate(default_for):
            if client_id not in known_clients:
                v.fail(f"{item_field}.default_for[{client_index}]", f"unknown client '{client_id}'")
        for client_index, client_id in enumerate(optional_for):
            if client_id not in known_clients:
                v.fail(f"{item_field}.optional_for[{client_index}]", f"unknown client '{client_id}'")
        scopes.append(
            {
                "name": name,
                "description": description,
                "protocol": protocol,
                "mappers": mappers,
                "default_for": default_for,
                "optional_for": optional_for,
            }
        )
    return scopes


def _assign_scopes_to_clients(clients: list[dict[str, Any]], scopes: list[dict[str, Any]]) -> None:
    by_id = {client["client_id"]: client for client in clients}
    for scope in scopes:
        for client_id in scope["default_for"]:
            client = by_id[client_id]
            if scope["name"] not in client["default_client_scopes"]:
                client["default_client_scopes"].append(scope["name"])
        for client_id in scope["optional_for"]:
            client = by_id[client_id]
            if scope["name"] not in client["optional_client_scopes"]:
                client["optional_client_scopes"].append(scope["name"])


def _validate_tokens(v: Validator, raw: Any, field: str) -> dict[str, int]:
    if raw is None:
        raw = {}
    mapping = v.expect_mapping(raw, field)
    v.unknown_keys(mapping, set(DEFAULT_TOKENS), field)
    tokens = {}
    for key, default in DEFAULT_TOKENS.items():
        tokens[key] = v.expect_int(mapping.get(key, default), f"{field}.{key}", minimum=1)
    return tokens


def _string_list(v: Validator, raw: Any, field: str) -> list[str]:
    values = []
    for index, item in enumerate(v.expect_list(raw, field)):
        values.append(v.expect_str(item, f"{field}[{index}]"))
    return values


def _client_role_map(v: Validator, raw: Any, field: str, roles: dict[str, Any]) -> dict[str, list[str]]:
    mapping = v.expect_mapping(raw if raw is not None else {}, field)
    result: dict[str, list[str]] = {}
    for client_id, role_list in mapping.items():
        if not isinstance(client_id, str) or not client_id:
            v.fail(field, "client role keys must be client IDs")
        names = _string_list(v, role_list, f"{field}.{client_id}")
        defined = {role["name"] for role in roles["clients"].get(client_id, [])}
        if client_id not in roles["clients"]:
            v.fail(f"{field}.{client_id}", f"no client roles defined for '{client_id}'")
        for index, role_name in enumerate(names):
            if role_name not in defined:
                v.fail(f"{field}.{client_id}[{index}]", f"unknown client role '{role_name}' for '{client_id}'")
        result[client_id] = names
    return result


def _attributes(v: Validator, raw: Any, field: str) -> dict[str, list[str]]:
    mapping = v.expect_mapping(raw if raw is not None else {}, field)
    result: dict[str, list[str]] = {}
    for key, value in mapping.items():
        if not isinstance(key, str) or not key:
            v.fail(field, "attribute names must be strings")
        attr_field = f"{field}.{key}"
        if isinstance(value, str):
            result[key] = [value]
        elif isinstance(value, list):
            result[key] = [v.expect_str(item, f"{attr_field}[{i}]") for i, item in enumerate(value)]
        else:
            v.fail(attr_field, "must be a string or a list of strings")
    return result


def _expand_uri(v: Validator, value: str, field: str, settings: dict[str, Any]) -> str:
    from .urls import expand_placeholders

    expanded = expand_placeholders(value, settings)
    if expanded in {"+", "*"}:
        return expanded
    if "://" not in expanded and not expanded.startswith("/"):
        # Allow Keycloak wildcard host patterns such as http://localhost:3000/*
        if not expanded.startswith("http://") and not expanded.startswith("https://"):
            v.fail(field, "must be an absolute URL, a placeholder, or '+'")
    return expanded
