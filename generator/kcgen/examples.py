"""Generate example client configurations from a validated init.yaml."""

from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path
from typing import Any
from urllib.parse import quote

from .urls import realm_endpoints

# Example apps use ports that do not collide with Keycloak (8080) or the docs site (8000).
# Each extra realm shifts the ports so two generated apps can run side by side.
_SPRING_PORT = 8081
_QUARKUS_PORT = 8082
_NODE_PORT = 3000


def write_examples(config: dict[str, Any], out_dir: Path) -> dict[str, list[dict[str, Any]]]:
    """Write generated/examples and return per-realm artifacts for the docs page."""
    examples_dir = out_dir / "examples"
    if examples_dir.exists():
        shutil.rmtree(examples_dir)
    examples_dir.mkdir(parents=True)

    (examples_dir / "README.txt").write_text(
        "Generated from init.yaml. Development values only.\n"
        "These files are replaced on every ./kc.sh generate, up, or reload.\n"
        "Do not commit them. Download links are also on the docs site.\n",
        encoding="utf-8",
    )

    artifacts: dict[str, list[dict[str, Any]]] = {}
    for index, realm in enumerate(config["realms"]):
        artifacts[realm["name"]] = _write_realm_examples(config, realm, index, examples_dir)

    docs_examples = out_dir / "docs" / "examples"
    if docs_examples.exists():
        shutil.rmtree(docs_examples)
    shutil.copytree(examples_dir, docs_examples)
    return artifacts


def example_app_ports(index: int) -> dict[str, int]:
    shift = index * 10
    return {
        "spring": _SPRING_PORT + shift,
        "quarkus": _QUARKUS_PORT + shift,
        "node": _NODE_PORT + index,
    }


def spring_login_redirect(realm: dict[str, Any], index: int) -> str | None:
    client = _login_client(realm)
    if not client:
        return None
    port = example_app_ports(index)["spring"]
    return f"http://localhost:{port}/login/oauth2/code/{client['client_id']}"


def _write_realm_examples(
    config: dict[str, Any],
    realm: dict[str, Any],
    index: int,
    examples_dir: Path,
) -> list[dict[str, Any]]:
    settings = config["settings"]
    endpoints = realm_endpoints(settings["public_url"], realm["name"])
    ports = example_app_ports(index)
    realm_dir = examples_dir / realm["name"]
    realm_dir.mkdir()

    files: list[tuple[str, str, str, str, bool]] = []

    spring_yaml = _spring_application(realm, endpoints, ports)
    spring_java = _spring_security(realm, endpoints)
    _write(realm_dir / "spring-boot" / "application.yaml", spring_yaml)
    _write(realm_dir / "spring-boot" / "SecurityConfig.java", spring_java)
    files.append(
        (
            "Spring Boot",
            "spring-boot/application.yaml",
            "Resource server, OAuth2 login, and client-credentials settings.",
            spring_yaml,
            True,
        )
    )
    files.append(
        (
            "Spring Boot",
            "spring-boot/SecurityConfig.java",
            "JWT role mapping for realm roles and resource-server client roles.",
            spring_java,
            False,
        )
    )

    quarkus_props = _quarkus_properties(realm, endpoints, ports)
    quarkus_java = _quarkus_resource(realm)
    _write(realm_dir / "quarkus" / "application.properties", quarkus_props)
    _write(realm_dir / "quarkus" / "ApiResource.java", quarkus_java)
    files.append(
        (
            "Quarkus",
            "quarkus/application.properties",
            "OIDC service for incoming bearer tokens and an OIDC client for outbound calls.",
            quarkus_props,
            True,
        )
    )
    files.append(
        (
            "Quarkus",
            "quarkus/ApiResource.java",
            "A protected endpoint and a client-credentials token lookup.",
            quarkus_java,
            False,
        )
    )

    node_pkg = _node_package(realm)
    node_js = _node_server(realm, endpoints, ports)
    _write(realm_dir / "node" / "package.json", node_pkg)
    _write(realm_dir / "node" / "server.js", node_js)
    files.append(
        (
            "Node.js",
            "node/package.json",
            "Pinned Express, jose, and openid-client versions.",
            node_pkg,
            False,
        )
    )
    files.append(
        (
            "Node.js",
            "node/server.js",
            "Express resource server with jose, plus a client-credentials call via openid-client.",
            node_js,
            False,
        )
    )

    http_file = _http_file(realm, endpoints)
    http_name = f"{realm['name']}.http"
    _write(realm_dir / http_name, http_file)
    files.append(
        (
            "REST Client",
            http_name,
            "IntelliJ HTTP Client and VS Code REST Client requests.",
            http_file,
            True,
        )
    )

    postman = _postman_collection(realm, endpoints)
    postman_name = f"{realm['name']}.postman_collection.json"
    _write(realm_dir / postman_name, postman)
    files.append(
        (
            "Postman",
            postman_name,
            "Postman Collection v2.1. Import the file and run the token requests.",
            postman,
            False,
        )
    )

    bruno_files = _write_bruno(realm, endpoints, realm_dir / "bruno")
    for relative, description, content, shown in bruno_files:
        files.append(("Bruno", relative, description, content, shown))

    zip_name = f"{realm['name']}-examples.zip"
    _write_zip(realm_dir, realm_dir / zip_name)
    files.append(
        (
            "Archive",
            zip_name,
            "All example files for this realm.",
            None,
            False,
        )
    )

    artifacts = []
    for group, relative, description, content, shown in files:
        artifacts.append(
            {
                "group": group,
                "title": relative,
                "href": f"examples/{realm['name']}/{relative}",
                "description": description,
                "content": content if shown else None,
            }
        )
    return artifacts


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _write_zip(source_dir: Path, zip_path: Path) -> None:
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(source_dir.rglob("*")):
            if path.is_file() and path != zip_path:
                archive.write(path, path.relative_to(source_dir).as_posix())


def _resource_client(realm: dict[str, Any]) -> dict[str, Any] | None:
    for client in realm["clients"]:
        if client["type"] == "bearer-only":
            return client
    return None


def _service_client(realm: dict[str, Any]) -> dict[str, Any] | None:
    for client in realm["clients"]:
        if client["service_accounts"] and client["secret"]:
            return client
    return None


def _password_client(realm: dict[str, Any]) -> dict[str, Any] | None:
    for client in realm["clients"]:
        if client["direct_access_grants"] and client["secret"]:
            return client
    return None


def _login_client(realm: dict[str, Any]) -> dict[str, Any] | None:
    for client in realm["clients"]:
        if client["type"] == "confidential" and client["standard_flow"] and client["secret"]:
            return client
    for client in realm["clients"]:
        if client["type"] == "public" and client["standard_flow"]:
            return client
    return None


def _sample_user(realm: dict[str, Any]) -> dict[str, Any] | None:
    return realm["users"][0] if realm["users"] else None


def _yaml_quote(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _java_string(value: str) -> str:
    return json.dumps(value)


def _js_string(value: str) -> str:
    return json.dumps(value)


def _form_value(value: str) -> str:
    return quote(value, safe="")


def _header(realm: dict[str, Any], comment: str) -> str:
    return (
        f"{comment} Generated from init.yaml for realm {realm['name']}.\n"
        f"{comment} Development values only. Regenerated by ./kc.sh generate or ./kc.sh reload.\n"
    )


def _spring_application(realm: dict[str, Any], endpoints: dict[str, str], ports: dict[str, int]) -> str:
    resource = _resource_client(realm)
    login = _login_client(realm)
    service = _service_client(realm)
    lines = [
        _header(realm, "#").rstrip(),
        "# Spring Boot 3.4 / Spring Security 6. Copy into src/main/resources.",
        "# The example app listens on a port other than Keycloak.",
        "server:",
        f"  port: {ports['spring']}",
        "",
        "spring:",
        "  security:",
        "    oauth2:",
    ]
    if resource:
        lines += [
            "      resourceserver:",
            "        jwt:",
            f"          issuer-uri: {_yaml_quote(endpoints['issuer'])}",
            f"          audiences: {_yaml_quote(resource['client_id'])}",
        ]
    else:
        lines += [
            "      resourceserver:",
            "        jwt:",
            f"          issuer-uri: {_yaml_quote(endpoints['issuer'])}",
            "          # No bearer-only client is defined in this realm.",
        ]

    registrations: list[str] = []
    if login:
        redirect = f"http://localhost:{ports['spring']}/login/oauth2/code/{login['client_id']}"
        registrations += [
            f"          {login['client_id']}:",
            "            provider: keycloak",
            f"            client-id: {_yaml_quote(login['client_id'])}",
            "            authorization-grant-type: authorization_code",
            '            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"',
            "            scope: openid,profile,email",
        ]
        if login["type"] == "public":
            registrations.append("            client-authentication-method: none")
        else:
            registrations.append(f"            client-secret: {_yaml_quote(login['secret'])}")
        registrations.append(f"            # Add this redirect URI to {login['client_id']} in init.yaml:")
        registrations.append(f"            #   {redirect}")
    if service:
        registrations += [
            f"          {service['client_id']}:",
            "            provider: keycloak",
            f"            client-id: {_yaml_quote(service['client_id'])}",
            f"            client-secret: {_yaml_quote(service['secret'])}",
            "            authorization-grant-type: client_credentials",
            "            scope: openid",
        ]
    if registrations:
        lines += [
            "      client:",
            "        registration:",
            *registrations,
            "        provider:",
            "          keycloak:",
            f"            issuer-uri: {_yaml_quote(endpoints['issuer'])}",
        ]
    lines.append("")
    return "\n".join(lines)


def _spring_security(realm: dict[str, Any], endpoints: dict[str, str]) -> str:
    resource = _resource_client(realm)
    audience = resource["client_id"] if resource else realm["name"]
    client_roles = []
    if resource:
        client_roles = [role["name"] for role in realm["roles"]["clients"].get(resource["client_id"], [])]
    role_comment = ", ".join(client_roles) if client_roles else "none defined"
    return f"""{_header(realm, "//")}// Spring Boot 3.4. Place next to the application class, or adjust the package.
// Realm roles become ROLE_<role>. Client roles of {audience} become {audience}:<role>.
// Client roles in this realm: {role_comment}.
// Issuer: {endpoints["issuer"]}

package dev.keycloak.example;

import java.util.Collection;
import java.util.HashSet;
import java.util.Map;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.convert.converter.Converter;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.client.AuthorizedClientServiceOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.client.RestClient;

@Configuration
public class SecurityConfig {{

    private static final String RESOURCE_CLIENT = {_java_string(audience)};

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {{
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll())
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(jwt -> jwt.jwtAuthenticationConverter(jwtAuthenticationConverter())))
            .oauth2Login(Customizer.withDefaults());
        return http.build();
    }}

    @Bean
    JwtAuthenticationConverter jwtAuthenticationConverter() {{
        JwtAuthenticationConverter converter = new JwtAuthenticationConverter();
        converter.setJwtGrantedAuthoritiesConverter(new KeycloakRoleConverter());
        return converter;
    }}

    @Bean
    OAuth2AuthorizedClientManager authorizedClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService clients) {{
        var provider = OAuth2AuthorizedClientProviderBuilder.builder()
            .clientCredentials()
            .build();
        var manager = new AuthorizedClientServiceOAuth2AuthorizedClientManager(registrations, clients);
        manager.setAuthorizedClientProvider(provider);
        return manager;
    }}

    @Bean
    RestClient outboundApi(RestClient.Builder builder, OAuth2AuthorizedClientManager manager) {{
        // Point baseUrl at the API this service calls. The bearer token comes from
        // the client-credentials registration in application.yaml.
        return builder
            .baseUrl("http://localhost:8090")
            .requestInterceptor((request, body, execution) -> {{
                var authorize = org.springframework.security.oauth2.client.OAuth2AuthorizeRequest
                    .withClientRegistrationId({_java_string(_service_registration(realm))})
                    .principal("keycloak-dev-stack")
                    .build();
                var client = manager.authorize(authorize);
                if (client != null) {{
                    request.getHeaders().setBearerAuth(client.getAccessToken().getTokenValue());
                }}
                return execution.execute(request, body);
            }})
            .build();
    }}

    static final class KeycloakRoleConverter implements Converter<Jwt, Collection<GrantedAuthority>> {{
        @Override
        public Collection<GrantedAuthority> convert(Jwt jwt) {{
            Collection<GrantedAuthority> authorities = new HashSet<>();
            Map<String, Object> realmAccess = jwt.getClaim("realm_access");
            if (realmAccess != null && realmAccess.get("roles") instanceof Collection<?> roles) {{
                for (Object role : roles) {{
                    authorities.add(new SimpleGrantedAuthority("ROLE_" + role));
                }}
            }}
            Map<String, Object> resourceAccess = jwt.getClaim("resource_access");
            if (resourceAccess != null && resourceAccess.get(RESOURCE_CLIENT) instanceof Map<?, ?> client) {{
                Object roles = client.get("roles");
                if (roles instanceof Collection<?> list) {{
                    for (Object role : list) {{
                        authorities.add(new SimpleGrantedAuthority(RESOURCE_CLIENT + ":" + role));
                    }}
                }}
            }}
            return authorities;
        }}
    }}
}}
"""


def _service_registration(realm: dict[str, Any]) -> str:
    service = _service_client(realm)
    if service:
        return service["client_id"]
    return "missing-service-client"


def _quarkus_properties(realm: dict[str, Any], endpoints: dict[str, str], ports: dict[str, int]) -> str:
    resource = _resource_client(realm)
    service = _service_client(realm)
    lines = [
        _header(realm, "#").rstrip(),
        "# Quarkus 3 OIDC. The example app does not use port 8080, which Keycloak already uses.",
        f"quarkus.http.port={ports['quarkus']}",
        "",
        "# Incoming bearer tokens. JWT signature is checked against the realm JWKS.",
        f"quarkus.oidc.auth-server-url={endpoints['issuer']}",
        "quarkus.oidc.application-type=service",
    ]
    role_path = "realm_access/roles"
    if resource:
        lines += [
            f"quarkus.oidc.client-id={resource['client_id']}",
            f"quarkus.oidc.token.audience={resource['client_id']}",
        ]
        if resource["secret"]:
            lines.append(f"quarkus.oidc.credentials.secret={resource['secret']}")
        client_roles = realm["roles"]["clients"].get(resource["client_id"], [])
        if client_roles:
            role_path = f"realm_access/roles,resource_access/{resource['client_id']}/roles"
    lines.append(f"quarkus.oidc.roles.role-claim-path={role_path}")
    lines.append("")
    if service:
        client_id = service["client_id"]
        lines += [
            "# Outbound client credentials.",
            f"quarkus.oidc-client.{client_id}.auth-server-url={endpoints['issuer']}",
            f"quarkus.oidc-client.{client_id}.client-id={client_id}",
            f"quarkus.oidc-client.{client_id}.credentials.secret={service['secret']}",
            f"quarkus.oidc-client.{client_id}.grant.type=client",
            "",
        ]
    else:
        lines += ["# No service-account client is defined in this realm.", ""]
    return "\n".join(lines)


def _quarkus_resource(realm: dict[str, Any]) -> str:
    resource = _resource_client(realm)
    service = _service_client(realm)
    realm_roles = [role["name"] for role in realm["roles"]["realm"]]
    allowed = realm_roles[0] if realm_roles else "user"
    audience = resource["client_id"] if resource else realm["name"]
    client_id = service["client_id"] if service else "missing-service-client"
    return f"""{_header(realm, "//")}// Quarkus 3. Protects an endpoint with a realm role and fetches a service token.
// Resource client: {audience}

package dev.keycloak.example;

import io.quarkus.oidc.client.NamedOidcClient;
import io.quarkus.oidc.client.OidcClient;
import io.quarkus.oidc.client.Tokens;
import jakarta.annotation.security.RolesAllowed;
import jakarta.inject.Inject;
import jakarta.ws.rs.GET;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.core.MediaType;

@Path("/api")
public class ApiResource {{

    @Inject
    @NamedOidcClient({_java_string(client_id)})
    OidcClient serviceClient;

    @GET
    @Path("/me")
    @RolesAllowed({_java_string(allowed)})
    @Produces(MediaType.TEXT_PLAIN)
    public String me() {{
        return "authenticated";
    }}

    @GET
    @Path("/service-token")
    @Produces(MediaType.TEXT_PLAIN)
    public String serviceToken() {{
        Tokens tokens = serviceClient.getTokens().await().indefinitely();
        return tokens.getAccessToken();
    }}
}}
"""


def _node_package(realm: dict[str, Any]) -> str:
    package = {
        "name": f"{realm['name']}-keycloak-example",
        "private": True,
        "type": "module",
        "description": f"Generated Node.js example for realm {realm['name']}. Development only.",
        "dependencies": {
            "express": "4.21.2",
            "jose": "5.9.6",
            "openid-client": "6.3.4",
        },
    }
    return json.dumps(package, indent=2) + "\n"


def _node_server(realm: dict[str, Any], endpoints: dict[str, str], ports: dict[str, int]) -> str:
    resource = _resource_client(realm)
    service = _service_client(realm)
    audience = resource["client_id"] if resource else ""
    service_id = service["client_id"] if service else ""
    service_secret = service["secret"] if service else ""
    audience_check = (
        f"audience: {_js_string(audience)},"
        if audience
        else "// No bearer-only client is defined, so the audience is not checked."
    )
    service_block = ""
    if service:
        discovery_options = ""
        if endpoints["issuer"].startswith("http://"):
            discovery_options = ",\n  undefined,\n  oidc.ClientSecretPost(" + _js_string(service_secret) + "),\n  { execute: [oidc.allowInsecureRequests] },"
        else:
            discovery_options = ",\n  undefined,\n  oidc.ClientSecretPost(" + _js_string(service_secret) + "),"
        service_block = f"""
// openid-client 6 refuses plain HTTP unless allowInsecureRequests is set.
// This local stack uses HTTP. Drop that option when public_url is HTTPS.
const service = await oidc.discovery(
  issuer,
  {_js_string(service_id)}{discovery_options}
);

app.get("/internal/service-token", async (_req, res) => {{
  const tokens = await oidc.clientCredentialsGrant(service);
  res.json({{ token_type: tokens.token_type, expires_in: tokens.expires_in, access_token: tokens.access_token }});
}});
"""
    else:
        service_block = "\n// No service-account client is defined in this realm.\n"

    return f"""{_header(realm, "//")}// Node.js example. Install and start:
//   npm install
//   node server.js
// Verifies access tokens with jose. Fetches a service token with openid-client 6.

import express from "express";
import {{ createRemoteJWKSet, jwtVerify }} from "jose";
import * as oidc from "openid-client";

const issuer = new URL({_js_string(endpoints["issuer"])});
const jwks = createRemoteJWKSet(new URL({_js_string(endpoints["jwks"])}));
const app = express();

async function requireJwt(req, res, next) {{
  const header = req.headers.authorization || "";
  const token = header.startsWith("Bearer ") ? header.slice(7) : "";
  if (!token) {{
    res.status(401).json({{ error: "missing bearer token" }});
    return;
  }}
  try {{
    const {{ payload }} = await jwtVerify(token, jwks, {{
      issuer: issuer.href,
      {audience_check}
    }});
    req.user = payload;
    next();
  }} catch (error) {{
    res.status(401).json({{ error: "invalid token" }});
  }}
}}

app.get("/api/me", requireJwt, (req, res) => {{
  const realmRoles = req.user.realm_access?.roles ?? [];
  const clientRoles = req.user.resource_access?.[{_js_string(audience)}]?.roles ?? [];
  res.json({{ sub: req.user.sub, preferred_username: req.user.preferred_username, realmRoles, clientRoles }});
}});
{service_block}
const port = Number(process.env.PORT || {ports["node"]});
app.listen(port, () => {{
  console.log(`Example API listening on http://localhost:${{port}}`);
}});
"""


def _http_file(realm: dict[str, Any], endpoints: dict[str, str]) -> str:
    service = _service_client(realm)
    password = _password_client(realm)
    user = _sample_user(realm)
    introspect = service or password
    lines = [
        _header(realm, "#").rstrip(),
        "# Open in IntelliJ HTTP Client or VS Code REST Client.",
        f"@tokenUrl = {endpoints['token']}",
        f"@introspectUrl = {endpoints['introspection']}",
        f"@userinfoUrl = {endpoints['userinfo']}",
        f"@discoveryUrl = {endpoints['discovery']}",
        "",
        "### Discovery",
        "GET {{discoveryUrl}}",
        "",
    ]
    if service:
        lines += [
            "### Client credentials",
            "# @name clientCredentials",
            "POST {{tokenUrl}}",
            "Content-Type: application/x-www-form-urlencoded",
            "",
            "grant_type=client_credentials"
            f"&client_id={_form_value(service['client_id'])}"
            f"&client_secret={_form_value(service['secret'])}",
            "",
        ]
    if password and user:
        lines += [
            "### Password grant (tests only)",
            "# @name passwordGrant",
            "POST {{tokenUrl}}",
            "Content-Type: application/x-www-form-urlencoded",
            "",
            "grant_type=password"
            f"&client_id={_form_value(password['client_id'])}"
            f"&client_secret={_form_value(password['secret'])}"
            f"&username={_form_value(user['username'])}"
            f"&password={_form_value(user['password'])}",
            "",
        ]
    token_ref = None
    if service:
        token_ref = "{{clientCredentials.response.body.$.access_token}}"
    elif password and user:
        token_ref = "{{passwordGrant.response.body.$.access_token}}"
    if introspect and token_ref:
        lines += [
            "### Token introspection",
            "POST {{introspectUrl}}",
            "Content-Type: application/x-www-form-urlencoded",
            "",
            f"token={token_ref}"
            f"&client_id={_form_value(introspect['client_id'])}"
            f"&client_secret={_form_value(introspect['secret'])}",
            "",
        ]
    if token_ref and (password and user or service):
        lines += [
            "### Userinfo",
            "GET {{userinfoUrl}}",
            f"Authorization: Bearer {token_ref}",
            "",
        ]
    return "\n".join(lines)


def _postman_collection(realm: dict[str, Any], endpoints: dict[str, str]) -> str:
    service = _service_client(realm)
    password = _password_client(realm)
    user = _sample_user(realm)
    introspect = service or password
    variables = [
        {"key": "token_url", "value": endpoints["token"]},
        {"key": "introspect_url", "value": endpoints["introspection"]},
        {"key": "userinfo_url", "value": endpoints["userinfo"]},
        {"key": "discovery_url", "value": endpoints["discovery"]},
        {"key": "access_token", "value": ""},
    ]
    if service:
        variables += [
            {"key": "service_client_id", "value": service["client_id"]},
            {"key": "service_client_secret", "value": service["secret"]},
        ]
    if password:
        variables += [
            {"key": "password_client_id", "value": password["client_id"]},
            {"key": "password_client_secret", "value": password["secret"]},
        ]
    if user:
        variables += [
            {"key": "username", "value": user["username"]},
            {"key": "password", "value": user["password"]},
        ]

    save_token = {
        "listen": "test",
        "script": {
            "type": "text/javascript",
            "exec": [
                "if (pm.response.code === 200) {",
                "  const body = pm.response.json();",
                "  if (body.access_token) {",
                "    pm.collectionVariables.set('access_token', body.access_token);",
                "  }",
                "}",
            ],
        },
    }

    items: list[dict[str, Any]] = [
        {
            "name": "Discovery",
            "request": {
                "method": "GET",
                "header": [],
                "url": "{{discovery_url}}",
            },
        }
    ]
    if service:
        items.append(
            _postman_form(
                "Client credentials",
                "{{token_url}}",
                [
                    ("grant_type", "client_credentials"),
                    ("client_id", "{{service_client_id}}"),
                    ("client_secret", "{{service_client_secret}}"),
                ],
                save_token,
            )
        )
    if password and user:
        items.append(
            _postman_form(
                "Password grant (tests only)",
                "{{token_url}}",
                [
                    ("grant_type", "password"),
                    ("client_id", "{{password_client_id}}"),
                    ("client_secret", "{{password_client_secret}}"),
                    ("username", "{{username}}"),
                    ("password", "{{password}}"),
                ],
                save_token,
            )
        )
    if introspect:
        client_id_var = "{{service_client_id}}" if service else "{{password_client_id}}"
        secret_var = "{{service_client_secret}}" if service else "{{password_client_secret}}"
        items.append(
            _postman_form(
                "Token introspection",
                "{{introspect_url}}",
                [
                    ("token", "{{access_token}}"),
                    ("client_id", client_id_var),
                    ("client_secret", secret_var),
                ],
                None,
            )
        )
        items.append(
            {
                "name": "Userinfo",
                "request": {
                    "method": "GET",
                    "header": [{"key": "Authorization", "value": "Bearer {{access_token}}"}],
                    "url": "{{userinfo_url}}",
                },
            }
        )

    collection = {
        "info": {
            "name": f"{realm['display_name']} ({realm['name']})",
            "description": "Generated from init.yaml. Development values only.",
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "variable": variables,
        "item": items,
    }
    return json.dumps(collection, indent=2, ensure_ascii=False) + "\n"


def _postman_form(
    name: str,
    url: str,
    fields: list[tuple[str, str]],
    event: dict[str, Any] | None,
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "name": name,
        "request": {
            "method": "POST",
            "header": [{"key": "Content-Type", "value": "application/x-www-form-urlencoded"}],
            "body": {
                "mode": "urlencoded",
                "urlencoded": [{"key": key, "value": value, "type": "text"} for key, value in fields],
            },
            "url": url,
        },
    }
    if event:
        item["event"] = [event]
    return item


def _write_bruno(
    realm: dict[str, Any],
    endpoints: dict[str, str],
    bruno_dir: Path,
) -> list[tuple[str, str, str, bool]]:
    service = _service_client(realm)
    password = _password_client(realm)
    user = _sample_user(realm)
    introspect = service or password

    bruno_json = json.dumps(
        {
            "version": "1",
            "name": f"{realm['display_name']} ({realm['name']})",
            "type": "collection",
            "ignore": ["node_modules", ".git"],
        },
        indent=2,
    ) + "\n"
    _write(bruno_dir / "bruno.json", bruno_json)

    env = "\n".join(
        [
            "vars {",
            f"  token_url: {endpoints['token']}",
            f"  introspect_url: {endpoints['introspection']}",
            f"  userinfo_url: {endpoints['userinfo']}",
            f"  discovery_url: {endpoints['discovery']}",
            "}",
            "",
        ]
    )
    _write(bruno_dir / "environments" / "local.bru", env)

    shown: list[tuple[str, str, str, bool]] = [
        ("bruno/bruno.json", "Bruno collection manifest.", bruno_json, False),
        ("bruno/environments/local.bru", "Bruno environment with the generated URLs.", env, False),
    ]

    discovery = "\n".join(
        [
            "meta {",
            "  name: Discovery",
            "  type: http",
            "  seq: 1",
            "}",
            "",
            "get {",
            "  url: {{discovery_url}}",
            "  body: none",
            "  auth: none",
            "}",
            "",
        ]
    )
    _write(bruno_dir / "discovery.bru", discovery)
    shown.append(("bruno/discovery.bru", "Fetch the realm discovery document.", discovery, False))

    seq = 2
    if service:
        body = _bruno_form(
            "Client credentials",
            seq,
            "{{token_url}}",
            [
                ("grant_type", "client_credentials"),
                ("client_id", service["client_id"]),
                ("client_secret", service["secret"]),
            ],
            save_token=True,
        )
        _write(bruno_dir / "client-credentials.bru", body)
        shown.append(("bruno/client-credentials.bru", "Client-credentials token request.", body, True))
        seq += 1
    if password and user:
        body = _bruno_form(
            "Password grant",
            seq,
            "{{token_url}}",
            [
                ("grant_type", "password"),
                ("client_id", password["client_id"]),
                ("client_secret", password["secret"]),
                ("username", user["username"]),
                ("password", user["password"]),
            ],
            save_token=True,
        )
        _write(bruno_dir / "password-grant.bru", body)
        shown.append(("bruno/password-grant.bru", "Password grant for local tests only.", body, False))
        seq += 1
    if introspect:
        body = _bruno_form(
            "Token introspection",
            seq,
            "{{introspect_url}}",
            [
                ("token", "{{access_token}}"),
                ("client_id", introspect["client_id"]),
                ("client_secret", introspect["secret"]),
            ],
            save_token=False,
        )
        _write(bruno_dir / "introspect.bru", body)
        shown.append(("bruno/introspect.bru", "Check whether an access token is active.", body, False))
        seq += 1
        userinfo = "\n".join(
            [
                "meta {",
                "  name: Userinfo",
                "  type: http",
                f"  seq: {seq}",
                "}",
                "",
                "get {",
                "  url: {{userinfo_url}}",
                "  body: none",
                "  auth: bearer",
                "}",
                "",
                "auth:bearer {",
                "  token: {{access_token}}",
                "}",
                "",
            ]
        )
        _write(bruno_dir / "userinfo.bru", userinfo)
        shown.append(("bruno/userinfo.bru", "Call userinfo with the saved access token.", userinfo, False))
    return shown


def _bruno_form(
    name: str,
    seq: int,
    url: str,
    fields: list[tuple[str, str]],
    *,
    save_token: bool,
) -> str:
    lines = [
        "meta {",
        f"  name: {name}",
        "  type: http",
        f"  seq: {seq}",
        "}",
        "",
        "post {",
        f"  url: {url}",
        "  body: formUrlEncoded",
        "  auth: none",
        "}",
        "",
        "body:form-urlencoded {",
    ]
    for key, value in fields:
        lines.append(f"  {key}: {_bruno_value(value)}")
    lines.append("}")
    if save_token:
        lines += [
            "",
            "vars:post-response {",
            "  access_token: res.body.access_token",
            "}",
        ]
    lines.append("")
    return "\n".join(lines)


def _bruno_value(value: str) -> str:
    return value.replace("\r", " ").replace("\n", " ").replace("}", "")
