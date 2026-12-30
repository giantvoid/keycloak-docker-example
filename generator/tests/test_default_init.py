from pathlib import Path

from kcgen.__main__ import load_and_validate, write_output
from kcgen.realm import build_realm_representation

from .conftest import INIT_YAML


def test_default_init_yaml_validates():
    config = load_and_validate(str(INIT_YAML))
    names = [realm["name"] for realm in config["realms"]]
    assert names == ["shop", "internal"]
    shop = config["realms"][0]
    client_ids = {client["client_id"] for client in shop["clients"]}
    assert {"shop-web", "shop-api", "shop-service", "shop-cli"} <= client_ids
    usernames = {user["username"] for user in shop["users"]}
    assert {"alice", "bob", "vera", "tess"} <= usernames


def test_default_init_generates_import_files(tmp_path: Path):
    config = load_and_validate(str(INIT_YAML))
    write_output(config, tmp_path)
    shop = (tmp_path / "import" / "shop-realm.json").read_text(encoding="utf-8")
    assert '"realm": "shop"' in shop
    assert "shop-service-dev-secret" in shop
    assert (tmp_path / "docs" / "index.html").is_file()
    assert (tmp_path / "docs" / "callback.html").is_file()
    assert (tmp_path / "stack.env").is_file()


def test_shop_realm_contains_pkce_and_service_account():
    config = load_and_validate(str(INIT_YAML))
    representation = build_realm_representation(config["realms"][0])
    clients = {client["clientId"]: client for client in representation["clients"]}
    assert clients["shop-web"]["publicClient"] is True
    assert clients["shop-web"]["attributes"]["pkce.code.challenge.method"] == "S256"
    assert clients["shop-service"]["serviceAccountsEnabled"] is True
    assert clients["shop-api"]["standardFlowEnabled"] is False
    users = {user["username"]: user for user in representation["users"]}
    assert "service-account-shop-service" in users
    assert users["alice"]["credentials"][0]["value"] == "alice-dev-password"
    internal = build_realm_representation(config["realms"][1])
    assert internal["attributes"]["frontendUrl"] == ""
    scope_names = {scope["name"] for scope in representation["clientScopes"]}
    assert {"profile", "email", "roles", "shop-api-audience"} <= scope_names
