from pathlib import Path

import pytest

from kcgen.errors import ConfigError
from kcgen.__main__ import load_and_validate


def write_init(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "init.yaml"
    path.write_text(text, encoding="utf-8")
    return path


MINIMAL = """
settings:
  public_url: http://localhost:8080
  docs_url: http://localhost:8000
realms:
  - name: demo
    roles:
      realm: [user]
    clients:
      - client_id: demo-web
        type: public
        redirect_uris: ["{docs_url}/callback.html"]
    users:
      - username: ada
        password: ada-dev-password
        realm_roles: [user]
"""


def test_minimal_config_is_valid(tmp_path: Path):
    config = load_and_validate(str(write_init(tmp_path, MINIMAL)))
    assert config["realms"][0]["clients"][0]["pkce"] is True
    assert config["realms"][0]["clients"][0]["redirect_uris"] == ["http://localhost:8000/callback.html"]


def test_missing_secret_reports_line_and_field(tmp_path: Path):
    text = """
realms:
  - name: demo
    clients:
      - client_id: api
        type: confidential
"""
    with pytest.raises(ConfigError) as exc:
        load_and_validate(str(write_init(tmp_path, text)))
    message = exc.value.format()
    assert "secret" in message
    assert "realms[0].clients[0].secret" in message
    assert exc.value.line is not None


def test_unknown_role_reports_field(tmp_path: Path):
    text = """
realms:
  - name: demo
    roles:
      realm: [user]
    users:
      - username: ada
        password: ada-dev-password
        realm_roles: [missing]
"""
    with pytest.raises(ConfigError) as exc:
        load_and_validate(str(write_init(tmp_path, text)))
    assert "unknown realm role 'missing'" in exc.value.format()
    assert "realm_roles[0]" in exc.value.format()


def test_yaml_parse_error_reports_line(tmp_path: Path):
    text = "realms:\n  - name: demo\n    roles: [\n"
    with pytest.raises(ConfigError) as exc:
        load_and_validate(str(write_init(tmp_path, text)))
    assert "YAML parse error" in exc.value.format()
    assert exc.value.line is not None


def test_duplicate_realm_name(tmp_path: Path):
    text = """
realms:
  - name: demo
  - name: demo
"""
    with pytest.raises(ConfigError) as exc:
        load_and_validate(str(write_init(tmp_path, text)))
    assert "duplicate realm name" in exc.value.format()
