"""Built-in OpenID Connect client scopes that Keycloak expects on import.

If a realm JSON lists clientScopes, Keycloak uses that list as the full set.
The generator therefore always includes the standard scopes and then appends
the custom scopes from init.yaml.
"""

from __future__ import annotations

from typing import Any


def builtin_client_scopes() -> list[dict[str, Any]]:
    return [
        _scope("profile", "OpenID Connect built-in scope: profile", [
            _user_property("username", "preferred_username"),
            _user_property("firstName", "given_name"),
            _user_property("lastName", "family_name"),
            _user_attribute("full name", "name"),
        ]),
        _scope("email", "OpenID Connect built-in scope: email", [
            _user_property("email", "email"),
            _user_property("emailVerified", "email_verified", json_type="boolean"),
        ]),
        _scope("roles", "OpenID Connect scope for add user roles to the access token", [
            {
                "name": "realm roles",
                "protocol": "openid-connect",
                "protocolMapper": "oidc-usermodel-realm-role-mapper",
                "consentRequired": False,
                "config": {
                    "claim.name": "realm_access.roles",
                    "jsonType.label": "String",
                    "multivalued": "true",
                    "access.token.claim": "true",
                    "id.token.claim": "false",
                },
            },
            {
                "name": "client roles",
                "protocol": "openid-connect",
                "protocolMapper": "oidc-usermodel-client-role-mapper",
                "consentRequired": False,
                "config": {
                    "claim.name": "resource_access.${client_id}.roles",
                    "jsonType.label": "String",
                    "multivalued": "true",
                    "access.token.claim": "true",
                    "id.token.claim": "false",
                },
            },
        ]),
        _scope("web-origins", "OpenID Connect scope for add allowed web origins to the access token", [
            {
                "name": "allowed web origins",
                "protocol": "openid-connect",
                "protocolMapper": "oidc-allowed-origins-mapper",
                "consentRequired": False,
                "config": {},
            }
        ]),
        _scope("offline_access", "OpenID Connect built-in scope: offline_access", []),
        _scope("address", "OpenID Connect built-in scope: address", []),
        _scope("phone", "OpenID Connect built-in scope: phone", []),
        _scope("microprofile-jwt", "MicroProfile/JWT specific claims", [
            {
                "name": "upn",
                "protocol": "openid-connect",
                "protocolMapper": "oidc-usermodel-property-mapper",
                "consentRequired": False,
                "config": {
                    "user.attribute": "username",
                    "claim.name": "upn",
                    "jsonType.label": "String",
                    "access.token.claim": "true",
                },
            },
            {
                "name": "groups",
                "protocol": "openid-connect",
                "protocolMapper": "oidc-usermodel-realm-role-mapper",
                "consentRequired": False,
                "config": {
                    "claim.name": "groups",
                    "multivalued": "true",
                    "access.token.claim": "true",
                },
            },
        ]),
    ]


def _scope(name: str, description: str, mappers: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "name": name,
        "description": description,
        "protocol": "openid-connect",
        "attributes": {
            "include.in.token.scope": "true",
            "display.on.consent.screen": "false",
        },
        "protocolMappers": mappers,
    }


def _user_property(prop: str, claim: str, json_type: str = "String") -> dict[str, Any]:
    return {
        "name": claim,
        "protocol": "openid-connect",
        "protocolMapper": "oidc-usermodel-property-mapper",
        "consentRequired": False,
        "config": {
            "user.attribute": prop,
            "claim.name": claim,
            "jsonType.label": json_type,
            "id.token.claim": "true",
            "access.token.claim": "true",
            "userinfo.token.claim": "true",
        },
    }


def _user_attribute(mapper_name: str, claim: str) -> dict[str, Any]:
    return {
        "name": mapper_name,
        "protocol": "openid-connect",
        "protocolMapper": "oidc-full-name-mapper",
        "consentRequired": False,
        "config": {
            "id.token.claim": "true",
            "access.token.claim": "true",
            "userinfo.token.claim": "true",
        },
    }
