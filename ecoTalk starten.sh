#!/bin/bash
# =============================================================================
#  ecoTalk – starten
#
#  Startet den Grafik-Server und, wenn installiert, CasparCG für die SDI-Ausgabe.
#  Stürzt ein Teil ab, startet er von selbst neu. Beenden: Ctrl+C in diesem Fenster.
#
#  Linux: Doppelklick im Dateimanager → «Ausführen», oder  ./"ecoTalk starten.sh"
#  macOS: «ecoTalk starten.command» doppelklicken (CasparCG gibt es dort nicht,
#         zum Prüfen läuft die Grafik im Browser).
#  Einmalig ausführbar machen:  chmod +x "ecoTalk starten.sh"
# =============================================================================

# ---- Einstellungen ----------------------------------------------------------
PORT=8797
# Bedienung vom Laptop aus (Browser, Stream Deck): 0.0.0.0 = im Netz erreichbar, 127.0.0.1 = nur hier
HOST="0.0.0.0"
# CasparCG (SDI über DeckLink): auto = starten, wenn installiert · aus = nie
CASPARCG="auto"
CASPAR_PORT=5250
CASPAR_KANAL="1-10"
# -----------------------------------------------------------------------------

# Per Doppelklick gestartet (kein Terminal)? Dann in einem Terminalfenster neu öffnen.
if [ ! -t 1 ] && [ -n "$DISPLAY$WAYLAND_DISPLAY" ] && [ -z "$ET_IM_TERMINAL" ]; then
  export ET_IM_TERMINAL=1
  for t in x-terminal-emulator gnome-terminal xfce4-terminal mate-terminal konsole xterm; do
    if command -v "$t" >/dev/null 2>&1; then
      case "$t" in
        gnome-terminal) exec gnome-terminal -- bash "$0" "$@" ;;
        *)              exec "$t" -e bash "$0" "$@" ;;
      esac
    fi
  done
fi

cd "$(dirname "$(readlink -f "$0" 2>/dev/null || echo "$0")")" || exit 1
PROJEKT="$(pwd)"
SERVER_ORDNER="$PROJEKT/Komponenten/_server"
LOGS="${XDG_STATE_HOME:-$HOME/.local/state}/ecoTalk"
mkdir -p "$LOGS"

ROT=$'\033[31m'; GRUEN=$'\033[32m'; GELB=$'\033[33m'; FETT=$'\033[1m'; NORMAL=$'\033[0m'
ok()     { echo "  ${GRUEN}✔${NORMAL} $*"; }
warn()   { echo "  ${GELB}!${NORMAL} $*"; }
fehler() { echo "  ${ROT}✘ $*${NORMAL}"; }
abbruch() { fehler "$*"; echo; read -r -p "Enter drücken zum Schliessen … " _; exit 1; }
port_belegt() { (command -v ss >/dev/null && ss -ltn 2>/dev/null | grep -q ":$1 ") \
             || (command -v lsof >/dev/null && lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1); }

echo "${FETT}ecoTalk${NORMAL}"
command -v python3 >/dev/null 2>&1 || abbruch "python3 fehlt."

# ---- Schriften in die Grafiken verteilen ------------------------------------
python3 "$PROJEKT/Komponenten/_gemeinsam/verteilen.py" --still || warn "Schriften konnten nicht verteilt werden"

# ---- CasparCG ---------------------------------------------------------------
CASPAR_BIN=""
if [ "$CASPARCG" != "aus" ]; then
  for b in casparcg-server-2.6 casparcg-server-2.5 casparcg-server-2.4 casparcg-server casparcg; do
    command -v "$b" >/dev/null 2>&1 && { CASPAR_BIN=$(command -v "$b"); break; }
  done
  if [ -n "$CASPAR_BIN" ]; then
    CASPAR_ORDNER="$LOGS/casparcg"
    mkdir -p "$CASPAR_ORDNER"/{media,log,data,template}
    cp "$SERVER_ORDNER/casparcg/casparcg.config" "$CASPAR_ORDNER/casparcg.config" \
      || abbruch "casparcg.config fehlt in Komponenten/_server/casparcg"
    ok "CasparCG gefunden ($CASPAR_BIN)"
  else
    warn "CasparCG nicht installiert – keine SDI-Ausgabe. Die Grafik läuft trotzdem: Renderer-Seite im Browser."
  fi
fi

for p in $PORT $([ -n "$CASPAR_BIN" ] && echo $CASPAR_PORT); do
  port_belegt $p && abbruch "Port $p ist belegt (anzeigen mit: ss -ltnp | grep $p)"
done

# ---- Starten und am Leben halten --------------------------------------------
PIDS=()
beenden() {
  echo; echo "Beende …"
  for pid in "${PIDS[@]}"; do kill "$pid" 2>/dev/null; done
  wait 2>/dev/null
  exit 0
}
trap beenden INT TERM

am_leben() {   # am_leben <Name> <Logdatei> <Befehl …>
  local name="$1" log="$2"; shift 2
  ( while true; do "$@" >>"$log" 2>&1; echo "[$(date +%H:%M:%S)] $name beendet, starte neu …" >>"$log"; sleep 2; done ) &
  PIDS+=($!)
}

if [ -n "$CASPAR_BIN" ]; then
  am_leben "CasparCG" "$LOGS/casparcg.log" bash -c "cd '$CASPAR_ORDNER' && exec '$CASPAR_BIN'"
  ok "CasparCG läuft (Protokoll: $LOGS/casparcg.log)"
fi

am_leben "Grafik-Server" "$LOGS/grafik.log" python3 "$SERVER_ORDNER/grafik_server.py" \
  --host "$HOST" --port "$PORT" \
  $([ -n "$CASPAR_BIN" ] && echo --casparcg 127.0.0.1:$CASPAR_PORT --caspar-kanal "$CASPAR_KANAL")

printf "  warte auf den Grafik-Server "
for _ in $(seq 1 20); do
  port_belegt $PORT && break
  printf "."; sleep 0.5
done
echo
port_belegt $PORT || abbruch "Grafik-Server startet nicht – siehe $LOGS/grafik.log"
ok "Grafik-Server läuft (Protokoll: $LOGS/grafik.log)"

IP=$(hostname -I 2>/dev/null | awk '{print $1}')
[ -z "$IP" ] && IP=$(ipconfig getifaddr en0 2>/dev/null)
echo
echo "  ${FETT}Controller:${NORMAL}  http://localhost:$PORT/"
[ -n "$IP" ] && echo "  im Netz:     http://$IP:$PORT/   (Stream Deck / Companion)"
echo "  Vorschau:    http://localhost:$PORT/vorschau"
echo "  Renderer:    http://localhost:$PORT/renderer"
echo
echo "  Ctrl+C beendet alles."

(command -v xdg-open >/dev/null && xdg-open "http://localhost:$PORT/" >/dev/null 2>&1) \
  || (command -v open >/dev/null && open "http://localhost:$PORT/" >/dev/null 2>&1) &

wait
