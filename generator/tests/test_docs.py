from pathlib import Path

from kcgen.__main__ import load_and_validate, write_output

from .conftest import INIT_YAML


def test_docs_site_contains_realm_details_and_login_assets(tmp_path: Path):
    config = load_and_validate(str(INIT_YAML))
    write_output(config, tmp_path)
    docs = tmp_path / "docs"
    index = (docs / "index.html").read_text(encoding="utf-8")
    shop = (docs / "shop.html").read_text(encoding="utf-8")
    callback = (docs / "callback.html").read_text(encoding="utf-8")

    assert (docs / "style.css").is_file()
    assert (docs / "app.js").is_file()
    assert "cdn" not in index.lower()
    assert "fonts.googleapis" not in shop
    assert "shop-service-dev-secret" in shop
    assert "alice-dev-password" in shop
    assert "grant_type=client_credentials" in shop
    assert "grant_type=password" in shop
    assert "token/introspect" in shop
    assert "Login with PKCE" in shop
    assert "callback.html" in shop
    assert "access-decoded" in callback
    assert "Keycloak is ready" in (docs / "app.js").read_text(encoding="utf-8")
