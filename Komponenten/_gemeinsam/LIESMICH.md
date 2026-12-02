# Gemeinsame Dateien aller Grafiken

Hier – und nur hier – werden die Schriften gepflegt.

| Ordner | Inhalt | geht in |
|---|---|---|
| `fonts/` | SRG SSR Type als WOFF2 und `fonts.json` (Datei → Gewicht/Stil) | jede Grafik unter `fonts/` |

**Verteilen:**

```bash
python3 verteilen.py           # mit Ausgabe
python3 verteilen.py --still   # nur Änderungen melden
```

Jede oGraf-Grafik muss laut EBU-Richtlinie ein vollständiges Paket sein. Deshalb werden die
Dateien kopiert und nicht verknüpft. Verknüpfungen synchronisiert OneDrive ausserdem nicht
zuverlässig.

**Neue Schrift:** Datei hier ablegen, in `fonts.json` eintragen, `python3 verteilen.py`.
Fehlende Dateien überspringt die Grafik, sie fällt dann auf die Systemschrift zurück.
