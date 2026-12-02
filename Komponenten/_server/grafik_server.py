#!/usr/bin/env python3
"""
Grafik-Server ecoTalk – nur Python-Standardbibliothek.

Drei Teile auf einem Port (Standard 8797):

1. oGraf-Server (Teilmenge der EBU OGraf Server API v1) unter /ograf/v1
   GET  /ograf/v1/                                      Server-Info
   GET  /ograf/v1/graphics  |  /graphics/{graphicId}    Grafiken und Manifeste
   GET  /ograf/v1/renderers | /renderers/{id} | /renderers/{id}/target?renderTarget=...
   POST /ograf/v1/renderers/{id}/target/graphicInstance/load
   POST /ograf/v1/renderers/{id}/target/graphicInstance/playAction | stopAction | updateAction
   POST /ograf/v1/renderers/{id}/target/graphicInstance/customActions/{customActionId}
   PUT  /ograf/v1/renderers/{id}/target/graphicInstance/clear
   RenderTarget: {"layer": <Zahl>}

2. Renderer-Seite:  /renderer
   Holt Befehle per Server-Sent Events und ruft die oGraf-Methoden der Grafiken auf.
   Gespielt wird sie vom HTML-Producer in CasparCG (Ausgabe Key/Fill über DeckLink an den Kayenne),
   zum Prüfen geht sie auch in jedem Browser und als OBS-Browserquelle.

3. Controller für die Bauchbinden:  /controller  (Web-App)  und  /sd/...  (Stream Deck)
   Beide sprechen dieselben Befehle und gehen über die oGraf-Server-API.

Start:
    python3 grafik_server.py --casparcg 127.0.0.1:5250
"""
import argparse
import datetime
import json
import os
import queue
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HIER = os.path.dirname(os.path.abspath(__file__))
ARGS = None
API_PREFIX = "/ograf/v1"
RENDERER_ID = "haupt"
RENDERER_NAME = "Renderer Hauptausgang (CasparCG HTML-Producer, /renderer)"
ANTWORT_TIMEOUT = 8     # s, bis der Renderer auf einen Befehl geantwortet haben muss
SSE_PING = 3            # s zwischen Lebenszeichen an die Renderer-Seite. Erst daran merkt der Server,
                        # dass eine Seite weg ist – kurz halten, sonst hängt nach einem Absturz von
                        # CasparCG der nächste Befehl bis zum Ping.
SLOTS = 24          # Stream Deck XL: Reihen 1–3 = 24 Einträge je Seite, Reihe 4 die Befehle

# Welcher Listeneintrag welche Grafik lädt. Alle teilen sich denselben Layer –
# es ist immer nur eine davon auf Sendung.
GRAFIKEN = {
    "angebot": "io.github.thommitechnik2.ecotalk.angebot",
    "name": "io.github.thommitechnik2.ecotalk.bauchbinde",
    "gast": "io.github.thommitechnik2.ecotalk.bauchbinde",
    "abspann": "io.github.thommitechnik2.ecotalk.abspann",
}

# «name» und «gast» sind dieselbe Grafik: ohne Funktion bleibt die helle Fläche weg.
# Zwei Typen bleiben es trotzdem, damit im Controller und auf dem Stream Deck zwei
# Knöpfe stehen und während der Sendung niemand erst ein Feld leeren muss.
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni",
          "Juli", "August", "September", "Oktober", "November", "Dezember"]


def heute():
    t = time.localtime()
    return f"{t.tm_mday}. {MONATE[t.tm_mon - 1]} {t.tm_year}"


def datum_formatieren(text):
    """Sendedatum zu «30. November 2026».

    Leer           -> heutiges Datum des Rechners, auf dem der Server läuft
    30.11. 30.11   -> Tag und Monat, Jahr = laufendes Jahr
    30.11.2027     -> mit Jahr, zweistellig (27) wird zu 2027
    2027-11-30     -> ISO
    Alles andere   -> unverändert, damit auch «Winter 2027» stehen bleiben kann
    """
    text = (text or "").strip()
    if not text:
        return heute()
    jetzt = time.localtime()
    zahlen = text.replace("-", ".").replace("/", ".").strip(".").split(".")
    zahlen = [z.strip() for z in zahlen if z.strip()]
    if not all(z.isdigit() for z in zahlen) or not 2 <= len(zahlen) <= 3:
        return text                       # kein Datum, das wir kennen
    if len(zahlen[0]) == 4:               # ISO: 2027.11.30
        jahr, monat, tag = (int(z) for z in zahlen)
    else:
        tag, monat = int(zahlen[0]), int(zahlen[1])
        jahr = jetzt.tm_year if len(zahlen) == 2 else int(zahlen[2])
        if jahr < 100:                    # 27 -> 2027
            jahr += 2000
    try:
        datetime.date(jahr, monat, tag)   # 31.2. gibt es nicht
    except ValueError:
        return text
    return f"{tag}. {MONATE[monat - 1]} {jahr}"


# =============================================================================
# 1. oGraf-Server
# =============================================================================
class ServerFehler(Exception):
    def __init__(self, code, meldung):
        super().__init__(meldung)
        self.code, self.meldung = code, meldung


class Renderer:
    """Verbindung zu den Renderer-Seiten (per SSE). Befehle gehen raus, Antworten kommen per POST zurück."""

    def __init__(self):
        self.verbindungen = {}         # verbindung_id -> queue.Queue
        self.quellen = {}              # verbindung_id -> «casparcg», «obs», «vorschau» … (aus ?quelle= der Seite)
        self.antworten = {}            # befehl_id -> (Event, [Antwort], [Anzahl «unbekannt»], Anzahl Empfänger)
        self.instanzen = {}            # instance_id -> {"graphicId", "layer"}
        # Was gerade pro Layer geladen und sichtbar ist. Damit bekommt eine Seite, die später verbindet
        # oder neu lädt (CasparCG-Neustart, Browser neu laden), sofort den aktuellen Stand.
        self.stand = {}                # layer -> {"load": befehl, "schritt": int | None}
        self.lock = threading.Lock()

    def wiederherstellen_befehle(self):
        with self.lock:
            return [{"typ": "wiederherstellen", "id": uuid.uuid4().hex, "layer": layer,
                     "load": dict(st["load"]), "schritt": st["schritt"]}
                    for layer, st in sorted(self.stand.items())]

    def verbunden(self):
        return bool(self.verbindungen)

    def verbunden_mit(self, quelle):
        with self.lock:
            return any(q == quelle for q in self.quellen.values())

    def senden(self, befehl):
        if not self.verbindungen:
            raise ServerFehler(503, "Kein Renderer verbunden (CasparCG läuft nicht oder /renderer ist nicht offen)")
        befehl["id"] = uuid.uuid4().hex
        ev, ablage = threading.Event(), []
        with self.lock:
            self.antworten[befehl["id"]] = (ev, ablage, [0], len(self.verbindungen))
            for q in self.verbindungen.values():
                q.put(befehl)
        if not ev.wait(ANTWORT_TIMEOUT):
            with self.lock:
                self.antworten.pop(befehl["id"], None)
            raise ServerFehler(504, "Renderer antwortet nicht")
        with self.lock:
            self.antworten.pop(befehl["id"], None)
        if ablage[0].get("fehler") == "GraphicInstance in keinem Renderer vorhanden":
            raise ServerFehler(404, ablage[0]["fehler"])
        return ablage[0]

    def antwort(self, befehl_id, daten):
        with self.lock:
            eintrag = self.antworten.get(befehl_id)
        if not eintrag:
            return
        ev, ablage, unbekannt, empfaenger = eintrag
        if daten.get("unbekannt"):
            # Diese Seite kennt die Instanz nicht. Fehler erst, wenn keine Seite sie kennt.
            unbekannt[0] += 1
            if unbekannt[0] >= empfaenger and not ablage:
                ablage.append({"fehler": "GraphicInstance in keinem Renderer vorhanden"})
                ev.set()
            return
        if not ablage:   # mehrere Seiten (z. B. CasparCG und Vorschau): die erste gültige Antwort zählt
            ablage.append(daten)
            ev.set()


RENDERER = Renderer()


class GrafikHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        # Browser lädt neu oder schliesst die Verbindung: normal, kein Fehler
        art = sys.exc_info()[0]
        if art and issubclass(art, (ConnectionResetError, BrokenPipeError, ConnectionAbortedError)):
            return
        super().handle_error(request, client_address)


def grafiken():
    """Alle *.ograf.json unter dem Komponenten-Ordner (eine Ebene tief)."""
    out = {}
    basis = ARGS.komponenten
    for name in sorted(os.listdir(basis)):
        ordner = os.path.join(basis, name)
        if not os.path.isdir(ordner) or name.startswith(("_", ".")):
            continue
        for f in os.listdir(ordner):
            # «._name» sind macOS-Begleitdateien, keine Manifeste
            if f.endswith(".ograf.json") and not f.startswith("."):
                try:
                    with open(os.path.join(ordner, f), encoding="utf-8") as fh:
                        m = json.load(fh)
                    out[m["id"]] = {"manifest": m, "ordner": name, "datei": f}
                except (OSError, ValueError, KeyError) as e:
                    print(f"Manifest {name}/{f} ungültig: {e}", file=sys.stderr)
    return out


def render_target(wert):
    if isinstance(wert, str):
        wert = json.loads(wert)
    if not isinstance(wert, dict) or not isinstance(wert.get("layer"), int):
        raise ServerFehler(404, 'RenderTarget unbekannt: erwartet {"layer": <Zahl>}')
    return wert


def ograf_api(methode, pfad, query, body):
    """Gibt (status, json) zurück."""
    teile = [urllib.parse.unquote(t) for t in pfad.strip("/").split("/") if t]
    if methode == "GET" and not teile:
        return 200, {"name": "Grafik-Server ecoTalk", "description": "Teilmenge der OGraf Server API v1",
                     "author": {"name": "ecoTalk"}}
    if teile[:1] == ["graphics"]:
        g = grafiken()
        if methode == "GET" and len(teile) == 1:
            return 200, {"graphics": [{"id": k, "version": v["manifest"].get("version"),
                                       "name": v["manifest"].get("name"),
                                       "description": v["manifest"].get("description")} for k, v in g.items()]}
        if methode == "GET" and len(teile) == 2:
            if teile[1] not in g:
                raise ServerFehler(404, f"Grafik {teile[1]} nicht gefunden")
            return 200, {"graphic": {"id": teile[1]}, "manifest": g[teile[1]]["manifest"]}
        raise ServerFehler(405, "Nicht unterstützt")
    if teile[:1] == ["renderers"]:
        if methode == "GET" and len(teile) == 1:
            return 200, {"renderers": [{"id": RENDERER_ID, "name": RENDERER_NAME}]}
        if len(teile) < 2 or teile[1] != RENDERER_ID:
            raise ServerFehler(404, "Renderer nicht gefunden")
        info = {"id": RENDERER_ID, "name": RENDERER_NAME, "description": RENDERER_NAME,
                "status": {"connected": RENDERER.verbunden()},
                "renderTargetSchema": {"type": "object",
                                       "properties": {"layer": {"type": "integer", "minimum": 0, "maximum": 9}},
                                       "required": ["layer"]}}
        if methode == "GET" and len(teile) == 2:
            return 200, {"renderer": info}
        if methode == "GET" and teile[2:] == ["target"]:
            rt = render_target(query.get("renderTarget"))
            inst = [{"graphicInstanceId": i, "graphic": {"id": v["graphicId"]}}
                    for i, v in RENDERER.instanzen.items() if v["layer"] == rt["layer"]]
            return 200, {"renderTarget": rt, "name": f"Layer {rt['layer']}", "graphicInstances": inst}
        if teile[2:4] == ["target", "graphicInstance"]:
            aktion = teile[4] if len(teile) > 4 else None
            rt = render_target(body.get("renderTarget"))
            if aktion == "load" and methode == "POST":
                g = grafiken()
                gid = body.get("graphicId")
                if gid not in g:
                    raise ServerFehler(404, f"Grafik {gid} nicht gefunden")
                params = body.get("params") or {}
                if "data" not in params:
                    raise ServerFehler(400, "params.data fehlt")
                iid = f"{gid}-{uuid.uuid4().hex[:8]}"
                main = f"/grafiken/{urllib.parse.quote(g[gid]['ordner'])}/{g[gid]['manifest']['main']}"
                befehl = {"typ": "load", "layer": rt["layer"], "graphicId": gid, "instanceId": iid, "main": main,
                          "version": g[gid]["manifest"].get("version", ""), "data": params["data"]}
                a = RENDERER.senden(dict(befehl))
                if a.get("fehler"):
                    raise ServerFehler(550, a["fehler"])
                # Eine Grafik pro Layer: alte Instanzen dieses Layers hat die Renderer-Seite entfernt
                for i in [i for i, v in RENDERER.instanzen.items() if v["layer"] == rt["layer"]]:
                    RENDERER.instanzen.pop(i, None)
                RENDERER.instanzen[iid] = {"graphicId": gid, "layer": rt["layer"]}
                with RENDERER.lock:
                    RENDERER.stand[rt["layer"]] = {"load": befehl, "schritt": None}
                return 200, {"graphicInstanceId": iid, **(a.get("ergebnis") or {"statusCode": 200})}
            if aktion == "clear" and methode == "PUT":
                # Ohne Renderer ist nichts zu sehen: Wegnehmen gelingt dann auch ohne ihn. Wichtig ist, dass
                # der gemerkte Stand verschwindet, sonst käme die Grafik beim nächsten Verbinden zurück.
                a = RENDERER.senden({"typ": "clear", "layer": rt["layer"]}) if RENDERER.verbunden() else {}
                for i in [i for i, v in RENDERER.instanzen.items() if v["layer"] == rt["layer"]]:
                    RENDERER.instanzen.pop(i, None)
                with RENDERER.lock:
                    RENDERER.stand.pop(rt["layer"], None)
                return 200, {"graphicInstances": a.get("entfernt", [])}
            methoden = {"playAction": "playAction", "stopAction": "stopAction", "updateAction": "updateAction"}
            if methode == "POST" and (aktion in methoden or aktion == "customActions"):
                iid = body.get("graphicInstanceId")
                if iid not in RENDERER.instanzen or RENDERER.instanzen[iid]["layer"] != rt["layer"]:
                    raise ServerFehler(404, "GraphicInstance nicht gefunden")
                if aktion == "customActions":
                    params = {"id": teile[5], "payload": body.get("payload"),
                              "skipAnimation": body.get("skipAnimation", False)}
                    m = "customAction"
                else:
                    params, m = body.get("params") or {}, methoden[aktion]
                if m == "stopAction" and not RENDERER.verbunden():
                    # Ausblenden gelingt auch ohne Renderer (siehe clear): den gemerkten Stand auf «nicht
                    # sichtbar» setzen, damit die Grafik beim nächsten Verbinden nicht wieder auftaucht.
                    with RENDERER.lock:
                        st = RENDERER.stand.get(rt["layer"])
                        if st and st["load"]["instanceId"] == iid:
                            st["schritt"] = None
                    return 200, {"graphicInstanceId": iid, "statusCode": 200,
                                 "statusMessage": "Kein Renderer verbunden, Stand zurückgesetzt"}
                a = RENDERER.senden({"typ": "aktion", "instanceId": iid, "methode": m, "params": params})
                if a.get("fehler"):
                    raise ServerFehler(550, a["fehler"])
                erg = a.get("ergebnis") or {"statusCode": 200}
                with RENDERER.lock:
                    st = RENDERER.stand.get(rt["layer"])
                    if st and st["load"]["instanceId"] == iid:
                        if m == "playAction":
                            st["schritt"] = erg.get("currentStep")
                        elif m == "stopAction":
                            st["schritt"] = None
                        elif m == "updateAction" and "data" in params:
                            st["load"]["data"] = params["data"]
                return 200, {"graphicInstanceId": iid, **erg}
    raise ServerFehler(404, "Unbekannter Pfad")


# =============================================================================
# 2. Controller Bauchbinden
# =============================================================================
class BauchbindenController:
    """Gästeliste aus einer Datei, Auswahl, Ein/Aus, Auto-Aus. Spricht nur die oGraf-Server-API."""

    def __init__(self):
        self.layer = ARGS.layer
        self.lock = threading.RLock()
        self.kategorie = ""          # Filter
        self.liste = []
        self.kategorien = []
        self.index = None            # ausgewählter Eintrag (Cue)
        self.frei = None             # Freitext-Eintrag
        self.seite = 0               # Stream-Deck-Seite
        self.instanz = None
        self.auf_sendung = False
        self.eintrag_auf_sendung = None
        self.auto_aus = 0            # Sekunden, 0 = aus
        self.ein_seit = None
        self.meldung = ""
        self.datei_stand = None      # (mtime, size): nur neu einlesen, wenn sich die Datei geändert hat

    # ---------- oGraf-Server-API ----------
    def _api(self, methode, pfad, body=None):
        url = ARGS.ograf_api.rstrip("/") + pfad
        req = urllib.request.Request(url, method=methode,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=ANTWORT_TIMEOUT + 5) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                detail = json.loads(e.read()).get("title") or ""
            except Exception:
                detail = ""
            raise ServerFehler(e.code, f"oGraf-Server: {detail or e.reason}") from None
        except urllib.error.URLError as e:
            raise ServerFehler(502, f"oGraf-Server nicht erreichbar: {e.reason}") from None

    def _ziel(self):
        return {"layer": self.layer}

    def _pfad(self, aktion):
        return f"/renderers/{RENDERER_ID}/target/graphicInstance/{aktion}"

    # ---------- Liste ----------
    def liste_laden(self, erzwingen=False):
        """Gäste aus der JSON-Datei. Wird regelmässig geprüft, damit Änderungen auch während der Sendung greifen."""
        with self.lock:
            try:
                st = os.stat(ARGS.gaeste)
            except OSError:
                self.liste, self.kategorien, self.index = [], [], None
                self.meldung = f"Gästeliste nicht gefunden: {ARGS.gaeste}"
                return self.zustand()
            stand = (st.st_mtime, st.st_size)
            if stand == self.datei_stand and not erzwingen:
                return self.zustand()
            try:
                with open(ARGS.gaeste, encoding="utf-8") as f:
                    roh = json.load(f)
            except (OSError, ValueError) as e:
                self.meldung = f"Gästeliste unlesbar: {e}"
                return self.zustand()
            self.datei_stand = stand
            eintraege = roh.get("gaeste", roh) if isinstance(roh, dict) else roh
            alle = []
            for i, r in enumerate(eintraege):
                zeile1 = (r.get("zeile1") or "").strip()
                typ = (r.get("typ") or "gast").strip()
                if not zeile1 or typ not in GRAFIKEN:
                    continue
                alle.append({"id": r.get("id") or f"g{i}", "zeile1": zeile1,
                             "zeile2": (r.get("zeile2") or "").strip(),
                             "typ": typ, "daten": r.get("daten") or {},
                             "kategorie": (r.get("kategorie") or "").strip()})
            self.kategorien = sorted({e["kategorie"] for e in alle if e["kategorie"]})
            liste = [e for e in alle if not self.kategorie or e["kategorie"] == self.kategorie]
            alt_id = self.liste[self.index]["id"] if self.index is not None and self.index < len(self.liste) else None
            self.liste = liste
            ids = [e["id"] for e in liste]
            self.index = ids.index(alt_id) if alt_id in ids else (0 if liste else None)
            self.seite = min(self.seite, max(0, (len(liste) - 1) // SLOTS))
            self.meldung = "" if liste else f"Keine Einträge in {os.path.basename(ARGS.gaeste)}"
        return self.zustand()

    def kategorie_setzen(self, kategorie):
        with self.lock:
            self.kategorie = kategorie or ""
            return self.liste_laden(erzwingen=True)

    # ---------- Auswahl ----------
    def aktueller_eintrag(self):
        if self.frei:
            return self.frei
        if self.index is not None and 0 <= self.index < len(self.liste):
            return self.liste[self.index]
        return None

    def waehlen(self, index, sofort_ein=False):
        with self.lock:
            if not (0 <= index < len(self.liste)):
                raise ServerFehler(404, f"Kein Eintrag an Position {index + 1}")
            self.index, self.frei = index, None
            self.seite = index // SLOTS
            if sofort_ein or self.auf_sendung:
                return self.ein()
        return self.zustand()

    def slot(self, n, sofort_ein=False):
        return self.waehlen(self.seite * SLOTS + n - 1, sofort_ein)

    def bewegen(self, delta):
        with self.lock:
            if not self.liste:
                raise ServerFehler(409, "Liste ist leer")
            i = 0 if self.index is None else self.index + delta
            self.index = max(0, min(len(self.liste) - 1, i))
            self.frei = None
            self.seite = self.index // SLOTS
        return self.zustand()

    def seite_wechseln(self, delta):
        with self.lock:
            seiten = max(1, -(-len(self.liste) // SLOTS))
            self.seite = (self.seite + delta) % seiten
        return self.zustand()

    def freitext(self, zeile1, zeile2=""):
        zeile1, zeile2 = (zeile1 or "").strip(), (zeile2 or "").strip()
        if not zeile1:
            raise ServerFehler(400, "Zeile 1 fehlt")
        with self.lock:
            self.frei = {"id": "frei", "zeile1": zeile1, "zeile2": zeile2,
                         "typ": "gast", "daten": {}, "kategorie": "Freitext"}
        return self.zustand()

    # ---------- Sendung ----------
    def _grafik(self, e):
        return GRAFIKEN[e.get("typ") or "gast"]

    def _daten(self, e):
        """Die Felder, die die jeweilige Grafik erwartet."""
        typ = e.get("typ") or "gast"
        if typ == "angebot":
            return {}                       # fester Text, keine Felder
        if typ == "name":
            return {"zeile1": e["zeile1"], "zeile2": ""}
        if typ == "abspann":
            d = {k: str(v) for k, v in (e.get("daten") or {}).items()}
            d["datum"] = datum_formatieren(d.get("datum"))
            return d
        return {"zeile1": e["zeile1"], "zeile2": e.get("zeile2") or ""}

    def ein(self):
        with self.lock:
            e = self.aktueller_eintrag()
            if not e:
                raise ServerFehler(409, "Keine Bauchbinde ausgewählt")
            if self.auf_sendung:
                gleiche_grafik = self.eintrag_auf_sendung \
                    and self._grafik(self.eintrag_auf_sendung) == self._grafik(e)
                if gleiche_grafik and self._daten(self.eintrag_auf_sendung) == self._daten(e):
                    return self.zustand()
                if gleiche_grafik:
                    # Wechsel auf Sendung: die Grafik tauscht den Text selbst
                    self._api("POST", self._pfad("updateAction"),
                              {"renderTarget": self._ziel(), "graphicInstanceId": self.instanz,
                               "params": {"data": self._daten(e)}})
                    self.eintrag_auf_sendung, self.ein_seit = dict(e), time.time()
                    return self.zustand()
                self.aus()      # andere Grafik: erst sauber ausblenden
            r = self._api("POST", self._pfad("load"),
                          {"renderTarget": self._ziel(), "graphicId": self._grafik(e),
                           "params": {"data": self._daten(e)}})
            self.instanz = r["graphicInstanceId"]
            self._api("POST", self._pfad("playAction"),
                      {"renderTarget": self._ziel(), "graphicInstanceId": self.instanz, "params": {"goto": 0}})
            self.auf_sendung, self.eintrag_auf_sendung, self.ein_seit = True, dict(e), time.time()
        return self.zustand()

    def umschalten(self):
        return self.aus() if self.auf_sendung else self.ein()

    def aus(self, sofort=False):
        with self.lock:
            if self.instanz and self.auf_sendung:
                self._api("POST", self._pfad("stopAction"),
                          {"renderTarget": self._ziel(), "graphicInstanceId": self.instanz,
                           "params": {"skipAnimation": sofort}})
            self.auf_sendung, self.eintrag_auf_sendung, self.ein_seit = False, None, None
        return self.zustand()

    def ein_und_weiter(self):
        """Ein, und die Auswahl rückt schon zum nächsten Eintrag vor (praktisch für Reihen von Gästen)."""
        with self.lock:
            z = self.ein()
            if self.frei is None and self.index is not None and self.index < len(self.liste) - 1:
                self.index += 1
                self.seite = self.index // SLOTS
                z = self.zustand()
        return z

    def auto_aus_setzen(self, sekunden):
        with self.lock:
            self.auto_aus = max(0, min(60, int(sekunden)))
        return self.zustand()

    def leeren(self):
        with self.lock:
            self._api("PUT", self._pfad("clear"), {"renderTarget": self._ziel()})
            self.instanz, self.auf_sendung, self.eintrag_auf_sendung, self.ein_seit = None, False, None, None
        return self.zustand()

    def zustand(self):
        seiten = max(1, -(-len(self.liste) // SLOTS))
        rest = None
        if self.auf_sendung and self.auto_aus and self.ein_seit:
            rest = max(0, round(self.auto_aus - (time.time() - self.ein_seit), 1))
        slots = self.liste[self.seite * SLOTS:(self.seite + 1) * SLOTS]
        return {"kategorie": self.kategorie, "kategorien": self.kategorien,
                "liste": self.liste, "index": self.index, "frei": self.frei, "auswahl": self.aktueller_eintrag(),
                "auf_sendung": self.auf_sendung, "eintrag_auf_sendung": self.eintrag_auf_sendung,
                "auto_aus": self.auto_aus, "auto_aus_rest": rest,
                "seite": self.seite, "seiten": seiten,
                "slots": [{"slot": i + 1, "position": self.seite * SLOTS + i,
                           "zeile1": e["zeile1"], "zeile2": e["zeile2"]} for i, e in enumerate(slots)],
                "meldung": self.meldung, "renderer_verbunden": RENDERER.verbunden(),
                "casparcg": CASPAR.zustand() if CASPAR else {"aktiv": False},
                "layer": self.layer}

    def zeitgeber(self):
        """Auto-Aus und Nachladen der Gästeliste, wenn sich die Datei geändert hat."""
        zuletzt = 0
        while True:
            time.sleep(0.25)
            try:
                if self.auf_sendung and self.auto_aus and self.ein_seit \
                        and time.time() - self.ein_seit >= self.auto_aus:
                    self.aus()
                if time.time() - zuletzt >= 2:
                    zuletzt = time.time()
                    self.liste_laden()
            except ServerFehler as e:
                self.meldung = e.meldung
            except Exception as e:   # der Zeitgeber darf nie sterben
                self.meldung = str(e)


BAUCHBINDEN = None


# =============================================================================
# 3. CasparCG-Wächter
# CasparCG ist hier nur der «Browser mit SDI-Ausgang»: sein HTML-Producer spielt die Renderer-Seite,
# die DeckLink gibt Key und Fill an den Kayenne. An CasparCG geht nur ein einziger Befehl –
# «PLAY <Kanal-Layer> [HTML] <Renderer-Adresse>» – beim Start, nach einem Neustart von CasparCG
# und wenn die Seite nicht (mehr) verbunden ist.
# =============================================================================
class CasparWaechter:
    PRUEF_INTERVALL = 5        # s zwischen Lebenszeichen an CasparCG
    WARTEN_AUF_SEITE = 15      # s nach PLAY, bis die Seite verbunden sein muss
    MIN_ABSTAND_NEU = 30       # s zwischen zwei automatischen Neuladungen

    def __init__(self, adresse, kanal, url_basis):
        host, _, port = adresse.partition(":")
        self.host, self.port = host or "127.0.0.1", int(port or 5250)
        self.kanal = kanal                       # «1-10» = Kanal 1, Layer 10
        self.url_basis = url_basis.rstrip("/")
        self.sock, self.puffer = None, b""
        self.lock = threading.Lock()
        self.verbunden, self.version, self.meldung = False, None, "startet …"
        self.letztes_play = 0
        self.protokoll = []

    def _log(self, text):
        print(f"CasparCG: {text}")
        self.protokoll = (self.protokoll + [f"{time.strftime('%H:%M:%S')} {text}"])[-8:]

    # ---- AMCP (Zeilenprotokoll über TCP) ----
    def _zeile(self):
        while b"\r\n" not in self.puffer:
            teil = self.sock.recv(4096)
            if not teil:
                raise ConnectionError("Verbindung von CasparCG geschlossen")
            self.puffer += teil
        zeile, self.puffer = self.puffer.split(b"\r\n", 1)
        return zeile.decode("utf-8", "replace")

    def befehl(self, text):
        """Schickt einen AMCP-Befehl, gibt (Code, Zeilen) zurück. 201 = eine Datenzeile, 200 = bis Leerzeile."""
        with self.lock:
            if not self.sock:
                raise ConnectionError("nicht verbunden")
            self.sock.sendall((text + "\r\n").encode("utf-8"))
            erste = self._zeile()
            code = int(erste[:3]) if erste[:3].isdigit() else 0
            daten = []
            if code == 201:
                daten.append(self._zeile())
            elif code == 200:
                while True:
                    z = self._zeile()
                    if z == "":
                        break
                    daten.append(z)
            return code, [erste] + daten

    def _verbinden(self):
        s = socket.create_connection((self.host, self.port), timeout=5)
        s.settimeout(10)
        self.sock, self.puffer = s, b""
        code, z = self.befehl("VERSION")
        self.version = z[1] if code == 201 and len(z) > 1 else None
        self.verbunden = True
        self._log(f"verbunden mit {self.host}:{self.port}" + (f" (Version {self.version})" if self.version else ""))

    def _trennen(self, grund):
        if self.verbunden:
            self._log(f"Verbindung weg: {grund}")
        self.verbunden = False
        try:
            if self.sock:
                self.sock.close()
        except OSError:
            pass
        self.sock = None

    def url(self):
        return f"{self.url_basis}/renderer?quelle=casparcg"

    def seite_laden(self, grund):
        code, z = self.befehl(f'PLAY {self.kanal} [HTML] "{self.url()}"')
        self.letztes_play = time.time()
        if code in (200, 201, 202):
            self._log(f"Kanal {self.kanal}: Renderer geladen ({grund})")
        else:
            self._log(f"Kanal {self.kanal}: PLAY abgelehnt – {z[0]}")
            self.meldung = f"PLAY auf {self.kanal} abgelehnt: {z[0]}"

    def schleife(self):
        while True:
            try:
                if not self.verbunden:
                    self._verbinden()
                    self.seite_laden("Start bzw. CasparCG neu gestartet")
                    self.meldung = ""
                else:
                    self.befehl("VERSION")      # Lebenszeichen; bricht ab, wenn CasparCG weg ist
                if not RENDERER.verbunden_mit("casparcg"):
                    if time.time() - self.letztes_play > max(self.WARTEN_AUF_SEITE, self.MIN_ABSTAND_NEU):
                        self.seite_laden("Seite war nicht verbunden")
                    self.meldung = "warte auf die Renderer-Seite in CasparCG …"
                else:
                    self.meldung = ""
            except (OSError, ConnectionError, ValueError) as e:
                self._trennen(e)
                self.meldung = f"CasparCG nicht erreichbar ({self.host}:{self.port})"
            time.sleep(self.PRUEF_INTERVALL)

    def zustand(self):
        return {"aktiv": True, "verbunden": self.verbunden, "version": self.version, "meldung": self.meldung,
                "adresse": f"{self.host}:{self.port}", "kanal": self.kanal, "protokoll": self.protokoll,
                "seite_verbunden": RENDERER.verbunden_mit("casparcg")}


CASPAR = None


# =============================================================================
# 4. HTTP
# =============================================================================
class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "GrafikServer/1.0"

    def log_message(self, fmt, *a):
        if ARGS.log:
            sys.stderr.write("%s %s\n" % (time.strftime("%H:%M:%S"), fmt % a))

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, PUT, POST, HEAD, OPTIONS, DELETE")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Accept")
        self.send_header("Access-Control-Max-Age", "3600")

    def _json(self, code, daten):
        body = json.dumps(daten, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self._cors()
        self.end_headers()
        self.wfile.write(body)

    def _text(self, txt):
        body = txt.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self._cors()
        self.end_headers()
        self.wfile.write(body)

    def _fehler(self, code, meldung):
        # Fehlerformat der OGraf Server API (RFC 7807)
        self._json(code, {"type": "about:blank", "title": meldung, "status": code})

    def _datei(self, pfad):
        typen = {".html": "text/html; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
                 ".js": "text/javascript; charset=utf-8", ".json": "application/json; charset=utf-8",
                 ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp",
                 ".woff2": "font/woff2", ".woff": "font/woff", ".otf": "font/otf", ".ttf": "font/ttf",
                 ".css": "text/css"}
        try:
            with open(pfad, "rb") as f:
                body = f.read()
        except OSError:
            return self._fehler(404, "Datei nicht gefunden")
        self.send_response(200)
        self.send_header("Content-Type", typen.get(os.path.splitext(pfad)[1].lower(), "application/octet-stream"))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self._cors()
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n))
        except ValueError:
            raise ServerFehler(400, "Ungültiges JSON")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        self._route("GET")

    def do_POST(self):
        self._route("POST")

    def do_PUT(self):
        self._route("PUT")

    def _route(self, methode):
        url = urllib.parse.urlsplit(self.path)
        pfad = url.path
        query = {k: v[-1] for k, v in urllib.parse.parse_qs(url.query).items()}
        try:
            # --- oGraf-Server-API ---
            if pfad == API_PREFIX or pfad.startswith(API_PREFIX + "/"):
                body = self._body() if methode in ("POST", "PUT") else {}
                code, daten = ograf_api(methode, pfad[len(API_PREFIX):], query, body)
                return self._json(code, daten)
            # --- Renderer ---
            if pfad == "/renderer" and methode == "GET":
                return self._datei(os.path.join(HIER, "renderer.html"))
            if pfad == "/renderer/ereignisse" and methode == "GET":
                return self._sse((query.get("quelle") or "")[:30])
            if pfad.startswith("/renderer/antwort/") and methode == "POST":
                RENDERER.antwort(pfad.rsplit("/", 1)[1], self._body())
                return self._json(200, {"ok": True})
            # --- Grafik-Dateien (Komponenten-Ordner) ---
            if pfad.startswith("/grafiken/") and methode == "GET":
                rel = urllib.parse.unquote(pfad[len("/grafiken/"):])
                ziel = os.path.realpath(os.path.join(ARGS.komponenten, rel))
                if not ziel.startswith(os.path.realpath(ARGS.komponenten) + os.sep):
                    return self._fehler(403, "Verboten")
                return self._datei(ziel)
            # --- Controller ---
            if pfad in ("/", "/controller") and methode == "GET":
                return self._datei(os.path.join(HIER, "controller.html"))
            if pfad == "/vorschau" and methode == "GET":
                return self._datei(os.path.join(HIER, "vorschau.html"))
            if pfad in ("/sd/caspar/neu", "/controller/api/caspar/neu"):
                if not CASPAR:
                    raise ServerFehler(409, "CasparCG ist nicht eingerichtet (--casparcg)")
                CASPAR.seite_laden("von Hand")
                return self._json(200, CASPAR.zustand())
            if pfad.startswith("/sd/") or pfad.startswith("/controller/api/"):
                rest = pfad[len("/sd/"):] if pfad.startswith("/sd/") else pfad[len("/controller/api/"):]
                body = self._body() if methode == "POST" else {}
                return self._steuerung(rest, {**query, **{k: str(v) for k, v in body.items()}})
            return self._fehler(404, "Nicht gefunden")
        except ServerFehler as e:
            return self._fehler(e.code, e.meldung)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _steuerung(self, befehl, query):
        """Dieselben Befehle für die Web-App (/controller/api/...) und das Stream Deck (/sd/...)."""
        c = BAUCHBINDEN
        t = befehl.strip("/").split("/")
        b, arg = t[0], (t[1] if len(t) > 1 else None)

        def zahl(x):
            return int(x) if x is not None and x.lstrip("-").isdigit() else None

        if b == "ein":
            z = c.ein()
        elif b == "aus":
            z = c.aus(sofort=query.get("sofort") == "1")
        elif b == "umschalten":
            z = c.umschalten()
        elif b == "ein-weiter":
            z = c.ein_und_weiter()
        elif b == "naechste":
            z = c.bewegen(1)
        elif b == "vorherige":
            z = c.bewegen(-1)
        elif b == "slottext" and zahl(arg):
            # Beschriftung einer Stream-Deck-Taste (Companion: Variable aus der HTTP-Antwort)
            i = c.seite * SLOTS + zahl(arg) - 1
            e = c.liste[i] if 0 <= i < len(c.liste) else None
            mark = "▶ " if e and c.index == i and not c.frei else ""
            return self._text(f"{mark}{e['zeile1']}" if e else "")
        elif b == "slot" and zahl(arg):
            z = c.slot(zahl(arg), sofort_ein=query.get("ein") == "1")
        elif b == "waehle" and zahl(arg) is not None:
            z = c.waehlen(zahl(arg), sofort_ein=query.get("ein") == "1")
        elif b == "seite" and arg in ("vor", "zurueck"):
            z = c.seite_wechseln(1 if arg == "vor" else -1)
        elif b == "kategorie":
            z = c.kategorie_setzen(urllib.parse.unquote(arg or query.get("kategorie", "")))
        elif b == "frei":
            z = c.freitext(query.get("zeile1"), query.get("zeile2"))
            if query.get("ein") == "1":
                z = c.ein()
        elif b == "auto" and arg == "zyklus":
            stufen = [0, 5, 8, 12]
            z = c.auto_aus_setzen(stufen[(stufen.index(c.auto_aus) + 1) % len(stufen)] if c.auto_aus in stufen else 0)
        elif b == "auto" and zahl(arg) is not None:
            z = c.auto_aus_setzen(zahl(arg))
        elif b == "liste":
            z = c.liste_laden(erzwingen=True)
        elif b == "leeren":
            z = c.leeren()
        elif b in ("status", "zustand", "onair"):
            z = c.zustand()
        else:
            raise ServerFehler(404, f"Unbekannter Befehl: {befehl}")
        if b == "onair":
            # Ein Wort, damit Companion es ohne Umweg mit «ON AIR» vergleichen kann
            return self._text("ON AIR" if z["auf_sendung"] else "bereit")
        if b == "status" and query.get("format") == "text":
            e = z["eintrag_auf_sendung"] if z["auf_sendung"] else z["auswahl"]
            return self._text(f"{'ON AIR' if z['auf_sendung'] else 'bereit'}\n{(e or {}).get('zeile1', '-')}")
        return self._json(200, z)

    def _sse(self, quelle=""):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self._cors()
        self.end_headers()
        vid, q = uuid.uuid4().hex, queue.Queue()
        with RENDERER.lock:
            RENDERER.verbindungen[vid] = q
            RENDERER.quellen[vid] = quelle
        print(f"Renderer verbunden{' (' + quelle + ')' if quelle else ''} ({len(RENDERER.verbindungen)})")
        # Aktuellen Stand nur an diese neue Seite schicken
        for b in RENDERER.wiederherstellen_befehle():
            q.put(b)
        try:
            self.wfile.write(b"retry: 1000\n\n")
            self.wfile.flush()
            while True:
                try:
                    befehl = q.get(timeout=SSE_PING)
                    self.wfile.write(f"data: {json.dumps(befehl, ensure_ascii=False)}\n\n".encode("utf-8"))
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            with RENDERER.lock:
                RENDERER.verbindungen.pop(vid, None)
                RENDERER.quellen.pop(vid, None)
            # Instanzen und Stand bleiben: verbindet die Seite neu, wird der Stand wiederhergestellt
            print(f"Renderer getrennt ({len(RENDERER.verbindungen)})")


def main():
    global ARGS, BAUCHBINDEN, CASPAR
    wurzel = os.path.dirname(os.path.dirname(HIER))
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--komponenten", default=os.path.dirname(HIER), help="Ordner mit den oGraf-Grafiken")
    a.add_argument("--gaeste", default=os.path.join(wurzel, "Daten", "gaeste.json"), help="Gästeliste (JSON)")
    a.add_argument("--host", default="127.0.0.1", help="0.0.0.0 = im Netz erreichbar (Stream Deck auf anderem Rechner)")
    a.add_argument("--port", type=int, default=8797)
    a.add_argument("--layer", type=int, default=1, help="Layer der Bauchbinde im Renderer")
    a.add_argument("--casparcg", default="", help="CasparCG (AMCP) host:port, z. B. 127.0.0.1:5250 – leer = ohne CasparCG")
    a.add_argument("--caspar-kanal", default="1-10", help="CasparCG Kanal-Layer für den Hauptausgang")
    a.add_argument("--caspar-url", default="", help="Adresse, unter der CasparCG diesen Server erreicht")
    a.add_argument("--ograf-api", default=None, help="oGraf-Server-API für den Controller (Standard: dieser Server)")
    a.add_argument("--log", action="store_true")
    ARGS = a.parse_args()
    ARGS.komponenten = os.path.abspath(ARGS.komponenten)
    ARGS.gaeste = os.path.abspath(ARGS.gaeste)
    if ARGS.ograf_api is None:
        ARGS.ograf_api = f"http://127.0.0.1:{ARGS.port}{API_PREFIX}"

    BAUCHBINDEN = BauchbindenController()
    try:
        BAUCHBINDEN.liste_laden()
    except ServerFehler as e:
        BAUCHBINDEN.meldung = e.meldung
    threading.Thread(target=BAUCHBINDEN.zeitgeber, daemon=True).start()

    if ARGS.casparcg:
        CASPAR = CasparWaechter(ARGS.casparcg, ARGS.caspar_kanal,
                                ARGS.caspar_url or f"http://127.0.0.1:{ARGS.port}")
        threading.Thread(target=CASPAR.schleife, daemon=True).start()

    srv = GrafikHTTPServer((ARGS.host, ARGS.port), Handler)
    basis = f"http://{'127.0.0.1' if ARGS.host in ('0.0.0.0', '') else ARGS.host}:{ARGS.port}"
    print("Grafik-Server ecoTalk")
    print(f"  Controller (Web-App):      {basis}/")
    print(f"  Renderer (CasparCG/OBS):   {basis}/renderer")
    print(f"  Vorschau der Grafik:       {basis}/vorschau")
    print(f"  oGraf-Server-API:          {basis}{API_PREFIX}/")
    print(f"  Stream Deck:               {basis}/sd/ein  /sd/aus  /sd/slot/1 …")
    print(f"  Gästeliste:                {ARGS.gaeste}")
    print(f"  Grafiken: {', '.join(grafiken()) or '(keine gefunden)'}")
    if CASPAR:
        print(f"  CasparCG:                  {CASPAR.host}:{CASPAR.port}, Kanal {CASPAR.kanal}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nBeendet.")


if __name__ == "__main__":
    main()
