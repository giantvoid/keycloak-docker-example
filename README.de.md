# Keycloak-Entwicklungsstack

Lokaler Keycloak-Stack mit Postgres und Dokumentationsseite für Entwicklung und Tests.

Dieser Stack ist **nicht** für den Produktivbetrieb gedacht.

## Schnellstart

Voraussetzung: Docker mit Compose v2.

```bash
./kc.sh up
```

Danach die Doku öffnen (Standard: http://localhost:8000). Jede Realm-Seite zeigt Endpunkte, Clients, Benutzer, curl-Beispiele, einen PKCE-Login-Test und herunterladbare Beispielkonfigurationen.

`docker compose up -d` funktioniert ebenfalls mit den eingecheckten Standardwerten. Nach Änderungen an Ports, URLs oder Zugangsdaten in `init.yaml` `./kc.sh up` oder `./kc.sh reload` verwenden, damit `.env` synchron bleibt.

Unter Windows:

```powershell
.\kc.ps1 up
```

## Befehle

| Befehl | Wirkung |
| --- | --- |
| `./kc.sh up` | Aus `init.yaml` erzeugen und den Stack starten |
| `./kc.sh down` | Container stoppen, Datenbank-Volume behalten |
| `./kc.sh reset` / `reload` | `down -v`, neu erzeugen, wieder starten |
| `./kc.sh status` | Containerstatus |
| `./kc.sh logs` | Logs folgen |
| `./kc.sh urls` | URLs für Doku, Keycloak und Admin ausgeben |
| `./kc.sh generate` | `init.yaml` prüfen und `generated/` schreiben |

Entsprechende Compose-Befehle:

```bash
docker compose up -d
docker compose down
docker compose down -v
docker compose ps
docker compose logs -f
```

Ein Reset verwirft Realm-Daten. Es gibt keinen Live-Abgleich mit Keycloak: Beim nächsten Start wird `init.yaml` erneut importiert.

## Konfiguration

Bearbeitet wird **`init.yaml`**. Das Format ist schlank und kommentiert, kein Keycloak-JSON. Es enthält:

- öffentliche Keycloak-URL / Hostname, Doku-URL, Ports
- Admin- und Postgres-Zugangsdaten (Entwicklungsstandard)
- Realms, Realm-Rollen, Client-Rollen, Gruppen
- Clients: `public`, `confidential`, `bearer-only`, `service-account`
- Benutzer mit Passwort, E-Mail, Name, Rollen, Gruppen, Attributen
- Client-Scopes und Mapper
- Token-Laufzeiten
- optional pro Realm einen Block `keycloak:` oder `raw:`, der in das erzeugte Realm-JSON gemischt wird

Der Generator prüft die Datei und meldet `init.yaml:<Zeile>: <Feld>: <Meldung>`.

Standard-Demodaten:

- Realm `shop`: öffentlicher PKCE-Client `shop-web`, API `shop-api`, Client-Credentials-Client `shop-service`, Passwort-Grant-Testclient `shop-cli`, Benutzer `alice` / `bob` / `vera` / `tess`
- Realm `internal`: zweites Realm für Multi-Realm-Tests

## Beispielkonfigurationen

`./kc.sh up` und `./kc.sh generate` schreiben Beispieldateien nach `generated/examples/<realm>/`. Die Doku zeigt dieselben Dateien mit Download-Links. `generated/` wird bei jedem Start neu erzeugt und nicht eingecheckt.

Pro Realm entstehen:

- Spring Boot: `application.yaml` für JWT-Resource-Server, OAuth2-Login und Client Credentials, dazu `SecurityConfig.java` für Realm- und Client-Rollen und einen ausgehenden `RestClient`
- Quarkus: `application.properties` für OIDC-Service und OIDC-Client, dazu ein kurzes `ApiResource.java`
- Node.js: `package.json` und `server.js` (Express, `jose` für JWT-Prüfung, `openid-client` für Client Credentials)
- `<realm>.http` für IntelliJ HTTP Client und VS Code REST Client
- `<realm>.postman_collection.json` (Postman Collection v2.1)
- eine Bruno-Collection unter `bruno/`
- `<realm>-examples.zip` mit diesen Dateien

Das Spring-Boot-Login-Beispiel nutzt den öffentlichen Client. Die Redirect-URI steht bereits in der Standard-`init.yaml` (`http://localhost:8081/...` für `shop`, `http://localhost:8091/...` für `internal`). Nach einer Umbenennung des Clients diese URI anpassen und neu laden.

Die Beispielports liegen neben Keycloak und der Doku: Spring Boot `8081`, Quarkus `8082`, Node.js `3000` für das erste Realm. Jedes weitere Realm verschiebt diese Ports.

## HTTP und HTTPS

Die Container sprechen HTTP. Lokal reicht `public_url: http://localhost:8080`.

Auf einem Testserver `public_url` und `docs_url` auf die Adressen setzen, die tatsächlich geöffnet werden. Endet TLS an einem Reverse Proxy, bleibt Keycloak dahinter auf HTTP, und `public_url` wird die öffentliche `https://…`-Adresse. Tokens tragen dann den richtigen Issuer.

## Fehlerbehebung

- **Port belegt:** `settings.ports` in `init.yaml` ändern und `./kc.sh reload` ausführen.
- **Login oder Token-Issuer falsch:** `public_url` muss zur URL im Browser oder Client passen.
- **Import hat Änderungen nicht übernommen:** Keycloak importiert ein Realm nur beim ersten Anlegen. `./kc.sh reload` ausführen.
- **Beispielkonfigurationen zeigen alte Werte:** sie entstehen zusammen mit der Doku. `./kc.sh generate` oder `./kc.sh reload` ausführen.
- **Generator fehlgeschlagen:** Compose-Logs von `generator` lesen. Validierungsfehler enthalten YAML-Zeile und Feld.
- **Keycloak bleibt unhealthy:** `docker compose logs keycloak`. Der erste Start kann eine Minute dauern, während die Realms importiert werden.

## Sicherheit

Diesen Stack nur für Entwicklung und Tests verwenden. Beispielpasswörter und Client-Secrets sind öffentliche Entwicklungswerte. Den Stack nicht in ein nicht vertrauenswürdiges Netz stellen und die Beispielzugangsdaten nirgendwo sonst verwenden.
