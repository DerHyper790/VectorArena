# Online spielen und Windows-EXE verteilen

## Sofort testen

Die Datei `dist/VectorArena.exe` startet den Launcher unter Windows 64 Bit. „Lokal testen“ öffnet das Spiel im Browser. Der lokale Server läuft, solange der Launcher geöffnet ist. Für das Heimnetz kann „Lokales Spiel im Heimnetz freigeben“ aktiviert werden. Andere Geräte öffnen die angezeigte Adresse im Browser. Windows muss die Verbindung gegebenenfalls in der Firewall zulassen. Heimnetz-HTTP ist unverschlüsselt. Dort nur Testkonten verwenden und den Port nicht ins Internet weiterleiten.

Für Freunde außerhalb des Heimnetzes muss zuerst ein gemeinsamer öffentlicher Server eingerichtet werden. Danach im Launcher dessen HTTPS-Adresse eintragen. Der Launcher öffnet das Spiel im Browser. Alle Spieler müssen dieselbe Serveradresse verwenden.

## Öffentlichen Testserver einrichten

1. Den Inhalt dieses Ordners als eigenes GitHub-Repository anlegen. Private Dateien und Datenbanken gehören nicht ins Repository.
2. In Firebase ein Projekt erstellen. Unter Authentication den Anbieter „E-Mail/Passwort“ aktivieren. Eine Cloud-Firestore-Datenbank erstellen und die Regeln aus `firestore.rules` veröffentlichen.
3. Im Firebase-Projekt eine Web-App registrieren und den Web-API-Key aus deren Konfiguration kopieren. Für den Server ein Dienstkonto mit Zugriff auf Firebase Authentication und Firestore einrichten. Die JSON-Datei des Dienstkontos privat aufbewahren.
4. Bei Render einen Web Service aus dem Repository erstellen. `render.yaml` enthält eine Vorlage für den Free-Plan. Den Wert von `FIREBASE_WEB_API_KEY` setzen. Die private Dienstkonto-Datei als Secret File `firebase-service.json` hinterlegen. `GOOGLE_APPLICATION_CREDENTIALS` verweist auf `/etc/secrets/firebase-service.json`. `VECTOR_FIRESTORE=1` aktiviert die Cloud-Speicherung. Die Vorlage setzt außerdem `HOST` und `VECTOR_DB`.
5. Nach dem Start die HTTPS-Adresse des Web Service öffnen und mit zwei Konten testen. Cloud-Konten speichern Fortschritt und Skins in Firestore. Sitzungen liegen auf dem Spielserver. Nach einem Neustart kann eine erneute Anmeldung erforderlich sein.

Render Free ist für Tests gedacht und kann nach Inaktivität herunterfahren. Das lokale Dateisystem ist flüchtig. Firebase und Render haben Nutzungsgrenzen. Vor dem Aktivieren kostenpflichtiger Tarife die aktuellen Bedingungen prüfen. Der Server hält Matches im Arbeitsspeicher. Deshalb nur eine Instanz betreiben. Für einen größeren öffentlichen Betrieb fehlen unter anderem Lasttests, ein verteilter Matchdienst, belastbarer Missbrauchsschutz, Backups und Monitoring.

## Entwicklerkonto

Zuerst ein normales Konto im Spiel registrieren. Die Rolle wird ausschließlich auf dem Server vergeben. Auf einem lokalen Launcher kann der Besitzer „Lokale Rollen verwalten“ nutzen. Die Rolle `developer` oder `admin` schaltet in der Lobby „Dev-Training“ frei. Im Training öffnet V oder das Spielmenü das Dev-Menü. Dort lassen sich Gegenstände geben und die stationären Ziele zurücksetzen. Trainingsrunden zählen nicht zum Fortschritt.

Auf einem selbst verwalteten Server mit Python und denselben Datenbank- und Firebase-Umgebungsvariablen kann der Betreiber die Rolle setzen.

```powershell
python accounts.py role spieler@example.com developer
```

Für Firebase benötigt der Befehl dieselben Dienstkonto-Zugangsdaten wie der Server und schreibt die Rolle nach `playerRoles` in Firestore. Nach einer Rollenänderung bei Firebase erneut anmelden. Keine Standardpasswörter oder öffentlichen Admin-Zugänge existieren.

## GitHub-Updates

1. Das Repository öffentlich bereitstellen. In dessen Actions-Variablen `GAME_URL` auf die öffentliche HTTPS-Spieladresse setzen.
2. `version.txt` auf die neue Version im Format `1.0.2` setzen. Einen gleichnamigen Tag mit Präfix v, etwa `v1.0.2`, pushen.
3. Der Workflow `.github/workflows/release.yml` baut die Windows-EXE und veröffentlicht sie mit `SHA256SUMS` als GitHub Release. Die Repository-Einstellungen müssen dem Workflow das Veröffentlichen von Releases erlauben.
4. Freunde laden die erste EXE aus dem Release herunter. Der Launcher prüft beim Start das neueste Release des eingetragenen öffentlichen Repositories. Bei aktivierten automatischen Updates lädt er eine neuere Version, prüft die SHA-256-Prüfsumme und startet neu. Die EXE muss in einem beschreibbaren Ordner liegen.

Die Prüfsumme schützt vor beschädigten Downloads. Sie stammt aus demselben GitHub-Release und ersetzt keine unabhängige Codesignatur. Nur ein vertrauenswürdiges Repository eintragen. Die EXE ist nicht digital signiert, deshalb kann Windows eine SmartScreen-Warnung anzeigen.

## Eigene Builds und Skins

```powershell
python -m pip install pyinstaller
.\build_windows.ps1 -Repository "Besitzer/Repository" -GameUrl "https://dein-spiel.example"
python -m unittest discover -q
```

`cosmetics.json` enthält IDs, Namen, Slots, Seltenheit, Preise und Bilddateien. Neue 2D-Bilder liegen unter `assets`. Operator-Bilder sollten von oben nach rechts ausgerichtet sein und einen quadratischen transparenten Hintergrund besitzen. `weapons.json` und `ammo.json` konfigurieren die Spielgegenstände. Nach Änderungen den Server neu starten und für die EXE erneut bauen.

Der lokale Launcher enthält einen separaten Testserver. Öffentliche Server verwenden die Python-Quelldateien und die Cloud-Konfiguration. Firebase-Zugangsdaten werden nicht in die EXE eingebaut.
