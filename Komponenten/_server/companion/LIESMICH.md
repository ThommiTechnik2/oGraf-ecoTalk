# Stream Deck über Bitfocus Companion

Der Grafik-Server braucht kein eigenes Companion-Modul: Alle Befehle sind einfache HTTP-Aufrufe.
In Companion genügt die Verbindung **Generic HTTP**, als Basis-URL die Adresse des Grafik-Rechners,
z. B. `http://192.168.1.50:8797`. Damit der Server von aussen erreichbar ist, muss er mit
`--host 0.0.0.0` laufen.

Jeder Befehl geht als **GET oder POST** und antwortet mit dem vollständigen Zustand als JSON.

## Belegung wie im Controller (Stream Deck XL, 8×4)

Reihen 1–3 sind die 24 Einträge der aktuellen Seite, Reihe 4 die Befehle – genau wie die Tastenfläche
in der Web-App, damit beide Bedienungen gleich aussehen.

| Taste | URL | Wirkung |
|---|---|---|
| Eintrag 1–24 | `/sd/slot/1` … `/sd/slot/24` | wählt den Eintrag aus; ist etwas auf Sendung, wird direkt gewechselt |
| | `/sd/slot/3?ein=1` | wählt **und** blendet sofort ein |
| SEITE ▶ | `/sd/seite/vor` | nächste 24 Einträge |
| ▲ VORH. | `/sd/vorherige` | Auswahl eins hoch |
| ▼ NÄCHSTE | `/sd/naechste` | Auswahl eins runter |
| EIN | `/sd/ein` | Bauchbinde einblenden |
| AUS | `/sd/aus` | ausblenden (`?sofort=1` ohne Animation) |
| EIN +▼ | `/sd/ein-weiter` | einblenden und schon den nächsten Eintrag wählen |
| AUTO-AUS | `/sd/auto/zyklus` | schaltet 0 → 5 → 8 → 12 Sekunden durch |
| LEEREN | `/sd/leeren` | Grafik ganz aus dem Renderer nehmen |
| CASPAR NEU | `/sd/caspar/neu` | Renderer-Seite in CasparCG neu laden |

Weitere: `/sd/umschalten` (ein/aus), `/sd/kategorie/Gast`, `/sd/liste` (neu einlesen),
`/sd/auto/8` (feste Sekundenzahl), `/sd/waehle/5` (nach Listenposition, ab 0).

## Beschriftung und Farben

Companion kann Text aus einer HTTP-Antwort in eine Benutzervariable schreiben (Aktion *HTTP GET* mit
*Store result in variable*). Dafür gibt es zwei Endpunkte, die reinen Text liefern:

| URL | Antwort |
|---|---|
| `/sd/slottext/1` … `/sd/slottext/24` | Name im jeweiligen Slot, mit `▶ ` davor, wenn er ausgewählt ist |
| `/sd/status?format=text` | zwei Zeilen: `ON AIR` oder `bereit`, darunter der Name |

Dafür in Companion einen **Trigger** anlegen, der jede Sekunde läuft und diese Abfragen macht. Läuft der
Grafik-Server nicht, bleiben die Tasten einfach leer – es stürzt nichts ab.

Wer die Tasten farbig haben will wie in der Web-App (blau = ausgewählt, rot = auf Sendung), wertet im
Trigger zusätzlich `/sd/status` (JSON) aus: `auf_sendung`, `index`, `seite` und `slots`.

## Wenn Companion auf einem anderen Rechner läuft

Grafik-Server mit `--host 0.0.0.0` starten und in Companion die IP des Grafik-Rechners eintragen.
Der AMCP-Port von CasparCG (5250) bleibt dabei zu – dort spricht nur der Grafik-Server, lokal.
