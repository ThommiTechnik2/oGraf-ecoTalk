# CasparCG: SDI-Ausgabe an den Kayenne

CasparCG ist hier nur der «Browser mit SDI-Ausgang»: Sein HTML-Producer spielt die Renderer-Seite des
Grafik-Servers ab und gibt sie über die DeckLink aus. Gesteuert wird alles über Stream Deck, Controller
und Grafik-Server. An CasparCG geht nur ein einziger Befehl, und den schickt der Grafik-Server selbst:

```
PLAY 1-10 [HTML] "http://127.0.0.1:8797/renderer?quelle=casparcg"
```

```
Laptop (Browser, Stream Deck/Companion) ──Netz──► oGraf-Rechner :8797  Grafik-Server
                                                        │
                        CasparCG Kanal 1 ◄──────────────┘ /renderer  ──► SDI Fill + SDI Key ──► Kayenne
```

## Anschlüsse

| Anschluss | CasparCG | Signal |
|---|---|---|
| SDI 1 | Gerät 1 | Fill |
| SDI 2 | Gerät 2 | Key |
| REF   | – | Studio-Referenz (Black Burst oder Tri-Level) – **unbedingt anschliessen** |

### Desktop Video Setup (einmalig)
1. Blackmagic **Desktop Video** installieren.
2. *Desktop Video Setup* öffnen → Karte → Profil mit getrennten Ausgängen wählen, sodass Fill und Key
   zwei eigene Geräte sind. Danach den Rechner neu starten.
3. Bei beiden Geräten als Ausgang 1080i50 einstellen und den Referenzeingang aktivieren.

Die Gerätenummern in `casparcg.config` (`device` = Fill, `key-device` = Key) folgen der Reihenfolge, die
Desktop Video meldet; beim ersten Start steht sie im CasparCG-Protokoll. **Beim ersten Test prüfen:**
eine Bauchbinde einblenden und beide Leitungen ansehen – Key = weisse Fläche auf Schwarz,
Fill = die farbige Grafik. Sind sie vertauscht, in der Konfiguration `device` und `key-device` tauschen.

## Einstellungen am Kayenne

| Was | Einstellung | Warum |
|---|---|---|
| Format | 1080i50 (EBU 1080i/25) | muss dem CasparCG-Kanal entsprechen (`1080i5000`) |
| Key-Typ | Linear Key mit separatem Key-Signal (Key/Fill-Paar) | |
| **Shaped / Unshaped** | **Shaped** (Fill ist bereits mit Alpha verrechnet, «premultiplied») | sonst dunkle oder helle Säume an halbdurchsichtigen Kanten |
| Clip / Gain | Standard (kein Zusatz-Clip) | sonst werden weiche Kanten hart |

Prüfen lässt sich das gut am Ausblenden der Bauchbinde, die über 240 ms weich wegblendet:
Saum dunkel → auf «Shaped» stellen; Grafik zu blass → «Unshaped» war richtig. Der Begriff heisst je nach
Software-Stand auch «Premultiplied» oder «Additive».

## Wenn etwas hängt

- Im Controller oben rechts **CasparCG neu laden** (oder eine Stream-Deck-Taste auf
  `http://<rechner>:8797/sd/caspar/neu`): lädt die Renderer-Seite in CasparCG neu. Was auf Sendung war,
  erscheint danach wieder – der Grafik-Server merkt sich den Stand und stellt ihn her.
- Stürzt CasparCG ab und wird neu gestartet, verbindet sich der Grafik-Server von selbst wieder und lädt
  die Seite erneut.
- Die Lampe im Controller zeigt beides getrennt: Verbindung zu CasparCG und ob die Renderer-Seite
  dort wirklich verbunden ist.
