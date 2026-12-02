# Stream Deck über Bitfocus Companion

Der Grafik-Server braucht kein eigenes Companion-Modul: Alle Befehle sind einfache HTTP-Aufrufe.
In Companion genügt die Verbindung **Generic HTTP**, als Basis-URL die Adresse des Grafik-Rechners,
z. B. `http://192.168.1.50:8797`. Damit der Server von aussen erreichbar ist, muss er mit
`--host 0.0.0.0` laufen.

## Fertige Konfiguration

`ecoTalk.companionconfig` in diesem Ordner enthält alles: die Verbindung, eine Seite mit
32 Tasten und den Auslöser, der die Beschriftungen nachliest.

**Importieren:** Companion öffnen → *Import / Export* → *Import* → Datei auswählen.
Dabei *Buttons*, *Triggers*, *Custom Variables* und *Connections* anhaken.
⚠️ Der Import **ersetzt** die bestehende Seite 1. Vorher einmal exportieren, wenn dort
etwas drauf ist, das Du behalten willst.

Die Datei zeigt auf `http://127.0.0.1:8797`, also auf denselben Rechner. Läuft Companion
auf einem anderen, entweder nach dem Import in der Verbindung die *Base URL* ändern
oder die Datei gleich passend erzeugen:

```bash
python3 erzeuge_config.py --host 192.168.1.50
```

Das Skript schreibt die Datei neu – deshalb liegt sie als Skript und nicht nur als JSON hier:
über tausend Zeilen JSON, fast alles 24-mal dasselbe.

Geschrieben wird Exportversion 6 (das Format von Companion 3). Companion 4 und 5 lesen das
und rechnen es beim Import auf ihr eigenes Format hoch. Dieselbe Datei läuft damit auch auf
älteren Installationen.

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

In der fertigen Konfiguration liegt in Reihe 4 von links nach rechts:
SEITE ▶ · ▲ VORH. · ▼ NÄCHST. · EIN +▼ · EIN · AUS · AUTO-AUS · CASPAR NEU.
LEEREN ist nicht dabei – acht Plätze, und AUS reicht im Normalfall. Wer es braucht,
hängt es im Skript an die Liste `befehle` an.

Weitere: `/sd/umschalten` (ein/aus), `/sd/kategorie/Gast`, `/sd/liste` (neu einlesen),
`/sd/auto/8` (feste Sekundenzahl), `/sd/waehle/5` (nach Listenposition, ab 0).

## Beschriftung und Farben

Companion kann Text aus einer HTTP-Antwort in eine Benutzervariable schreiben (Aktion *HTTP GET* mit
*Store result in variable*). Dafür gibt es zwei Endpunkte, die reinen Text liefern:

| URL | Antwort |
|---|---|
| `/sd/slottext/1` … `/sd/slottext/24` | Name im jeweiligen Slot, mit `▶ ` davor, wenn er ausgewählt ist |
| `/sd/status?format=text` | zwei Zeilen: `ON AIR` oder `bereit`, darunter der Name |
| `/sd/onair` | nur ein Wort: `ON AIR` oder `bereit` – damit Companion es direkt vergleichen kann |

Genau das macht der Auslöser in der fertigen Konfiguration: einmal pro Sekunde 24-mal `/sd/slottext/N`,
dazu `/sd/status?format=text` und `/sd/onair`, jeweils in eine eigene Variable (`et_slot1` … `et_slot24`,
`et_status`, `et_onair`). Läuft der Grafik-Server nicht, bleiben die Tasten einfach leer – es stürzt
nichts ab.

Welcher Eintrag ausgewählt ist, steht schon im Text: `/sd/slottext/N` setzt ein `▶ ` davor.
Die Taste EIN wird rot, sobald `et_onair` auf `ON AIR` steht (interne Rückmeldung
*Variable: Check value*).

## Wenn Companion auf einem anderen Rechner läuft

Grafik-Server mit `--host 0.0.0.0` starten und in Companion die IP des Grafik-Rechners eintragen.
Der AMCP-Port von CasparCG (5250) bleibt dabei zu – dort spricht nur der Grafik-Server, lokal.
