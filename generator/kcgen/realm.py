"""Convert a validated realm into a Keycloak RealmRepresentation."""

from __future__ import annotations

from typing import Any

from .builtin_scopes import builtin_client_scopes
from .merge import deep_merge

BUILTIN_DEFAULT_SCOPES = ["profile", "email", "roles", "web-origins"]
BUILTIN_OPTIONAL_SCOPES = ["offline_access", "address", "phone", "microprofile-jwt"]


def build_realm_representation(realm: dict[str, Any]) -> dict[str, Any]:
    representation: dict[str, Any] = {
        "realm": realm["name"],
        "enabled": realm["enabled"],
        "displayName": realm["display_name"],
        "sslRequired": "none",
        "registrationAllowed": False,
        "loginWithEmailAllowed": realm["login_with_email"],
        "duplicateEmailsAllowed": False,
        "resetPasswordAllowed": True,
        "editUsernameAllowed": False,
        "bruteForceProtected": False,
        "accessTokenLifespan": realm["tokens"]["access_token_lifespan"],
        "ssoSessionIdleTimeout": realm["tokens"]["sso_session_idle"],
        "ssoSessionMaxLifespan": realm["tokens"]["sso_session_max"],
        "offlineSessionIdleTimeout": realm["tokens"]["offline_session_idle"],
        "roles": {
            "realm": [_realm_role(role) for role in realm["roles"]["realm"]],
            "client": {
                client_id: [_realm_role(role) for role in role_list]
                for client_id, role_list in realm["roles"]["clients"].items()
            },
        },
        "groups": [_group(group) for group in realm["groups"]],
        "clients": [_client(client) for client in realm["clients"]],
        "clientScopes": builtin_client_scopes() + [_client_scope(scope) for scope in realm["client_scopes"]],
        "users": _users(realm),
    }
    if realm.get("overlay"):
        representation = deep_merge(representation, realm["overlay"])
    return representation


def _realm_role(role: dict[str, str]) -> dict[str, Any]:
    item = {"name": role["name"]}
    if role.get("description"):
        item["description"] = role["description"]
    return item


def _group(group: dict[str, Any]) -> dict[str, Any]:
    item: dict[str, Any] = {
        "name": group["name"],
        "path": group["path"],
        "realmRoles": list(group["realm_roles"]),
        "clientRoles": {key: list(value) for key, value in group["client_roles"].items()},
    }
    if group["attributes"]:
        item["attributes"] = group["attributes"]
    return item


def _client(client: dict[str, Any]) -> dict[str, Any]:
    public = client["type"] == "public"
    # Keycloak removed dedicated bearer-only clients. A resource server is a
    # confidential client with interactive and service-account grants disabled.
    item: dict[str, Any] = {
        "clientId": client["client_id"],
        "name": client["name"],
        "description": client["description"],
        "enabled": client["enabled"],
        "protocol": "openid-connect",
        "publicClient": public,
        "bearerOnly": False,
        "standardFlowEnabled": client["standard_flow"],
        "implicitFlowEnabled": False,
        "directAccessGrantsEnabled": client["direct_access_grants"],
        "serviceAccountsEnabled": client["service_accounts"],
        "frontchannelLogout": True,
        "redirectUris": list(client["redirect_uris"]),
        "webOrigins": list(client["web_origins"]),
        "defaultClientScopes": _unique(BUILTIN_DEFAULT_SCOPES + client["default_client_scopes"]),
        "optionalClientScopes": _unique(BUILTIN_OPTIONAL_SCOPES + client["optional_client_scopes"]),
        "attributes": {},
    }
    if client["secret"]:
        item["secret"] = client["secret"]
    if client["pkce"]:
        item["attributes"]["pkce.code.challenge.method"] = "S256"
    if client["post_logout_redirect_uris"]:
        item["attributes"]["post.logout.redirect.uris"] = "##".join(client["post_logout_redirect_uris"])
    if client["type"] == "bearer-only":
        item["attributes"]["client_credentials.use_refresh_token"] = "false"
    return item


def _client_scope(scope: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": scope["name"],
        "description": scope["description"],
        "protocol": scope["protocol"],
        "attributes": {
            "include.in.token.scope": "true",
            "display.on.consent.screen": "false",
        },
        "protocolMappers": [_mapper(mapper) for mapper in scope["mappers"]],
    }


def _mapper(mapper: dict[str, Any]) -> dict[str, Any]:
    common = {
        "name": mapper["name"],
        "protocol": "openid-connect",
        "consentRequired": False,
    }
    mapper_type = mapper["type"]
    if mapper_type == "audience":
        config = {
            "id.token.claim": "false",
            "access.token.claim": "true",
            "introspection.token.claim": "true",
        }
        if mapper.get("client_id"):
            config["included.client.audience"] = mapper["client_id"]
        if mapper.get("custom_audience"):
            config["included.custom.audience"] = mapper["custom_audience"]
        return {**common, "protocolMapper": "oidc-audience-mapper", "config": config}
    if mapper_type == "user-attribute":
        return {
            **common,
            "protocolMapper": "oidc-usermodel-attribute-mapper",
            "config": {
                "user.attribute": mapper["attribute"],
                "claim.name": mapper["claim"],
                "jsonType.label": mapper["json_type"],
                "id.token.claim": "true",
                "access.token.claim": "true",
                "userinfo.token.claim": "true",
            },
        }
    if mapper_type == "hardcoded-claim":
        return {
            **common,
            "protocolMapper": "oidc-hardcoded-claim-mapper",
            "config": {
                "claim.name": mapper["claim"],
                "claim.value": mapper["value"],
                "jsonType.label": mapper["json_type"],
                "id.token.claim": "true",
                "access.token.claim": "true",
            },
        }
    if mapper_type == "realm-role":
        return {
            **common,
            "protocolMapper": "oidc-usermodel-realm-role-mapper",
            "config": {
                "claim.name": mapper["claim"],
                "multivalued": "true",
                "access.token.claim": "true",
                "id.token.claim": "true",
            },
        }
    return {
        **common,
        "protocolMapper": "oidc-usermodel-client-role-mapper",
        "config": {
            "usermodel.clientRoleMapping.clientId": mapper["client_id"],
            "claim.name": mapper["claim"],
            "multivalued": "true",
            "access.token.claim": "true",
        },
    }


def _users(realm: dict[str, Any]) -> list[dict[str, Any]]:
    users = []
    for user in realm["users"]:
        item: dict[str, Any] = {
            "username": user["username"],
            "enabled": user["enabled"],
            "emailVerified": user["email_verified"],
            "credentials": [{"type": "password", "value": user["password"], "temporary": False}],
            "realmRoles": list(user["realm_roles"]),
            "clientRoles": {key: list(value) for key, value in user["client_roles"].items()},
            "groups": list(user["groups"]),
        }
        if user["email"]:
            item["email"] = user["email"]
        if user["first_name"]:
            item["firstName"] = user["first_name"]
        if user["last_name"]:
            item["lastName"] = user["last_name"]
        if user["attributes"]:
            item["attributes"] = user["attributes"]
        users.append(item)

    for client in realm["clients"]:
        if not client["service_accounts"]:
            continue
        roles = client["service_account_roles"]
        users.append(
            {
                "username": f"service-account-{client['client_id']}",
                "enabled": True,
                "serviceAccountClientId": client["client_id"],
                "realmRoles": list(roles["realm"]),
                "clientRoles": {key: list(value) for key, value in roles["clients"].items()},
            }
        )
    return users


def _unique(values: list[str]) -> list[str]:
    seen = set()
    result = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result
