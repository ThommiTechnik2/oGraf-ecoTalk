# oGraf ecoTalk

Sendungsgrafiken für den ecoTalk als oGraf-Komponenten nach
[EBU OGraf v1](https://ograf.ebu.io/v1/specification/docs/Specification.html).
Ausgespielt werden sie über CasparCG: dessen HTML-Producer spielt die Renderer-Seite,
die DeckLink gibt Key und Fill an den Kayenne.

```
Laptop (Browser, Stream Deck) ──Netz──► oGraf-Rechner :8797  Grafik-Server
                                              │
                        CasparCG Kanal 1 ◄────┘ /renderer  ──► SDI Fill + Key ──► Kayenne
```

Aufbau und Bedienung sind dieselben wie beim [Rundschau Talk](https://github.com/ThommiTechnik2/oGraf-RundschauTalk).
Port 8797, weil 8795 zu den Wahlen und 8796 zum Rundschau Talk gehört – alle drei Projekte
können gleichzeitig laufen.

## Starten

```bash
./"ecoTalk starten.sh"       # Linux (Produktion, mit CasparCG)
```
Auf dem Mac `ecoTalk starten.command` doppelklicken – dort läuft alles ausser CasparCG,
zum Bauen und Prüfen im Browser.

| Seite | Adresse |
|---|---|
| Controller (Web-App) | <http://localhost:8797/> |
| Vorschau einer Grafik allein | <http://localhost:8797/vorschau> (`?grafik=angebot`, `?grafik=bauchbinde`, `?grafik=abspann`) |
| Renderer-Seite | <http://localhost:8797/renderer> |
| oGraf-Server-API | <http://localhost:8797/ograf/v1/> |

## Die Grafiken

Drei oGraf-Pakete, vier Knöpfe. Alle teilen sich denselben Layer – es ist immer nur eine
davon auf Sendung.

| `typ` | Grafik | Felder |
|---|---|---|
| `angebot` | «Ein Angebot der SRG SSR» | keine, fester Text |
| `name` | `bauchbinde` ohne Funktion | `zeile1` |
| `gast` | `bauchbinde` mit Funktion | `zeile1`, `zeile2` |
| `abspann` | Abspann | `leitung`, `redaktion`, `regie`, `datum`, `url` |

**`name` und `gast` sind dieselbe Grafik.** Ohne Funktion bleibt die helle Fläche unter dem
Balken einfach weg – genau so macht es die Sendung auch. Zwei Typen gibt es nur, damit im
Controller und auf dem Stream Deck zwei Knöpfe stehen und während der Sendung niemand erst
ein Feld leeren muss.

`playAction` ein, nochmals `playAction` oder `stopAction` aus, `updateAction` tauscht den Text
auch auf Sendung. Der Abspann läuft nach dem Start von selbst weiter: Karte 1 (Leitung,
Redaktion, Regie) steht 2,6 s, dann rollt Karte 2 (© SRF, Datum, URL) nach und bleibt stehen,
bis ausgeblendet wird.

### Liste und Daten

`Daten/gaeste.json`, Beschreibung der Felder in [Daten/LIESMICH.md](Daten/LIESMICH.md).
Der Server liest die Datei alle zwei Sekunden neu ein, Änderungen greifen also auch während
der Sendung. Kein Grist – für vier Grafiken wäre das Overkill.

Das Datum im Abspann ist das Sendungsdatum. Steht es leer, nimmt der Server das heutige Datum
des Rechners; im Controller ist es überschreibbar. Ausgegeben wird immer mit ausgeschriebenem
Monatsnamen und Jahr (`30.11.` → `30. November 2026`).

## Bedienung

Die Tastenfläche in der Web-App entspricht 1:1 dem Stream Deck XL (8×4): Reihen 1–3 sind
Einträge der Liste, Reihe 4 die Befehle. Beides ruft dieselben Befehle auf.

| | Web-App | Stream Deck |
|---|---|---|
| Einblenden | `Enter` oder EIN | `/sd/ein` |
| Ausblenden | `Esc` oder AUS | `/sd/aus` |
| Auswahl | `↑` `↓` oder anklicken | `/sd/vorherige`, `/sd/naechste`, `/sd/slot/1…24` |
| Ein und nächste wählen | `Leertaste` | `/sd/ein-weiter` |
| Auto-Aus (0/5/8/12 s) | AUTO-AUS | `/sd/auto/zyklus` |

Alle Befehle stehen in `Komponenten/_server/companion/LIESMICH.md`.

## Inhalt

```
Komponenten/
  angebot/ bauchbinde/ abspann/   je ein eigenständiges oGraf-Paket
    *.ograf.json                  Manifest
    graphic.mjs                   Web Component, Default-Export
    gemeinsam.mjs  fonts/         Kopien aus _gemeinsam
  _gemeinsam/
    js/gemeinsam.mjs              Farben, Logo, Schriftladen, oGraf-Lebenszyklus
    fonts/                        SRG SSR Type
    verteilen.py                  kopiert beides in jede Grafik
  _server/
    grafik_server.py              oGraf-Server-API, Renderer, Controller, CasparCG-Wächter
    renderer.html  controller.html  vorschau.html
    pruef.html                    rendert eine Grafik allein, zum Nachmessen gegen die Referenz
    casparcg/                     CasparCG-Konfiguration und Anleitung
    companion/                    ecoTalk.companionconfig, Erzeugerskript, Anleitung
Daten/gaeste.json
referenz/                         Bildschirmaufnahmen aus der Sendung (nicht im Repo)
```

Jede oGraf-Grafik muss ein vollständiges Paket sein, deshalb liegen Schriften und das gemeinsame
Modul als Kopie in jeder Grafik. Nach Änderungen in `_gemeinsam`:
`python3 Komponenten/_gemeinsam/verteilen.py` (das Startskript macht das bei jedem Start).

## Aus den Referenzen gemessen

Alle drei Aufnahmen wurden Bild für Bild ausgewertet, danach wurde jede gebaute Grafik
gerendert und mit denselben Werkzeugen gegengemessen. Die Werte unten sind die, bei denen
Nachbau und Aufnahme übereinstimmen – meist auf ein Pixel genau.

| Element | Wert (1920×1080) |
|---|---|
| Rot der Balken | `#70061a` |
| Helle Fläche / Text darauf | `#fefefe` / `#323232` |
| SRF- und SRG-SSR-Signet | `#ad001e` |
| Logo «eco talk» | «eco» ab x 68, Grundlinie 918, 152 px breit; «talk» ab x 123, Grundlinie 984 |

| Grafik | Geometrie | Bewegung |
|---|---|---|
| Bauchbinde | Balken y 870.5–974.5 (Höhe 104), links bündig, rechts Text + 19, mindestens bis x 847. Name ab x 362, Versalhöhe 53.5, Grundlinie 951. Helle Fläche y 976–1036, Funktion ab x 364, Versalhöhe 29.5 | Balken wächst von der Naht bei y 975 nach oben, die helle Fläche von derselben Naht nach unten, je 700 ms gebremst. Logo und Name schieben sich 175 px von unten herein, der Name 110 ms später. Aus: spiegelbildlich in 690 ms |
| Angebot | Signet x 1614–1812, y 912–978. «Ein Angebot der» endet bei x 1601, Versalhöhe 21.6, Grundlinie 955 | Öffnet aus der linken Signetkante: Signet nach rechts, Text nach links, 710 ms, Text 150 ms später. Aus: das Signet wird nach rechts zugeschoben, 600 ms |
| Abspann | Balken über die volle Breite, y 900.3–980.3 (Höhe 80). Logo ab x 69 (Faktor 0.808). Text ab x 326, Versalhöhe 28.3, Grundlinie 955, Gruppenabstand 52. SRF-Signet 90×59 bei y 911 | Balken wächst in 410 ms nach oben, Inhalt schiebt sich 135 px herein. Karte 1 steht 2,6 s, dann senkrechte Rolle von 280 ms auf Karte 2 |

Die Farben sind die aus der Aufnahme, nicht die aus einem Markenhandbuch. Liegen die
offiziellen Werte vor, stehen sie in `_gemeinsam/js/gemeinsam.mjs` an einer Stelle.

### Nachmessen

`Komponenten/_server/pruef.html` rendert eine einzelne Grafik ohne Bedienoberfläche, mit
einem Hintergrund, auf dem man Weiss und Rot sieht:

    http://localhost:8797/grafiken/_server/pruef.html?g=bauchbinde&d=%7B%22zeile1%22%3A%22Eveline%20Kobler%22%7D

`g` ist der Ordner der Grafik, `d` sind die Felder als JSON, `karte=2` zeigt beim Abspann
gleich die zweite Karte.

## Offene Punkte

- Das Logo ist als Schriftzug in SRG SSR Type Heavy nachgebaut und auf die gemessene Breite
  eingepasst. Liegt das offizielle Logo als Vektor vor, gehört es an diese Stelle.
- Datum und URL im Abspann sind rund 5 % schmaler als in der Aufnahme – dieselbe Versalhöhe,
  aber etwas enger. Alles andere im Abspann stimmt auf ein bis zwei Pixel.
- Die Mindestbreite des Bauchbindenbalkens (847) stützt sich auf nur zwei Messpunkte.
  Taucht ein deutlich kürzerer Name auf, ist das der Wert zum Nachprüfen.
- Das Ausblenden des Abspanns war in der Referenz nicht zu sehen (die Aufnahme bricht vorher
  ab); eingesetzt ist das Spiegelbild der Einblendung.
