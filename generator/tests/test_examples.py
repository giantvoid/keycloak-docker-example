import json
import zipfile
from pathlib import Path

from kcgen.__main__ import load_and_validate, write_output

from .conftest import INIT_YAML


def test_default_init_writes_example_configs(tmp_path: Path):
    config = load_and_validate(str(INIT_YAML))
    write_output(config, tmp_path)

    shop = tmp_path / "examples" / "shop"
    spring = (shop / "spring-boot" / "application.yaml").read_text(encoding="utf-8")
    security = (shop / "spring-boot" / "SecurityConfig.java").read_text(encoding="utf-8")
    quarkus = (shop / "quarkus" / "application.properties").read_text(encoding="utf-8")
    node = (shop / "node" / "server.js").read_text(encoding="utf-8")
    http_file = (shop / "shop.http").read_text(encoding="utf-8")
    postman = json.loads((shop / "shop.postman_collection.json").read_text(encoding="utf-8"))
    bruno = (shop / "bruno" / "client-credentials.bru").read_text(encoding="utf-8")

    assert "http://localhost:8080/realms/shop" in spring
    assert "shop-service-dev-secret" in spring
    assert "client-authentication-method: none" in spring
    assert "shop-api" in spring
    assert "ROLE_" in security
    assert "shop-api" in security
    assert "public class SecurityConfig" in security
    assert "quarkus.oidc.auth-server-url=http://localhost:8080/realms/shop" in quarkus
    assert "quarkus.oidc-client.shop-service.credentials.secret=shop-service-dev-secret" in quarkus
    assert "resource_access/shop-api/roles" in quarkus
    assert "shop-service-dev-secret" in node
    assert "createRemoteJWKSet" in node
    assert "clientCredentialsGrant" in node
    assert "ClientSecretPost" in node
    assert "allowInsecureRequests" in node
    assert "grant_type=client_credentials" in http_file
    assert "alice-dev-password" in http_file
    assert "grant_type=password" in http_file
    assert postman["info"]["schema"].endswith("collection/v2.1.0/collection.json")
    assert any(item["name"] == "Client credentials" for item in postman["item"])
    assert "shop-service-dev-secret" in bruno
    assert (tmp_path / "docs" / "examples" / "shop" / "shop.http").is_file()

    with zipfile.ZipFile(shop / "shop-examples.zip") as archive:
        names = set(archive.namelist())
    assert "spring-boot/application.yaml" in names
    assert "bruno/bruno.json" in names
    assert "shop-examples.zip" not in names

    page = (tmp_path / "docs" / "shop.html").read_text(encoding="utf-8")
    assert "Example configurations" in page
    assert "examples/shop/spring-boot/application.yaml" in page
    assert "cdn" not in page.lower()
    assert "{public_url}" not in spring

    internal = (tmp_path / "examples" / "internal" / "quarkus" / "application.properties").read_text(encoding="utf-8")
    assert "payroll-service-dev-secret" in internal
    assert "http://localhost:8080/realms/internal" in internal
    assert "8091" in (tmp_path / "examples" / "internal" / "spring-boot" / "application.yaml").read_text(encoding="utf-8")
