# Vector Arena

Die Windows-EXE liegt unter `dist/VectorArena.exe`. Die Anleitung für Konten,
Firebase, öffentlichen Betrieb, Entwicklerrollen und GitHub-Updates steht in
[ONLINE-SETUP.md](ONLINE-SETUP.md).

Eigenständiges 2D-Battle-Royale im Browser mit eigener Oberfläche, Bots und lokalem Mehrspielermodus. Das Spiel verwendet fiktive Energie-Emitter mit farbiger Beute.

## Start

Unter Windows `start.cmd` doppelt anklicken oder im Ordner `python server.py` ausführen. Anschließend [Vector Arena öffnen](http://127.0.0.1:8081/).

Ein zweiter Spieler kann einen anderen Browser oder ein privates Fenster verwenden. Für ein lokales Netzwerk kann der Server mit `$env:HOST="0.0.0.0"` gestartet werden. Andere Geräte öffnen die lokale IP des Hosts auf Port 8081.

## Matchablauf

Die Spawn-Insel öffnet für 24 Sekunden. Danach fliegt das Flugzeug auf einer zufälligen Route über die Karte. Absprung und Fallschirm lassen sich selbst auslösen. Ohne Eingabe erfolgt die Landung automatisch. Die entspannte Einstellung reduziert Bot-Tempo und Zonenschaden.

## Beute und Steuerung

| Eingabe | Aktion |
| --- | --- |
| WASD / Pfeile | Bewegung |
| Maus | Zielen |
| Linksklick halten | Ausgewählten Emitter auslösen |
| 1–5 / Mausrad | Zielslot auswählen |
| E | Kiste öffnen, Beute in den gewählten Slot aufnehmen, Tür öffnen, Teammitglied retten |
| X | Ausgewählten Gegenstand ablegen |
| R | Ausgewählte Waffe nachladen |
| I | Waffenwerte anzeigen |
| Leertaste | Ausgewählten Gegenstand benutzen oder abspringen / Schirm öffnen |
| Q | Vorherigen Slot auswählen |
| F | Inventar untersuchen |
| M / Esc | Karte / Spielmenü |
| ⛶ | Vollbild |

Alle Slots starten leer, das Schild beginnt bei 0. Beute landet zuerst in einem freien Slot. Bei vollem Inventar wird der gewählte Gegenstand fallen gelassen. Gleiche Munition stapelt sich. Slots können gezogen oder über „Slots sortieren“ getauscht werden. Beim Ziehen außerhalb der Slot-Leiste fällt der Gegenstand auf den Boden. Kisten lassen Beute auf dem Boden liegen. Die Seltenheiten reichen von Grau über Grün, Blau, Lila und Gold bis zu Rosa für Mythisch.

## Eigene Spielgegenstände

1. Ein Bild als PNG, WebP, JPG oder SVG in `assets/` ablegen. Ein einfacher Dateiname wie `meine_waffe.png` funktioniert.
2. In `weapons.json` einen Eintrag nach diesem Muster ergänzen.

```json
"meine_waffe": {
  "name": "Mein Impuls",
  "rarity": "Epic",
  "image": "meine_waffe.png",
  "ammo": "ammo_medium",
  "mag": 20,
  "reload": 2.5,
  "range": 300,
  "interval": 0.4,
  "damage": 22,
  "spread": [0],
  "weight": 4,
  "min_spawn": 0
}
```

`rarity` bestimmt die Farbe. `weight` bestimmt das relative Auftreten bei zufälliger Waffenbeute. `min_spawn` legt eine Mindestzahl pro Karte fest. `mag`, `reload`, `range`, `interval`, `damage` und `spread` steuern die Spielwerte. Munitionsarten und Packungsgrößen stehen in `ammo.json`. Nach Änderungen den Server neu starten und die Seite neu laden.

Kleine Schildtränke geben nach 2 Sekunden 25 Schild bis maximal 50. Große Schildtränke geben nach 5 Sekunden 50 Schild bis maximal 100. Bewegung und Treffer unterbrechen die Nutzung. Schild absorbiert Schaden zuerst.

## Projekt

- `server.py` – HTTP, Sitzungen, SQLite, Shop, Party und Matchmaking
- `royale.py` – Simulation, Bots, Beute, Zone und Inventar
- `energy.py` – fiktive Emitter, Seltenheit und zeitgesteuerte Tränke
- `drop.py` – Spawn-Insel, Flugroute und Fallschirm
- `app.js` – Oberfläche und Eingaben
- `game.js` – Spielwelt und Effekte
- `preview.js` – kosmetische Vorschau
- `test_royale.py` – Simulationstests

Tests mit `python -m unittest -v` ausführen.

## Grenzen

Der Prototyp ist für einen einzelnen lokalen Server ausgelegt. Öffentlicher Betrieb benötigt zusätzliche Kontosicherheit, Moderation, Lasttests und geeignete Infrastruktur. Es gibt keine Echtgeldzahlungen und keine vollständige Kopie der Inhalte der Vorbilder.
