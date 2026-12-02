#!/usr/bin/env python3
"""
Erzeugt «ecoTalk.companionconfig» für Bitfocus Companion.

Warum ein Skript und nicht eine Datei von Hand: die Datei ist über 1000 Zeilen JSON,
fast alles davon 24-mal dasselbe. So lässt sich ausserdem die Adresse des Grafik-Rechners
in einem Durchgang ändern:

    python3 erzeuge_config.py --host 192.168.1.50

Geschrieben wird Exportversion 6 (das Format von Companion 3). Companion 4 und 5 lesen das
und rechnen es beim Import auf ihr eigenes Format hoch – geprüft gegen die Aufwärtsschritte
in Companion 5.1.3. Der Vorteil: dieselbe Datei läuft auch auf älteren Installationen.

Was dabei herauskommt:

  Verbindung  «ecotalk», Modul generic-http, Basis-URL http://<host>:<port>
  Seite 1     Reihen 1–3 die 24 Listenplätze, Reihe 4 die Befehle – wie die Tastenfläche
              in der Web-App, damit beide Bedienungen gleich aussehen
  Auslöser    liest einmal pro Sekunde die Beschriftungen und den Sendestatus nach
  Variablen   et_slot1 … et_slot24, et_status, et_onair
"""
import argparse
import json
import random
import string

ZEICHEN = string.ascii_letters + string.digits + "_-"


def kennung(n=21):
    """Companion benutzt nanoid-Kennungen; der genaue Zeichenvorrat ist egal, nur eindeutig muss es sein."""
    return "".join(random.choice(ZEICHEN) for _ in range(n))


# --- Farben (Companion rechnet in 0xRRGGBB als Zahl) ------------------------
def farbe(hexwert):
    return int(hexwert.lstrip("#"), 16)


WEISS = farbe("#ffffff")
SCHWARZ = farbe("#000000")
GRAU = farbe("#1e1e1e")
ROT = farbe("#70061a")        # dasselbe Rot wie die Grafiken
ROT_HELL = farbe("#c1121f")
GRUEN = farbe("#1b5e20")
BLAU = farbe("#0d3b66")
GELB = farbe("#7a5c00")

SLOTS = 24
SPALTEN = 8


class Bau:
    def __init__(self, host, port, modulversion):
        self.verbindung = kennung()
        self.host, self.port = host, port
        self.modulversion = modulversion
        self.variablen = {}
        self._sortierung = 0

    # ---------- Bausteine ----------
    def variable(self, name, beschreibung):
        self.variablen[name] = {
            "description": beschreibung,
            "defaultValue": "",
            "persistCurrentValue": False,
            "sortOrder": len(self.variablen),
        }
        return f"$(internal:custom_{name})"

    def hole(self, pfad, in_variable=None):
        """Eine HTTP-GET-Aktion auf den Grafik-Server."""
        return {
            "id": kennung(),
            "instance": self.verbindung,
            "action": "get",
            "options": {
                "url": pfad,
                "header": "",
                "jsonResultDataVariable": in_variable or "",
                "result_stringify": True,
                "statusCodeVariable": "",
            },
            "delay": 0,
            "disabled": False,
        }

    def taste(self, text, aktionen, bgcolor=GRAU, color=WEISS, size="auto", rueckmeldungen=None):
        return {
            "type": "button",
            "style": {
                "text": text,
                "size": size,
                "alignment": "center:center",
                "pngalignment": "center:center",
                "color": color,
                "bgcolor": bgcolor,
                "show_topbar": "default",
                "png64": None,
            },
            "options": {"relativeDelay": False, "stepAutoProgress": True, "rotaryActions": False},
            "feedbacks": rueckmeldungen or [],
            "steps": {
                "0": {
                    "action_sets": {"down": aktionen, "up": [], "rotate_left": [], "rotate_right": []},
                    "options": {"runWhileHeld": []},
                }
            },
        }

    def wenn_variable(self, name, wert, bgcolor, color=WEISS):
        """Interne Rückmeldung «Variable: Check value» – färbt die Taste, wenn der Wert passt."""
        return {
            "id": kennung(),
            "type": "variable_value",
            "instance_id": "internal",
            "options": {"variable": f"internal:custom_{name}", "op": "eq", "value": wert},
            "style": {"bgcolor": bgcolor, "color": color},
            "isInverted": False,
            "disabled": False,
        }

    # ---------- Seite ----------
    def seite(self):
        reihen = {}
        onair = self.wenn_variable("et_onair", "ON AIR", ROT_HELL)

        # Reihen 1–3: die 24 Listenplätze
        for i in range(SLOTS):
            name = f"et_slot{i + 1}"
            text = self.variable(name, f"Beschriftung von Platz {i + 1}")
            reihe, spalte = divmod(i, SPALTEN)
            reihen.setdefault(str(reihe), {})[str(spalte)] = self.taste(
                text, [self.hole(f"/sd/slot/{i + 1}")], bgcolor=GRAU, size="14"
            )

        status = self.variable("et_status", "ON AIR / bereit und der Name dazu")
        self.variable("et_onair", "nur «ON AIR» oder «bereit», für die Tastenfarbe")

        # Reihe 4: die Befehle
        befehle = [
            ("SEITE\n▶", "/sd/seite/vor", BLAU, None),
            ("▲\nVORH.", "/sd/vorherige", GRAU, None),
            ("▼\nNÄCHST.", "/sd/naechste", GRAU, None),
            ("EIN\n+ ▼", "/sd/ein-weiter", GRUEN, None),
            (f"EIN\n{status}", "/sd/ein", GRUEN, onair),
            ("AUS", "/sd/aus", SCHWARZ, None),
            ("AUTO\nAUS", "/sd/auto/zyklus", GELB, None),
            ("CASPAR\nNEU", "/sd/caspar/neu", ROT, None),
        ]
        for spalte, (text, pfad, bg, rm) in enumerate(befehle):
            reihen.setdefault("3", {})[str(spalte)] = self.taste(
                text, [self.hole(pfad)], bgcolor=bg,
                size="14", rueckmeldungen=[rm] if rm else None
            )

        return {
            "id": kennung(),
            "name": "ecoTalk",
            "controls": reihen,
            "gridSize": {"minColumn": 0, "maxColumn": SPALTEN - 1, "minRow": 0, "maxRow": 3},
        }

    # ---------- Auslöser ----------
    def ausloeser(self):
        """Holt einmal pro Sekunde die Beschriftungen nach. Läuft der Server nicht,
        bleiben die Tasten leer – Companion stürzt davon nicht ab."""
        aktionen = [self.hole(f"/sd/slottext/{i + 1}", f"et_slot{i + 1}") for i in range(SLOTS)]
        aktionen.append(self.hole("/sd/status?format=text", "et_status"))
        aktionen.append(self.hole("/sd/onair", "et_onair"))
        return {
            "type": "trigger",
            "options": {
                "name": "ecoTalk – Beschriftungen nachlesen",
                "enabled": True,
                "sortOrder": 0,
                "relativeDelay": False,
            },
            "action_sets": {"0": aktionen},
            "condition": [],
            "events": [{"id": kennung(), "type": "interval", "enabled": True, "options": {"seconds": 1}}],
        }

    # ---------- Ganze Datei ----------
    def bauen(self):
        seite = self.seite()           # füllt nebenbei self.variablen
        ausloeser = self.ausloeser()
        return {
            "version": 6,
            "type": "full",
            "companionBuild": None,
            "instances": {
                self.verbindung: {
                    "label": "ecotalk",
                    "config": {
                        "prefix": f"http://{self.host}:{self.port}",
                        "rejectUnauthorized": True,
                        "insecureHTTPParser": False,
                        "proxyAddress": "",
                    },
                    "isFirstInit": False,
                    "lastUpgradeIndex": -1,
                    # «instance_type» ist der alte Name, «moduleId» der neue. Companion nimmt
                    # beim Import den einen oder den anderen – hier stehen beide, dann passt es
                    # von Companion 3 bis 5.
                    "instance_type": "generic-http",
                    "moduleId": "generic-http",
                    "moduleInstanceType": "connection",
                    "moduleVersionId": self.modulversion,
                    "updatePolicy": "stable",
                    "enabled": True,
                    "sortOrder": 0,
                }
            },
            "pages": {"1": seite},
            "triggers": {kennung(): ausloeser},
            "custom_variables": self.variablen,
        }


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--host", default="127.0.0.1", help="Adresse des Grafik-Rechners (Standard: 127.0.0.1)")
    a.add_argument("--port", type=int, default=8797)
    a.add_argument("--modulversion", default="3.1.0", help="Version des Moduls generic-http")
    a.add_argument("--ziel", default="ecoTalk.companionconfig")
    args = a.parse_args()

    random.seed(20261202)          # gleiche Eingaben, gleiche Datei – sonst rauscht jeder Lauf das Diff voll
    daten = Bau(args.host, args.port, args.modulversion).bauen()
    with open(args.ziel, "w", encoding="utf-8") as f:
        json.dump(daten, f, indent="\t", ensure_ascii=False)
        f.write("\n")
    tasten = sum(len(r) for r in daten["pages"]["1"]["controls"].values())
    print(f"{args.ziel}: {tasten} Tasten, {len(daten['custom_variables'])} Variablen, "
          f"Basis-URL http://{args.host}:{args.port}")


if __name__ == "__main__":
    main()
