"""CLI: validate init.yaml and write generated stack files."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .docs import write_docs
from .errors import ConfigError
from .load import load_init
from .realm import build_realm_representation
from .validate import validate_config


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate Keycloak import files from init.yaml")
    parser.add_argument("--init", default="init.yaml", help="Path to init.yaml")
    parser.add_argument("--out", default="generated", help="Output directory")
    parser.add_argument("--dotenv", help="Optional path to write a Compose .env file")
    parser.add_argument("--validate-only", action="store_true", help="Validate init.yaml and exit")
    args = parser.parse_args(argv)

    try:
        config = load_and_validate(args.init)
        if args.validate_only:
            print(f"{args.init}: OK ({len(config['realms'])} realm(s))")
            return 0
        write_output(config, Path(args.out))
        if args.dotenv:
            write_dotenv(config, Path(args.dotenv))
        print(f"Wrote generated files to {args.out}")
        return 0
    except ConfigError as exc:
        print(exc.format(), file=sys.stderr)
        return 2


def load_and_validate(init_path: str) -> dict:
    data, lines, display = load_init(init_path)
    return validate_config(data, lines, display)


def write_output(config: dict, out_dir: Path) -> None:
    import_dir = out_dir / "import"
    import_dir.mkdir(parents=True, exist_ok=True)
    _clear_generated_json(import_dir)

    for realm in config["realms"]:
        representation = build_realm_representation(realm)
        target = import_dir / f"{realm['name']}-realm.json"
        target.write_text(json.dumps(representation, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    write_docs(config, out_dir)
    write_dotenv(config, out_dir / "stack.env")
    _make_readable(out_dir)


def write_dotenv(config: dict, path: Path) -> None:
    settings = config["settings"]
    lines = [
        "# Generated from init.yaml. Development defaults only.",
        "COMPOSE_PROJECT_NAME=keycloak-dev-stack",
        f"KEYCLOAK_PORT={settings['ports']['keycloak']}",
        f"DOCS_PORT={settings['ports']['docs']}",
        f"PUBLIC_URL={settings['public_url']}",
        f"DOCS_URL={settings['docs_url']}",
        f"KC_ADMIN_USER={settings['admin']['username']}",
        f"KC_ADMIN_PASSWORD={settings['admin']['password']}",
        f"POSTGRES_DB={settings['postgres']['database']}",
        f"POSTGRES_USER={settings['postgres']['username']}",
        f"POSTGRES_PASSWORD={settings['postgres']['password']}",
        "",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def _clear_generated_json(import_dir: Path) -> None:
    for child in import_dir.glob("*-realm.json"):
        child.unlink()


def _make_readable(out_dir: Path) -> None:
    for root, dirs, files in os.walk(out_dir):
        os.chmod(root, 0o755)
        for name in dirs:
            os.chmod(Path(root) / name, 0o755)
        for name in files:
            os.chmod(Path(root) / name, 0o644)


if __name__ == "__main__":
    sys.exit(main())
