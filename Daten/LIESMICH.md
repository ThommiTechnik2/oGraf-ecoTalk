# Daten

`gaeste.json` ist die einzige Datenquelle. Der Grafik-Server liest die Datei alle zwei
Sekunden neu ein – Änderungen greifen also auch während der Sendung, ohne Neustart.
Kein Grist, kein Excel.

| `typ` | Grafik | Felder |
|---|---|---|
| `angebot` | „Ein Angebot der SRG SSR" | keine, fester Text |
| `name` | Bauchbinde nur Name | `zeile1` |
| `gast` | Bauchbinde Name + Funktion | `zeile1`, `zeile2` |
| `abspann` | Abspann | `leitung`, `redaktion`, `regie`, `datum`, `url` (unter `daten`) |

`zeile1`/`zeile2` sind gleichzeitig die Beschriftung im Controller und auf dem Stream Deck.
`kategorie` wird im Controller zum Filter.

`name` und `gast` laden dieselbe Grafik. Der Unterschied ist nur, dass `name` die Funktion
leer lässt – dann bleibt die helle Fläche unter dem Balken weg. Zwei Typen gibt es, damit im
Controller und auf dem Stream Deck zwei Knöpfe stehen und niemand während der Sendung erst
ein Feld leeren muss.

Beim Abspann sind `leitung`, `redaktion` und `regie` einzeln weglassbar: eine leere Angabe
lässt die ganze Gruppe verschwinden, die übrigen rücken auf.

## Das Datum im Abspann

Das Sendungsdatum. Steht `datum` leer, nimmt der Server das heutige Datum des Rechners,
auf dem er läuft. Im Controller ist es überschreibbar.

Ausgegeben wird immer mit ausgeschriebenem Monatsnamen und Jahr:

| Eingabe | Ausgabe |
|---|---|
| (leer) | heutiges Datum, z. B. `2. Dezember 2026` |
| `30.11.` | `30. November 2026` (Jahr = laufendes Jahr) |
| `30.11.2027` | `30. November 2027` |
| `30. November 2027` | unverändert übernommen |
