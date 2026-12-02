#!/bin/bash
# Beendet Grafik-Server und CasparCG, falls das Startfenster nicht mehr da ist.
# Im Normalfall genügt Ctrl+C im Fenster des Startskripts.
echo "Beende ecoTalk …"
# Der Port im Muster sorgt dafür, dass nur dieses Projekt getroffen wird – die Server
# vom Rundschau Talk (8796) und von den Wahlen (8795) laufen eventuell gleichzeitig.
pkill -f "grafik_server.py.*--port 8797"      && echo "  Grafik-Server beendet"
pkill -f "ecoTalk starten.sh"                && echo "  Startskript beendet"
pkill -f "casparcg-server"                   && echo "  CasparCG beendet"
sleep 1
pgrep -f "grafik_server.py.*--port 8797|casparcg-server" >/dev/null \
  && echo "  Es läuft noch etwas – anzeigen mit: pgrep -fl 'grafik_server|casparcg'" \
  || echo "  Alles beendet."
