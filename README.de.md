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

## So sieht es aus

Die Screenshots stammen von einem lokalen Lauf mit dem Standard-Stack.

Bearbeitet wird die kommentierte `init.yaml`. Das ist die einzige Datei, die man normalerweise ändert.

![Kommentierte init.yaml im Editor mit öffentlicher URL, Doku-URL, Ports und Admin-Zugangsdaten](docs/screenshots/init-yaml.png)

Der Stack startet mit `./kc.sh up`. Wenn die Container healthy sind, gibt der Befehl die Doku- und Keycloak-URLs aus.

![Terminalausgabe von ./kc.sh up mit healthy Containern und den URLs für Doku, Keycloak und Discovery](docs/screenshots/kc-up.png)

Die Doku öffnen. Das Statusfeld wechselt auf **Keycloak is ready**.

![Doku-Startseite mit dem Status Keycloak is ready, den lokalen URLs und den Realm-Karten shop und internal](docs/screenshots/docs-home.png)

Jede Realm-Seite zeigt Endpunkte, Clients und Benutzer, einschließlich der Entwicklungs-Secrets und Passwörter.

![Shop-Realm-Seite mit dem PKCE-Login-Button und der Endpunktliste](docs/screenshots/shop-endpoints.png)

![Shop-Clients und Benutzer mit Client-Secrets und dem Entwicklungspasswort von alice](docs/screenshots/shop-clients-users.png)

Ein Client-Credentials-Aufruf liefert ein Access Token. Das Token unten ist gekürzt.

![Terminal-curl-Aufruf für ein Client-Credentials-Token von shop-service und eine gekürzte JSON-Antwort](docs/screenshots/curl-client-credentials.png)

**Login with PKCE** öffnet Keycloak. Nach dem Login als `alice` zeigt die Callback-Seite das dekodierte Token.

![Login-Callback mit Erfolgsmeldung und dekodiertem Access Token mit den Rollen admin und user](docs/screenshots/pkce-callback.png)

![Dekodierte Access-Token-Claims von alice mit preferred_username, E-Mail und Client-Rollen von shop-api](docs/screenshots/pkce-token-claims.png)

Dieselbe Realm-Seite bietet die erzeugten Beispielkonfigurationen zum Download und zeigt eine Vorschau.

![Download-Tabelle der Beispielkonfigurationen für Spring Boot, Quarkus, Node.js, REST Client, Postman und Bruno](docs/screenshots/example-downloads.png)

![Vorschau der erzeugten Spring-Boot-application.yaml mit dem Shop-Issuer und dem Entwicklungs-Secret von shop-service](docs/screenshots/spring-boot-preview.png)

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

![Terminalausgabe von ./kc.sh up mit healthy Containern und den URLs für Doku, Keycloak und Discovery](docs/screenshots/kc-up.png)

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

![Kommentierte init.yaml im Editor mit öffentlicher URL, Doku-URL, Ports und Admin-Zugangsdaten](docs/screenshots/init-yaml.png)

Standard-Demodaten:

- Realm `shop`: öffentlicher PKCE-Client `shop-web`, API `shop-api`, Client-Credentials-Client `shop-service`, Passwort-Grant-Testclient `shop-cli`, Benutzer `alice` / `bob` / `vera` / `tess`
- Realm `internal`: zweites Realm für Multi-Realm-Tests

Nach `./kc.sh up` http://localhost:8000 öffnen. Die Startseite zeigt, ob Keycloak bereit ist. Jede Realm-Seite listet Endpunkte, Clients, Benutzer, einen PKCE-Login-Test und ein Client-Credentials-curl-Beispiel.

![Doku-Startseite mit dem Status Keycloak is ready, den lokalen URLs und den Realm-Karten shop und internal](docs/screenshots/docs-home.png)

![Shop-Realm-Seite mit dem PKCE-Login-Button und der Endpunktliste](docs/screenshots/shop-endpoints.png)

![Shop-Clients und Benutzer mit Client-Secrets und dem Entwicklungspasswort von alice](docs/screenshots/shop-clients-users.png)

![Terminal-curl-Aufruf für ein Client-Credentials-Token von shop-service und eine gekürzte JSON-Antwort](docs/screenshots/curl-client-credentials.png)

![Login-Callback mit Erfolgsmeldung und dekodiertem Access Token mit den Rollen admin und user](docs/screenshots/pkce-callback.png)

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

![Download-Tabelle der Beispielkonfigurationen für Spring Boot, Quarkus, Node.js, REST Client, Postman und Bruno](docs/screenshots/example-downloads.png)

![Vorschau der erzeugten Spring-Boot-application.yaml mit dem Shop-Issuer und dem Entwicklungs-Secret von shop-service](docs/screenshots/spring-boot-preview.png)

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
